"""Self-service user profile, privacy export/erasure, and org-scoped user lookup routes."""

from __future__ import annotations

from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_identity import (
    MembershipSummary,
    UserDeletionResponse,
    UserExportResponse,
    UserProfileResponse,
    UserSummary,
    UserUpdateRequest,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_permissions,
)
from app.db.models import Membership, Organization, Role, User
from app.services.audit import record_audit_event
from app.services.privacy import (
    CONFIRM_DELETION_TOKEN,
    build_user_export,
    initiate_and_process_account_deletion,
)

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


def _to_user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        preferred_language=user.preferred_language,
        mfa_enabled=user.mfa_enabled,
        status=user.status,
        is_simulated=user.is_simulated,
        created_at=user.created_at,
    )


def _list_memberships(db: Session, user_id: UUID) -> list[MembershipSummary]:
    rows = db.execute(
        sa.select(Membership, Organization, Role)
        .join(Organization, Membership.organization_id == Organization.id)
        .join(Role, Membership.role_id == Role.id)
        .where(Membership.user_id == user_id, Membership.status == "ACTIVE")
    ).all()
    return [
        MembershipSummary(
            id=membership.id,
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=role.name,
            status=membership.status,
            joined_at=membership.joined_at,
        )
        for membership, org, role in rows
    ]


@router.get("/me", response_model=UserProfileResponse)
def get_me(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserProfileResponse:
    summary = _to_user_summary(auth.user)
    return UserProfileResponse(
        **summary.model_dump(),
        memberships=_list_memberships(db, auth.user.id),
    )


@router.patch("/me", response_model=UserSummary)
def update_me(
    payload: UserUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserSummary:
    changed_fields: list[str] = []
    if payload.full_name is not None:
        auth.user.full_name = payload.full_name.strip()
        changed_fields.append("full_name")
    if payload.phone_number is not None:
        auth.user.phone_number = payload.phone_number.strip()
        changed_fields.append("phone_number")
    if payload.preferred_language is not None:
        auth.user.preferred_language = payload.preferred_language
        changed_fields.append("preferred_language")

    record_audit_event(
        db,
        action="users.update_self",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={"fields": changed_fields},
    )
    db.commit()
    db.refresh(auth.user)
    return _to_user_summary(auth.user)


@router.get("/me/export", response_model=UserExportResponse)
def export_me(
    response: Response,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserExportResponse:
    response.headers["Cache-Control"] = "no-store"
    export_data = build_user_export(db, auth.user, page=page, page_size=page_size)
    record_audit_event(
        db,
        action="users.export_self",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={"page": page, "page_size": page_size, "schema_version": "2.0"},
        commit=True,
    )
    return UserExportResponse(**export_data)


@router.delete("/me", response_model=UserDeletionResponse)
def erase_me(
    request: Request,
    response: Response,
    x_confirm_deletion: str | None = Header(default=None, alias="X-Confirm-Deletion"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserDeletionResponse:
    if x_confirm_deletion is not None and x_confirm_deletion.strip() != CONFIRM_DELETION_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid X-Confirm-Deletion header; expected {CONFIRM_DELETION_TOKEN}.",
        )

    req = initiate_and_process_account_deletion(
        db,
        request.app.state.storage,
        auth.user,
        queue=request.app.state.queue,
        request_id=request_id_ctx.get(),
        metrics=request.app.state.metrics,
    )
    pending_count = len(req.pending_object_keys or [])
    if req.status != "COMPLETED":
        response.status_code = status.HTTP_202_ACCEPTED
        msg = (
            "Account access revoked and PII scrubbed; object-storage cleanup is pending retry."
        )
    else:
        msg = "Account PII anonymized, stored media deleted, and all sessions revoked."

    return UserDeletionResponse(
        message=msg,
        deletion_request_id=req.id,
        status=req.status,
        sessions_revoked=req.sessions_revoked,
        objects_total=req.total_objects,
        objects_deleted=req.deleted_objects,
        objects_pending=pending_count,
        db_scrubbed=req.db_scrubbed,
        retention_summary=dict(req.retention_summary or {}),
    )


@router.get("/{user_id}", response_model=UserSummary)
def get_user_by_id(
    user_id: UUID,
    _request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserSummary:
    if auth.user.id == user_id:
        return _to_user_summary(auth.user)

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested user could not be found in your scope.",
        )

    if auth.is_global_admin:
        if not auth.mfa_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MFA_REQUIRED: Verified MFA session required.",
            )
        return _to_user_summary(target)

    # Caller must share an active organization with target AND hold users:read_org there.
    caller_org_ids = set(
        db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == auth.user.id,
                Membership.status == "ACTIVE",
            )
        ).all()
    )
    target_org_ids = set(
        db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == target.id,
                Membership.status == "ACTIVE",
            )
        ).all()
    )
    shared = caller_org_ids & target_org_ids
    for org_id in shared:
        if "users:read_org" in get_org_permissions(db, auth.user.id, org_id):
            return _to_user_summary(target)

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="The requested user could not be found in your scope.",
    )
