"""Operations & governance domain models (4 required entities)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, JSONType, UUIDPrimaryKeyMixin, utc_now


class Notification(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "notifications"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True
    )
    channel: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="IN_APP")
    status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="QUEUED")
    read_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class AuditLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (sa.Index("ix_audit_logs_org_created", "organization_id", "created_at"),)

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    request_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONType(), nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class Report(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (sa.Index("ix_reports_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    report_type: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    scope_filters: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False, default=dict)
    object_key: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    format: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="CSV")
    contains_simulated: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class DataAccessGrant(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "data_access_grants"

    grantor_org_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    grantee_org_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    scope: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="AGGREGATED_ONLY")
    purpose: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    approved_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class AccountDeletionRequest(UUIDPrimaryKeyMixin, Base):
    """Durable state machine for account privacy deletion and object-storage cleanup."""

    __tablename__ = "account_deletion_requests"
    __table_args__ = (
        sa.Index("ix_account_deletion_requests_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="PENDING")
    requested_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=5)
    total_objects: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    deleted_objects: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    pending_object_keys: Mapped[list[str]] = mapped_column(
        JSONType(), nullable=False, default=list
    )
    failed_object_keys: Mapped[list[str]] = mapped_column(
        JSONType(), nullable=False, default=list
    )
    last_error_code: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    sessions_revoked: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    db_scrubbed: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    retention_summary: Mapped[dict[str, Any]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class IdempotencyRecord(UUIDPrimaryKeyMixin, Base):
    """Authoritative server-side Idempotency-Key deduplication record."""

    __tablename__ = "idempotency_records"
    __table_args__ = (
        sa.UniqueConstraint(
            "user_id",
            "tenant_scope",
            "http_method",
            "route_path",
            "idempotency_key",
            name="uq_idempotency_scope_key",
        ),
        sa.Index("ix_idempotency_records_expires_at", "expires_at"),
    )

    idempotency_key: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    tenant_scope: Mapped[str] = mapped_column(sa.String(64), nullable=False, default="GLOBAL")
    http_method: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    route_path: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    state: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="IN_PROGRESS")
    response_status_code: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSONType(), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )


class DurableJob(UUIDPrimaryKeyMixin, Base):
    """Durable PostgreSQL-backed critical job intent and reconciliation state (Phase 25D)."""

    __tablename__ = "durable_jobs"
    __table_args__ = (
        sa.UniqueConstraint("task_name", "idempotency_key", name="uq_durable_jobs_task_idem"),
        sa.Index("ix_durable_jobs_status_retry", "status", "next_retry_at"),
    )

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    task_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        "payload", JSONType(), nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(sa.String(24), nullable=False, default="PENDING")
    version: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=1)
    attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=3)
    lease_owner: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    next_retry_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    last_error_code: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    last_error_summary: Mapped[str | None] = mapped_column(sa.String(240), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
