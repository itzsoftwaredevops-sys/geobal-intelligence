"""Phase 20 schema additions: account_deletion_requests and idempotency_records.

Revision ID: 20261223_0002
Revises: 20261222_0001
Create Date: 2026-12-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from app.db.base import GUID, JSONType

revision: str = "20261223_0002"
down_revision: str | None = "20261222_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "account_deletion_requests",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            GUID(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="PENDING"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("total_objects", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deleted_objects", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("pending_object_keys", JSONType(), nullable=False),
        sa.Column("failed_object_keys", JSONType(), nullable=False),
        sa.Column("last_error_code", sa.String(120), nullable=True),
        sa.Column("sessions_revoked", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("db_scrubbed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("retention_summary", JSONType(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_account_deletion_requests_user_id",
        "account_deletion_requests",
        ["user_id"],
    )
    op.create_index(
        "ix_account_deletion_requests_user_status",
        "account_deletion_requests",
        ["user_id", "status"],
    )

    op.create_table(
        "idempotency_records",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column(
            "user_id",
            GUID(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("organization_id", GUID(), nullable=True),
        sa.Column("tenant_scope", sa.String(64), nullable=False, server_default="GLOBAL"),
        sa.Column("http_method", sa.String(16), nullable=False),
        sa.Column("route_path", sa.String(255), nullable=False),
        sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("state", sa.String(24), nullable=False, server_default="IN_PROGRESS"),
        sa.Column("response_status_code", sa.Integer(), nullable=True),
        sa.Column("response_body", JSONType(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id",
            "tenant_scope",
            "http_method",
            "route_path",
            "idempotency_key",
            name="uq_idempotency_scope_key",
        ),
    )
    op.create_index(
        "ix_idempotency_records_expires_at",
        "idempotency_records",
        ["expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_idempotency_records_expires_at", table_name="idempotency_records")
    op.drop_table("idempotency_records")
    op.drop_index(
        "ix_account_deletion_requests_user_status",
        table_name="account_deletion_requests",
    )
    op.drop_index(
        "ix_account_deletion_requests_user_id",
        table_name="account_deletion_requests",
    )
    op.drop_table("account_deletion_requests")
