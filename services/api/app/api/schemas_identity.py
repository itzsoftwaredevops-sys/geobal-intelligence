"""Pydantic v2 request and response schemas for identity, auth, users, and organizations."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.schemas import UserRole
from app.core.security import validate_password_strength

SupportedLocale = Literal["en", "ha", "yo", "ig", "fr"]
GrantScope = Literal["AGGREGATED_ONLY", "DEIDENTIFIED_OBS", "FULL_CONSENTED"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(default="", max_length=160)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: SupportedLocale = "en"

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    totp_code: str | None = Field(default=None, max_length=12)
    device_info: str | None = Field(default=None, max_length=255)


class RefreshRequest(BaseModel):
    refresh_token: str | None = None


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _check_new_password(cls, value: str) -> str:
        return validate_password_strength(value)


class MfaVerifyRequest(BaseModel):
    totp_code: str = Field(min_length=6, max_length=12)


class UserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone_number: str | None = None
    preferred_language: str
    mfa_enabled: bool
    status: str
    is_simulated: bool
    created_at: datetime


class MembershipSummary(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: str
    status: str
    joined_at: datetime


class UserProfileResponse(UserSummary):
    memberships: list[MembershipSummary] = Field(default_factory=list)


class UserUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, max_length=160)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: SupportedLocale | None = None


class UserExportResponse(BaseModel):
    export_schema_version: str = "2.0"
    exported_at: datetime
    user: UserSummary
    memberships: list[MembershipSummary]
    farms: list[dict[str, Any]] = Field(default_factory=list)
    fields: list[dict[str, Any]] = Field(default_factory=list)
    observations: list[dict[str, Any]] = Field(default_factory=list)
    crop_images: list[dict[str, Any]] = Field(default_factory=list)
    advisory_sessions: list[dict[str, Any]] = Field(default_factory=list)
    recent_audit_actions: list[dict[str, Any]]
    pagination: dict[str, Any] = Field(default_factory=dict)


class UserDeletionResponse(BaseModel):
    message: str
    deletion_request_id: UUID
    status: str
    sessions_revoked: int
    objects_total: int
    objects_deleted: int
    objects_pending: int
    db_scrubbed: bool
    retention_summary: dict[str, Any] = Field(default_factory=dict)


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    mfa_verified: bool
    user: UserSummary


class MfaSetupResponse(BaseModel):
    secret: str
    provisioning_uri: str


class MessageResponse(BaseModel):
    message: str


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field(min_length=2, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    org_type: str = Field(default="COOPERATIVE", max_length=64)
    country_code: str = Field(min_length=2, max_length=2, pattern=r"^[A-Z]{2}$")
    timezone: str = Field(default="UTC", max_length=64)


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    org_type: str | None = Field(default=None, max_length=64)
    timezone: str | None = Field(default=None, max_length=64)
    status: Literal["ACTIVE", "SUSPENDED"] | None = None


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    org_type: str
    country_code: str
    timezone: str
    status: str
    is_simulated: bool
    created_at: datetime


class InviteMemberRequest(BaseModel):
    email: EmailStr
    role: UserRole


class MembershipUpdateRequest(BaseModel):
    role: UserRole | None = None
    status: Literal["ACTIVE", "SUSPENDED", "REVOKED"] | None = None


class OrgMembershipResponse(BaseModel):
    id: UUID
    user_id: UUID
    user_email: str
    user_full_name: str
    organization_id: UUID
    role: str
    status: str
    joined_at: datetime


class AuditLogResponse(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    organization_id: UUID | None
    action: str
    resource_type: str
    resource_id: str | None
    request_id: str | None
    metadata: dict[str, Any]
    created_at: datetime


class DataAccessGrantCreateRequest(BaseModel):
    grantee_org_id: UUID
    scope: GrantScope = "AGGREGATED_ONLY"
    purpose: str = Field(min_length=5, max_length=500)
    expires_at: datetime


class DataAccessGrantResponse(BaseModel):
    id: UUID
    grantor_org_id: UUID
    grantee_org_id: UUID
    scope: str
    purpose: str
    approved_by: UUID
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime
