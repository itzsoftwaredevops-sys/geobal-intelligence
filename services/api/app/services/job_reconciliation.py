"""PostgreSQL-backed durable critical job intent & reconciliation service (Phase 25D).

Provides at-least-once dispatch with optimistic-version fencing, lease takeover protection,
bounded retries, secret-safe error recording, and reconstruction after volatile Redis loss.
Never claims exactly-once distributed execution; task handlers must be idempotent.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.adapters.queue import BackgroundJob, TaskQueueBackend
from app.core.logging import redact_presigned_urls
from app.core.observability import MetricsRegistry
from app.db.models import DurableJob

logger = logging.getLogger("geobal.jobs")

ALLOWED_JOB_TRANSITIONS: dict[str, frozenset[str]] = {
    "PENDING": frozenset({"QUEUED", "PROCESSING", "TERMINAL_FAILURE"}),
    "QUEUED": frozenset({"PROCESSING", "QUEUED", "TERMINAL_FAILURE"}),
    "PROCESSING": frozenset({"SUCCEEDED", "RETRYABLE_FAILURE", "TERMINAL_FAILURE", "QUEUED"}),
    "RETRYABLE_FAILURE": frozenset({"QUEUED", "PROCESSING", "TERMINAL_FAILURE"}),
    "SUCCEEDED": frozenset(),
    "TERMINAL_FAILURE": frozenset(),
}


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(UTC)
    return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _safe_error_summary(text: str | None) -> str | None:
    if not text:
        return None
    return redact_presigned_urls(text)[:240]


@dataclass(frozen=True)
class ClaimResult:
    claimed: bool
    job_id: UUID
    version: int | None
    status: str | None
    reason: str


@dataclass(frozen=True)
class ReconciliationSummary:
    dispatched_pending: int = 0
    dispatched_retries: int = 0
    recovered_stale: int = 0
    marked_terminal: int = 0
    requeued_missing: int = 0
    dispatch_failures: int = 0


def create_durable_job(
    db: Session,
    *,
    task_name: str,
    idempotency_key: str,
    payload: dict[str, Any] | None = None,
    organization_id: UUID | None = None,
    max_attempts: int = 3,
    correlation_id: str | None = None,
    commit: bool = False,
) -> tuple[DurableJob, bool]:
    """Insert a PENDING durable job inside the caller's transaction (returns (job, created))."""
    if not task_name.strip() or not idempotency_key.strip():
        raise ValueError("task_name and idempotency_key must be non-empty")
    if isinstance(max_attempts, bool) or max_attempts < 1 or max_attempts > 20:
        raise ValueError("max_attempts must be between 1 and 20")

    existing = db.scalar(
        sa.select(DurableJob).where(
            DurableJob.task_name == task_name,
            DurableJob.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing, False

    now = datetime.now(UTC)
    job = DurableJob(
        organization_id=organization_id,
        task_name=task_name,
        idempotency_key=idempotency_key,
        payload_json=dict(payload or {}),
        status="PENDING",
        version=1,
        attempts=0,
        max_attempts=max_attempts,
        correlation_id=correlation_id,
        created_at=now,
        updated_at=now,
    )
    try:
        with db.begin_nested():
            db.add(job)
            db.flush()
    except IntegrityError:
        existing_after = db.scalar(
            sa.select(DurableJob).where(
                DurableJob.task_name == task_name,
                DurableJob.idempotency_key == idempotency_key,
            )
        )
        if existing_after is None:
            raise
        return existing_after, False

    if commit:
        db.commit()
        db.refresh(job)
    return job, True


def dispatch_durable_job(
    db: Session,
    queue: TaskQueueBackend,
    job_id: UUID,
    *,
    now: datetime | None = None,
    metrics: MetricsRegistry | None = None,
) -> bool:
    """Publish a committed durable job to Redis and advance PENDING/RETRYABLE -> QUEUED.

    If Redis publication fails, the durable job remains PENDING/RETRYABLE_FAILURE for
    later reconciliation without losing intent.
    """
    ref_now = _utc(now)
    job = db.get(DurableJob, job_id)
    if job is None:
        return False
    if job.status not in {"PENDING", "RETRYABLE_FAILURE", "QUEUED"}:
        return False

    bg_payload = dict(job.payload_json or {})
    bg_payload["_durable_job_id"] = str(job.id)
    bg_job = BackgroundJob(
        task_name=job.task_name,
        payload=bg_payload,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        correlation_id=job.correlation_id or str(job.id),
    )
    try:
        queue.enqueue(bg_job)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "durable_job_dispatch_failed",
            extra={
                "extra_fields": {
                    "job_id": str(job.id),
                    "task_name": job.task_name,
                    "error_type": type(exc).__name__,
                }
            },
        )
        return False

    updated = db.execute(
        sa.update(DurableJob)
        .where(
            DurableJob.id == job.id,
            DurableJob.version == job.version,
            DurableJob.status.in_(("PENDING", "RETRYABLE_FAILURE", "QUEUED")),
        )
        .values(
            status="QUEUED",
            version=job.version + 1,
            dispatched_at=ref_now,
            updated_at=ref_now,
        )
    )
    db.commit()
    ok = int(getattr(updated, "rowcount", 0) or 0) == 1
    if ok and metrics is not None:
        metrics.record_durable_job(job.task_name, "QUEUED")
    return ok


def claim_durable_job(
    db: Session,
    job_id: UUID,
    *,
    worker_id: str,
    lease_seconds: int = 300,
    now: datetime | None = None,
) -> ClaimResult:
    """Atomically claim a durable job using optimistic version fencing."""
    if not worker_id.strip():
        raise ValueError("worker_id must be non-empty")
    if lease_seconds < 1 or lease_seconds > 3600:
        raise ValueError("lease_seconds must be between 1 and 3600")

    ref_now = _utc(now)
    job = db.get(DurableJob, job_id)
    if job is None:
        return ClaimResult(False, job_id, None, None, "NOT_FOUND")
    if job.status == "SUCCEEDED":
        return ClaimResult(False, job_id, job.version, job.status, "ALREADY_SUCCEEDED")
    if job.status == "TERMINAL_FAILURE":
        return ClaimResult(False, job_id, job.version, job.status, "TERMINAL_FAILURE")
    if job.status == "PROCESSING":
        exp = _as_utc(job.lease_expires_at)
        if exp is not None and exp > ref_now:
            return ClaimResult(False, job_id, job.version, job.status, "LEASE_ACTIVE")
    if job.attempts >= job.max_attempts:
        return ClaimResult(False, job_id, job.version, job.status, "MAX_ATTEMPTS_REACHED")

    new_version = job.version + 1
    lease_exp = ref_now + timedelta(seconds=lease_seconds)
    stmt = (
        sa.update(DurableJob)
        .where(
            DurableJob.id == job_id,
            DurableJob.version == job.version,
            DurableJob.status.in_(("PENDING", "QUEUED", "RETRYABLE_FAILURE", "PROCESSING")),
        )
        .values(
            status="PROCESSING",
            version=new_version,
            attempts=job.attempts + 1,
            lease_owner=worker_id,
            lease_expires_at=lease_exp,
            updated_at=ref_now,
        )
    )
    res = db.execute(stmt)
    db.commit()
    if int(getattr(res, "rowcount", 0) or 0) != 1:
        return ClaimResult(False, job_id, None, None, "CONCURRENT_CLAIM_LOST")
    return ClaimResult(True, job_id, new_version, "PROCESSING", "CLAIMED")


def complete_durable_job(
    db: Session,
    job_id: UUID,
    *,
    expected_version: int,
    worker_id: str,
    now: datetime | None = None,
    metrics: MetricsRegistry | None = None,
) -> bool:
    """Mark job SUCCEEDED only if caller still holds matching version fence & lease."""
    ref_now = _utc(now)
    job = db.get(DurableJob, job_id)
    if job is None:
        return False
    res = db.execute(
        sa.update(DurableJob)
        .where(
            DurableJob.id == job_id,
            DurableJob.version == expected_version,
            DurableJob.status == "PROCESSING",
            DurableJob.lease_owner == worker_id,
        )
        .values(
            status="SUCCEEDED",
            version=expected_version + 1,
            lease_owner=None,
            lease_expires_at=None,
            completed_at=ref_now,
            updated_at=ref_now,
        )
    )
    db.commit()
    ok = int(getattr(res, "rowcount", 0) or 0) == 1
    if ok and metrics is not None:
        metrics.record_durable_job(job.task_name, "SUCCEEDED")
    return ok


def fail_durable_job(
    db: Session,
    job_id: UUID,
    *,
    expected_version: int,
    worker_id: str,
    error_code: str,
    error_summary: str | None = None,
    retryable: bool = True,
    backoff_seconds: float = 5.0,
    now: datetime | None = None,
    metrics: MetricsRegistry | None = None,
) -> str | None:
    """Record secret-safe failure with fencing; transitions to RETRYABLE or TERMINAL_FAILURE."""
    ref_now = _utc(now)
    job = db.get(DurableJob, job_id)
    if job is None:
        return None
    next_status = (
        "RETRYABLE_FAILURE"
        if (retryable and job.attempts < job.max_attempts)
        else "TERMINAL_FAILURE"
    )
    next_retry = (
        ref_now + timedelta(seconds=max(0.0, backoff_seconds))
        if next_status == "RETRYABLE_FAILURE"
        else None
    )
    res = db.execute(
        sa.update(DurableJob)
        .where(
            DurableJob.id == job_id,
            DurableJob.version == expected_version,
            DurableJob.status == "PROCESSING",
            DurableJob.lease_owner == worker_id,
        )
        .values(
            status=next_status,
            version=expected_version + 1,
            lease_owner=None,
            lease_expires_at=None,
            next_retry_at=next_retry,
            last_error_code=(error_code or "ERROR")[:120],
            last_error_summary=_safe_error_summary(error_summary),
            updated_at=ref_now,
        )
    )
    db.commit()
    if int(getattr(res, "rowcount", 0) or 0) != 1:
        return None
    if metrics is not None:
        metrics.record_durable_job(job.task_name, next_status)
    return next_status


def reconcile_durable_jobs(
    db: Session,
    queue: TaskQueueBackend,
    *,
    now: datetime | None = None,
    limit: int = 50,
    requeue_queued: bool = False,
    metrics: MetricsRegistry | None = None,
) -> ReconciliationSummary:
    """Reconcile PENDING, due RETRYABLE_FAILURE, expired PROCESSING, and optionally QUEUED jobs."""
    ref_now = _utc(now)
    summary = ReconciliationSummary()
    dispatched_pending = 0
    dispatched_retries = 0
    recovered_stale = 0
    marked_terminal = 0
    requeued_missing = 0
    dispatch_failures = 0

    # 1. Stale PROCESSING leases
    stale_rows = db.scalars(
        sa.select(DurableJob)
        .where(
            DurableJob.status == "PROCESSING",
            DurableJob.lease_expires_at.is_not(None),
            DurableJob.lease_expires_at <= ref_now,
        )
        .order_by(DurableJob.lease_expires_at.asc())
        .limit(limit)
    ).all()
    for job in stale_rows:
        target = "TERMINAL_FAILURE" if job.attempts >= job.max_attempts else "RETRYABLE_FAILURE"
        res = db.execute(
            sa.update(DurableJob)
            .where(
                DurableJob.id == job.id,
                DurableJob.version == job.version,
                DurableJob.status == "PROCESSING",
            )
            .values(
                status=target,
                version=job.version + 1,
                lease_owner=None,
                lease_expires_at=None,
                next_retry_at=ref_now if target == "RETRYABLE_FAILURE" else None,
                last_error_code="LEASE_EXPIRED",
                last_error_summary="Worker lease expired before completion",
                updated_at=ref_now,
            )
        )
        db.commit()
        if int(getattr(res, "rowcount", 0) or 0) == 1:
            if target == "TERMINAL_FAILURE":
                marked_terminal += 1
            else:
                recovered_stale += 1
            if metrics is not None:
                metrics.record_durable_job(job.task_name, "RECONCILED")

    # 2. Undispatched PENDING jobs
    pending_rows = db.scalars(
        sa.select(DurableJob)
        .where(DurableJob.status == "PENDING")
        .order_by(DurableJob.created_at.asc())
        .limit(limit)
    ).all()
    for job in pending_rows:
        if dispatch_durable_job(db, queue, job.id, now=ref_now, metrics=metrics):
            dispatched_pending += 1
        else:
            dispatch_failures += 1

    # 3. Due RETRYABLE_FAILURE jobs
    retry_rows = db.scalars(
        sa.select(DurableJob)
        .where(
            DurableJob.status == "RETRYABLE_FAILURE",
            sa.or_(DurableJob.next_retry_at.is_(None), DurableJob.next_retry_at <= ref_now),
        )
        .order_by(DurableJob.updated_at.asc())
        .limit(limit)
    ).all()
    for job in retry_rows:
        if dispatch_durable_job(db, queue, job.id, now=ref_now, metrics=metrics):
            dispatched_retries += 1
        else:
            dispatch_failures += 1

    # 4. Reconstruction after volatile Redis queue loss (explicit caller mode)
    if requeue_queued:
        queued_rows = db.scalars(
            sa.select(DurableJob)
            .where(DurableJob.status == "QUEUED")
            .order_by(DurableJob.dispatched_at.asc())
            .limit(limit)
        ).all()
        for job in queued_rows:
            if dispatch_durable_job(db, queue, job.id, now=ref_now, metrics=metrics):
                requeued_missing += 1
            else:
                dispatch_failures += 1

    backlog = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(DurableJob)
            .where(DurableJob.status.in_(("PENDING", "RETRYABLE_FAILURE")))
        )
        or 0
    )
    if metrics is not None:
        metrics.set_durable_reconciliation_backlog(backlog)

    _ = summary
    return ReconciliationSummary(
        dispatched_pending=dispatched_pending,
        dispatched_retries=dispatched_retries,
        recovered_stale=recovered_stale,
        marked_terminal=marked_terminal,
        requeued_missing=requeued_missing,
        dispatch_failures=dispatch_failures,
    )
