"""Authoritative server-side Idempotency-Key deduplication backed by the database."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.observability import MetricsRegistry
from app.db.models import IdempotencyRecord

DEFAULT_IDEMPOTENCY_TTL_HOURS = 24
MAX_IDEMPOTENCY_KEY_LEN = 128


@dataclass(frozen=True)
class IdempotencyDecision:
    record: IdempotencyRecord | None = None
    replay_status: int | None = None
    replay_body: dict[str, Any] | None = None

    @property
    def is_replay(self) -> bool:
        return self.replay_status is not None and self.replay_body is not None


def normalize_idempotency_key(raw: str | None) -> str | None:
    """Validate optional Idempotency-Key header without mutating distinct keys silently."""
    if raw is None:
        return None
    cleaned = raw.strip()
    if (
        not cleaned
        or len(cleaned) > MAX_IDEMPOTENCY_KEY_LEN
        or any(ord(ch) <= 32 or ord(ch) == 127 for ch in cleaned)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Idempotency-Key must be a non-empty token up to 128 characters "
                "without whitespace or control characters."
            ),
        )
    return cleaned


def compute_request_fingerprint(payload: Any) -> str:
    """Compute canonical SHA-256 hex digest of a request payload."""
    if isinstance(payload, bytes):
        return hashlib.sha256(payload).hexdigest()
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _tenant_scope(organization_id: UUID | None) -> str:
    return str(organization_id) if organization_id is not None else "GLOBAL"


def _resolve_existing(
    existing: IdempotencyRecord,
    *,
    fingerprint: str,
    route_path: str,
    metrics: MetricsRegistry | None,
) -> IdempotencyDecision:
    if existing.request_fingerprint != fingerprint:
        if metrics is not None:
            metrics.record_idempotency_conflict(route_path, "payload_mismatch")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Idempotency-Key was already used with a different request payload."
            ),
        )
    if existing.state == "IN_PROGRESS":
        if metrics is not None:
            metrics.record_idempotency_conflict(route_path, "in_progress")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A request with this Idempotency-Key is currently in progress.",
        )
    if (
        existing.state == "COMPLETED"
        and existing.response_status_code is not None
        and existing.response_body is not None
    ):
        if metrics is not None:
            metrics.record_idempotency_replay(route_path)
        return IdempotencyDecision(
            replay_status=existing.response_status_code,
            replay_body=dict(existing.response_body),
        )
    if metrics is not None:
        metrics.record_idempotency_conflict(route_path, "invalid_state")
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Conflicting idempotency state; retry with a new Idempotency-Key.",
    )


def begin_idempotency(
    db: Session,
    *,
    key: str,
    user_id: UUID,
    organization_id: UUID | None,
    method: str,
    route_path: str,
    fingerprint: str,
    ttl_hours: int = DEFAULT_IDEMPOTENCY_TTL_HOURS,
    metrics: MetricsRegistry | None = None,
) -> IdempotencyDecision:
    """Atomically claim an Idempotency-Key slot or return an existing completed replay."""
    now = datetime.now(UTC)
    scope = _tenant_scope(organization_id)
    verb = method.upper()
    stmt = sa.select(IdempotencyRecord).where(
        IdempotencyRecord.user_id == user_id,
        IdempotencyRecord.tenant_scope == scope,
        IdempotencyRecord.http_method == verb,
        IdempotencyRecord.route_path == route_path,
        IdempotencyRecord.idempotency_key == key,
    )

    existing = db.scalar(stmt)
    if existing is not None:
        expired = _ensure_utc(existing.expires_at) <= now
        if not expired and existing.state != "FAILED":
            return _resolve_existing(
                existing,
                fingerprint=fingerprint,
                route_path=route_path,
                metrics=metrics,
            )
        db.delete(existing)
        db.flush()

    record = IdempotencyRecord(
        idempotency_key=key,
        user_id=user_id,
        organization_id=organization_id,
        tenant_scope=scope,
        http_method=verb,
        route_path=route_path,
        request_fingerprint=fingerprint,
        state="IN_PROGRESS",
        expires_at=now + timedelta(hours=ttl_hours),
        created_at=now,
        updated_at=now,
    )
    try:
        with db.begin_nested():
            db.add(record)
            db.flush()
    except IntegrityError:
        concurrent = db.scalar(stmt)
        if concurrent is not None:
            return _resolve_existing(
                concurrent,
                fingerprint=fingerprint,
                route_path=route_path,
                metrics=metrics,
            )
        raise
    return IdempotencyDecision(record=record)


def complete_idempotency(
    record: IdempotencyRecord | None,
    *,
    status_code: int,
    response_body: dict[str, Any],
) -> None:
    """Persist completed response inside the caller's atomic transaction."""
    if record is None:
        return
    record.state = "COMPLETED"
    record.response_status_code = status_code
    record.response_body = response_body
    record.updated_at = datetime.now(UTC)


def fail_idempotency(db: Session, record: IdempotencyRecord | None) -> None:
    """Release an IN_PROGRESS record on failure so future retries are not poisoned."""
    if record is None:
        return
    try:
        db.delete(record)
        db.commit()
    except Exception:
        db.rollback()
