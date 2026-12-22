"""Self-service user profile, privacy export/erasure, and org-scoped user lookup routes."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.schemas_identity import (
    MembershipSummary,
    MessageResponse,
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
from app.db.models import AuditLog, Membership, Organization, Role, User
from app.db.models import Session as AuthSession
from app.services.audit import record_audit_event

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
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> UserExportResponse:
    audits = db.scalars(
        sa.select(AuditLog)
        .where(AuditLog.actor_user_id == auth.user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    ).all()
    recent = [
        {
            "action": entry.action,
            "resource_type": entry.resource_type,
            "created_at": entry.created_at.isoformat(),
        }
        for entry in audits
    ]
    record_audit_event(
        db,
        action="users.export_self",
        resource_type="user",
        resource_id=auth.user.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        commit=True,
    )
    return UserExportResponse(
        exported_at=datetime.now(UTC),
        user=_to_user_summary(auth.user),
        memberships=_list_memberships(db, auth.user.id),
        recent_audit_actions=recent,
    )


@router.delete("/me", response_model=MessageResponse)
def erase_me(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> MessageResponse:
    user = auth.user
    user.email = f"deleted-{user.id}@anonymized.invalid"
    user.full_name = ""
    user.phone_number = None
    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    user.password_hash = "ERASED_ACCOUNT"  # noqa: S105
    user.status = "ERASED"

    now = datetime.now(UTC)
    active_sessions = db.scalars(
        sa.select(AuthSession).where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
        )
    ).all()
    for sess in active_sessions:
        sess.revoked_at = now

    record_audit_event(
        db,
        action="users.erased",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id_ctx.get(),
        metadata={"revoked_sessions": len(active_sessions)},
    )
    db.commit()
    return MessageResponse(message="Account PII anonymized and all sessions revoked.")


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
