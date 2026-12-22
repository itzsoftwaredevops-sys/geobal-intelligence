"""Append-only audit logging service with defensive sensitive-key redaction."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.logging import _redact
from app.db.models import AuditLog


def record_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | UUID | None = None,
    actor_user_id: UUID | None = None,
    organization_id: UUID | None = None,
    request_id: str | None = None,
    ip_hash: str | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append an immutable audit log entry; scrubs sensitive keys defensively."""
    safe_metadata = _redact(metadata or {})
    entry = AuditLog(
        actor_user_id=actor_user_id,
        organization_id=organization_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        request_id=request_id,
        ip_hash=ip_hash,
        metadata_json=safe_metadata if isinstance(safe_metadata, dict) else {},
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry
