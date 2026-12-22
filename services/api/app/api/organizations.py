"""Organization management, memberships, audit logs, and cross-org data access grants."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.schemas_identity import (
    AuditLogResponse,
    DataAccessGrantCreateRequest,
    DataAccessGrantResponse,
    InviteMemberRequest,
    MembershipUpdateRequest,
    OrganizationCreateRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
    OrgMembershipResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    ensure_role_assignment_allowed,
    get_auth_context,
    get_db_session,
    require_org_permission,
)
from app.core.schemas import PaginatedResponse, PaginationMeta, UserRole
from app.db.models import (
    AuditLog,
    DataAccessGrant,
    Membership,
    Organization,
    Role,
    User,
)
from app.db.seed import seed_reference_data
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/v1/organizations", tags=["Organizations"])


def _to_org_response(org: Organization) -> OrganizationResponse:
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        org_type=org.org_type,
        country_code=org.country_code,
        timezone=org.timezone,
        status=org.status,
        is_simulated=org.is_simulated,
        created_at=org.created_at,
    )


def _to_grant_response(grant: DataAccessGrant) -> DataAccessGrantResponse:
    return DataAccessGrantResponse(
        id=grant.id,
        grantor_org_id=grant.grantor_org_id,
        grantee_org_id=grant.grantee_org_id,
        scope=grant.scope,
        purpose=grant.purpose,
        approved_by=grant.approved_by,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
    )


@router.post("/", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> OrganizationResponse:
    existing = db.scalar(sa.select(Organization).where(Organization.slug == payload.slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An organization with this slug already exists.",
        )

    admin_role = db.scalar(
        sa.select(Role).where(Role.name == UserRole.ORGANIZATION_ADMIN.value)
    )
    if admin_role is None:
        seed_reference_data(db)
        admin_role = db.scalar(
            sa.select(Role).where(Role.name == UserRole.ORGANIZATION_ADMIN.value)
        )
    assert admin_role is not None

    org = Organization(
        name=payload.name.strip(),
        slug=payload.slug,
        org_type=payload.org_type.strip().upper(),
        country_code=payload.country_code,
        timezone=payload.timezone.strip(),
    )
    db.add(org)
    db.flush()

    db.add(
        Membership(
            user_id=auth.user.id,
            organization_id=org.id,
            role_id=admin_role.id,
            status="ACTIVE",
            invited_by=auth.user.id,
        )
    )
    record_audit_event(
        db,
        action="organizations.create",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=auth.user.id,
        organization_id=org.id,
        request_id=request_id_ctx.get(),
        metadata={"slug": org.slug},
    )
    db.commit()
    db.refresh(org)
    return _to_org_response(org)


@router.get("/", response_model=PaginatedResponse[OrganizationResponse])
def list_organizations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[OrganizationResponse]:
    if auth.is_global_admin:
        base_stmt = sa.select(Organization)
    else:
        org_ids_subq = sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
        base_stmt = sa.select(Organization).where(Organization.id.in_(org_ids_subq))

    total = int(db.scalar(sa.select(sa.func.count()).select_from(base_stmt.subquery())) or 0)
    orgs = db.scalars(
        base_stmt.order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_org_response(org) for org in orgs]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=any(item.is_simulated for item in items),
        ),
    )


@router.get("/{org_id}", response_model=OrganizationResponse)
def get_organization(
    org_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> OrganizationResponse:
    require_org_permission(db, auth, org_id, "orgs:read")
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")
    return _to_org_response(org)


@router.patch("/{org_id}", response_model=OrganizationResponse)
def update_organization(
    org_id: UUID,
    payload: OrganizationUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> OrganizationResponse:
    require_org_permission(db, auth, org_id, "orgs:write", require_mfa=True)
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found.")

    changed: list[str] = []
    if payload.name is not None:
        org.name = payload.name.strip()
        changed.append("name")
    if payload.org_type is not None:
        org.org_type = payload.org_type.strip().upper()
        changed.append("org_type")
    if payload.timezone is not None:
        org.timezone = payload.timezone.strip()
        changed.append("timezone")
    if payload.status is not None:
        org.status = payload.status
        changed.append("status")

    record_audit_event(
        db,
        action="organizations.update",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=auth.user.id,
        organization_id=org.id,
        request_id=request_id_ctx.get(),
        metadata={"fields": changed},
    )
    db.commit()
    db.refresh(org)
    return _to_org_response(org)


@router.get("/{org_id}/memberships", response_model=PaginatedResponse[OrgMembershipResponse])
def list_org_memberships(
    org_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[OrgMembershipResponse]:
    require_org_permission(db, auth, org_id, "memberships:read")
    base_stmt = (
        sa.select(Membership, User, Role)
        .join(User, Membership.user_id == User.id)
        .join(Role, Membership.role_id == Role.id)
        .where(Membership.organization_id == org_id)
    )
    total = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(Membership)
            .where(Membership.organization_id == org_id)
        )
        or 0
    )
    rows = db.execute(
        base_stmt.order_by(Membership.joined_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        OrgMembershipResponse(
            id=membership.id,
            user_id=user.id,
            user_email=user.email,
            user_full_name=user.full_name,
            organization_id=membership.organization_id,
            role=role.name,
            status=membership.status,
            joined_at=membership.joined_at,
        )
        for membership, user, role in rows
    ]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
        ),
    )


@router.post(
    "/{org_id}/invitations",
    response_model=OrgMembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_member(
    org_id: UUID,
    payload: InviteMemberRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> OrgMembershipResponse:
    actor_roles = require_org_permission(db, auth, org_id, "memberships:write", require_mfa=True)
    ensure_role_assignment_allowed(actor_roles, payload.role)

    target_user = db.scalar(sa.select(User).where(User.email == payload.email.lower().strip()))
    if target_user is None or target_user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target active user account not found.",
        )

    role_row = db.scalar(sa.select(Role).where(Role.name == payload.role.value))
    if role_row is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Role not configured.")

    existing = db.scalar(
        sa.select(Membership).where(
            Membership.user_id == target_user.id,
            Membership.organization_id == org_id,
            Membership.role_id == role_row.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already holds this role in the organization.",
        )

    membership = Membership(
        user_id=target_user.id,
        organization_id=org_id,
        role_id=role_row.id,
        status="ACTIVE",
        invited_by=auth.user.id,
    )
    db.add(membership)
    db.flush()
    record_audit_event(
        db,
        action="memberships.create",
        resource_type="membership",
        resource_id=membership.id,
        actor_user_id=auth.user.id,
        organization_id=org_id,
        request_id=request_id_ctx.get(),
        metadata={"target_user_id": str(target_user.id), "role": payload.role.value},
    )
    db.commit()
    db.refresh(membership)
    return OrgMembershipResponse(
        id=membership.id,
        user_id=target_user.id,
        user_email=target_user.email,
        user_full_name=target_user.full_name,
        organization_id=membership.organization_id,
        role=role_row.name,
        status=membership.status,
        joined_at=membership.joined_at,
    )


@router.patch("/{org_id}/memberships/{membership_id}", response_model=OrgMembershipResponse)
def update_membership(
    org_id: UUID,
    membership_id: UUID,
    payload: MembershipUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> OrgMembershipResponse:
    actor_roles = require_org_permission(db, auth, org_id, "memberships:write", require_mfa=True)
    membership = db.scalar(
        sa.select(Membership).where(
            Membership.id == membership_id,
            Membership.organization_id == org_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membership not found in this organization.",
        )

    if payload.role is not None:
        ensure_role_assignment_allowed(actor_roles, payload.role)
        new_role = db.scalar(sa.select(Role).where(Role.name == payload.role.value))
        if new_role is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Role not configured."
            )
        membership.role_id = new_role.id

    if payload.status is not None:
        membership.status = payload.status

    user = db.get(User, membership.user_id)
    role_row = db.get(Role, membership.role_id)
    assert user is not None and role_row is not None

    record_audit_event(
        db,
        action="memberships.update",
        resource_type="membership",
        resource_id=membership.id,
        actor_user_id=auth.user.id,
        organization_id=org_id,
        request_id=request_id_ctx.get(),
        metadata={"new_role": role_row.name, "new_status": membership.status},
    )
    db.commit()
    return OrgMembershipResponse(
        id=membership.id,
        user_id=user.id,
        user_email=user.email,
        user_full_name=user.full_name,
        organization_id=membership.organization_id,
        role=role_row.name,
        status=membership.status,
        joined_at=membership.joined_at,
    )


@router.get("/{org_id}/audit-logs", response_model=PaginatedResponse[AuditLogResponse])
def list_audit_logs(
    org_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[AuditLogResponse]:
    require_org_permission(db, auth, org_id, "audit_logs:read", require_mfa=True)
    total = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(AuditLog)
            .where(AuditLog.organization_id == org_id)
        )
        or 0
    )
    rows = db.scalars(
        sa.select(AuditLog)
        .where(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AuditLogResponse(
            id=row.id,
            actor_user_id=row.actor_user_id,
            organization_id=row.organization_id,
            action=row.action,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            request_id=row.request_id,
            metadata=row.metadata_json,
            created_at=row.created_at,
        )
        for row in rows
    ]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
        ),
    )


@router.post(
    "/{org_id}/data-access-grants",
    response_model=DataAccessGrantResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_data_access_grant(
    org_id: UUID,
    payload: DataAccessGrantCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DataAccessGrantResponse:
    require_org_permission(db, auth, org_id, "data_access_grants:write", require_mfa=True)
    if payload.grantee_org_id == org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grantee organization must differ from grantor organization.",
        )

    expires = payload.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grant expiration must be in the future.",
        )

    grantee = db.get(Organization, payload.grantee_org_id)
    if grantee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grantee organization not found.",
        )

    grant = DataAccessGrant(
        grantor_org_id=org_id,
        grantee_org_id=payload.grantee_org_id,
        scope=payload.scope,
        purpose=payload.purpose.strip(),
        approved_by=auth.user.id,
        expires_at=expires,
    )
    db.add(grant)
    db.flush()
    record_audit_event(
        db,
        action="data_access_grants.create",
        resource_type="data_access_grant",
        resource_id=grant.id,
        actor_user_id=auth.user.id,
        organization_id=org_id,
        request_id=request_id_ctx.get(),
        metadata={"grantee_org_id": str(payload.grantee_org_id), "scope": payload.scope},
    )
    db.commit()
    db.refresh(grant)
    return _to_grant_response(grant)


@router.get("/{org_id}/data-access-grants", response_model=list[DataAccessGrantResponse])
def list_data_access_grants(
    org_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[DataAccessGrantResponse]:
    require_org_permission(db, auth, org_id, "data_access_grants:read", require_mfa=True)
    grants = db.scalars(
        sa.select(DataAccessGrant)
        .where(
            sa.or_(
                DataAccessGrant.grantor_org_id == org_id,
                DataAccessGrant.grantee_org_id == org_id,
            )
        )
        .order_by(DataAccessGrant.created_at.desc())
    ).all()
    return [_to_grant_response(g) for g in grants]


@router.post(
    "/{org_id}/data-access-grants/{grant_id}/revoke",
    response_model=DataAccessGrantResponse,
)
def revoke_data_access_grant(
    org_id: UUID,
    grant_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DataAccessGrantResponse:
    require_org_permission(db, auth, org_id, "data_access_grants:write", require_mfa=True)
    grant = db.scalar(
        sa.select(DataAccessGrant).where(
            DataAccessGrant.id == grant_id,
            DataAccessGrant.grantor_org_id == org_id,
        )
    )
    if grant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Data access grant not found in this organization.",
        )

    grant.revoked_at = datetime.now(UTC)
    record_audit_event(
        db,
        action="data_access_grants.revoke",
        resource_type="data_access_grant",
        resource_id=grant.id,
        actor_user_id=auth.user.id,
        organization_id=org_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(grant)
    return _to_grant_response(grant)
