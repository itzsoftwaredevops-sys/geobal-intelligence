"""Backend RBAC, MFA gating, and strict multi-tenant authorization helpers."""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.schemas import UserRole
from app.core.security import decode_access_token
from app.db.models import Farm, FarmMembership, Membership, Permission, Role, RolePermission, User
from app.db.models import Session as AuthSession
from app.db.session import make_session_factory

PRIVILEGED_ROLES: frozenset[UserRole] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN,
        UserRole.COUNTRY_ADMIN,
        UserRole.GLOBAL_ADMIN,
    }
)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session_id: UUID | None
    mfa_verified: bool
    is_global_admin: bool


def get_db_session(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session bound to the current app instance's engine."""
    factory = make_session_factory(request.app.state.db_engine)
    db = factory()
    try:
        yield db
    finally:
        db.close()


def _extract_bearer_token(request: Request) -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization bearer token.",
        )
    return token.strip()


def _user_is_global_admin(db: Session, user_id: UUID) -> bool:
    stmt = (
        sa.select(Membership.id)
        .join(Role, Membership.role_id == Role.id)
        .where(
            Membership.user_id == user_id,
            Membership.status == "ACTIVE",
            Role.name == UserRole.GLOBAL_ADMIN.value,
        )
        .limit(1)
    )
    return db.scalar(stmt) is not None


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db_session),
) -> AuthContext:
    """Authenticate the caller via JWT, checking user status and session revocation."""
    token = _extract_bearer_token(request)
    settings = request.app.state.settings
    claims = decode_access_token(token, settings)

    try:
        user_id = UUID(str(claims["sub"]))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject.",
        ) from exc

    session_id: UUID | None = None
    raw_sid = claims.get("sid")
    if raw_sid is not None:
        try:
            session_id = UUID(str(raw_sid))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token session identifier.",
            ) from exc
        auth_session = db.get(AuthSession, session_id)
        if auth_session is None or auth_session.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked.",
            )
        expires = auth_session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= datetime.now(UTC):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has expired.",
            )

    user = db.get(User, user_id)
    if user is None or user.status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive or unavailable.",
        )

    mfa_verified = bool(claims.get("mfa", False))
    is_global = _user_is_global_admin(db, user.id)
    return AuthContext(
        user=user,
        session_id=session_id,
        mfa_verified=mfa_verified,
        is_global_admin=is_global,
    )


def get_org_roles(db: Session, user_id: UUID, organization_id: UUID) -> set[str]:
    stmt = (
        sa.select(Role.name)
        .join(Membership, Membership.role_id == Role.id)
        .where(
            Membership.user_id == user_id,
            Membership.organization_id == organization_id,
            Membership.status == "ACTIVE",
        )
    )
    return {str(name) for name in db.scalars(stmt).all()}


def get_org_permissions(db: Session, user_id: UUID, organization_id: UUID) -> set[str]:
    stmt = (
        sa.select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Membership, Membership.role_id == RolePermission.role_id)
        .where(
            Membership.user_id == user_id,
            Membership.organization_id == organization_id,
            Membership.status == "ACTIVE",
        )
    )
    return {str(code) for code in db.scalars(stmt).all()}


def require_org_permission(
    db: Session,
    auth: AuthContext,
    organization_id: UUID,
    permission_code: str,
    *,
    require_mfa: bool = False,
) -> set[str]:
    """Enforce tenant membership, permission code, and optional privileged MFA gate.

    Returns 404 (not 403) when a non-member probes another organization's UUID (IDOR protection).
    """
    if auth.is_global_admin:
        if require_mfa and not auth.mfa_verified:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="MFA_REQUIRED: Verified MFA session required for this action.",
            )
        return {UserRole.GLOBAL_ADMIN.value}

    roles = get_org_roles(db, auth.user.id, organization_id)
    if not roles:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested organization could not be found in your scope.",
        )

    permissions = get_org_permissions(db, auth.user.id, organization_id)
    if permission_code not in permissions:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action.",
        )

    has_privileged_role = any(role in {r.value for r in PRIVILEGED_ROLES} for role in roles)
    if require_mfa and has_privileged_role and not auth.mfa_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MFA_REQUIRED: Privileged role actions require a verified MFA session.",
        )

    return roles


def ensure_role_assignment_allowed(actor_roles: set[str], target_role: UserRole) -> None:
    """Prevent non-GLOBAL_ADMIN actors from assigning GLOBAL_ADMIN or COUNTRY_ADMIN roles."""
    restricted = {UserRole.GLOBAL_ADMIN, UserRole.COUNTRY_ADMIN}
    if target_role in restricted and UserRole.GLOBAL_ADMIN.value not in actor_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only GLOBAL_ADMIN may assign COUNTRY_ADMIN or GLOBAL_ADMIN roles.",
        )


_ORG_WIDE_FARM_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def require_farm_access(
    db: Session,
    auth: AuthContext,
    farm_id: UUID,
    permission_code: str,
    *,
    write: bool = False,
) -> Farm:
    """Enforce org isolation (404 cross-tenant), permission code, and farm-level membership."""
    farm = db.scalar(sa.select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None)))
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )

    roles = require_org_permission(db, auth, farm.organization_id, permission_code)

    if any(r in _ORG_WIDE_FARM_ROLES for r in roles) or farm.owner_user_id == auth.user.id:
        return farm

    membership = db.scalar(
        sa.select(FarmMembership).where(
            FarmMembership.farm_id == farm.id,
            FarmMembership.user_id == auth.user.id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )
    if write and membership.access_level not in {"OWNER", "MANAGER"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Farm VIEWER access cannot perform write operations.",
        )
    return farm
