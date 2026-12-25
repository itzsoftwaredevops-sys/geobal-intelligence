"""Reliable background job queue (at-least-once delivery with processing list & DLQ).

NOTE: Redis persistence remains an owner infrastructure decision (Phase 19 DR-004).
When Redis runs without AOF/RDB, unconsumed queue entries in Redis RAM can be lost
on Redis restart. Critical workflows (e.g., privacy account deletion) therefore keep
their authoritative pending state in the relational database.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol
from uuid import uuid4

import redis
from pydantic import BaseModel, Field, ValidationError
from redis.exceptions import RedisError

logger = logging.getLogger("geobal.queue")

MAX_DLQ_REPLAY_BATCH = 100
MAX_JOB_PAYLOAD_BYTES = 256 * 1024

QueueAgeStatus = Literal[
    "empty",
    "ok",
    "future_clamped",
    "malformed",
    "missing_timestamp",
    "invalid_timestamp",
    "unavailable",
]


@dataclass(frozen=True)
class QueueAgeInspection:
    """Explicit result of non-destructive oldest-queued-message inspection."""

    status: QueueAgeStatus
    age_seconds: float | None
    detail: str | None = None


def _inspect_raw_queue_age(raw: Any, now: datetime | None = None) -> QueueAgeInspection:
    """Evaluate age of oldest queued serialized entry without fabricating unknown ages."""
    if raw is None:
        return QueueAgeInspection(status="empty", age_seconds=0.0)
    try:
        parsed = json.loads(str(raw))
    except (ValueError, TypeError):
        return QueueAgeInspection(status="malformed", age_seconds=None, detail="invalid_json")
    if not isinstance(parsed, dict):
        return QueueAgeInspection(status="malformed", age_seconds=None, detail="non_object_json")
    if "enqueued_at" not in parsed or parsed["enqueued_at"] is None:
        return QueueAgeInspection(status="missing_timestamp", age_seconds=None)
    raw_ts = parsed["enqueued_at"]
    if not isinstance(raw_ts, str) or not raw_ts.strip():
        return QueueAgeInspection(status="invalid_timestamp", age_seconds=None)
    try:
        enq = datetime.fromisoformat(raw_ts.strip().replace("Z", "+00:00"))
    except ValueError:
        return QueueAgeInspection(status="invalid_timestamp", age_seconds=None)
    try:
        BackgroundJob.model_validate(parsed)
    except (ValidationError, ValueError):
        return QueueAgeInspection(status="malformed", age_seconds=None, detail="schema_invalid")
    enq_utc = enq.astimezone(UTC) if enq.tzinfo is not None else enq.replace(tzinfo=UTC)
    ref = now if now is not None else datetime.now(UTC)
    ref_utc = ref.astimezone(UTC) if ref.tzinfo is not None else ref.replace(tzinfo=UTC)
    delta = (ref_utc - enq_utc).total_seconds()
    if delta < 0:
        return QueueAgeInspection(status="future_clamped", age_seconds=0.0)
    return QueueAgeInspection(status="ok", age_seconds=delta)


class BackgroundJob(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    task_name: str
    payload: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 0
    max_attempts: int = 3
    request_id: str | None = None
    correlation_id: str | None = None
    last_error: str | None = None
    dlq_reason_code: str | None = None
    enqueued_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    claimed_at: datetime | None = None
    next_retry_at: datetime | None = None
    raw_payload: str | None = None


def _entry_digest(raw_entry: str) -> str:
    return hashlib.sha256(raw_entry.encode("utf-8")).hexdigest()[:32]


def _sanitize_job_metadata(job: BackgroundJob) -> dict[str, Any]:
    """Return operational job metadata without raw payload values or PII."""
    return {
        "job_id": job.id,
        "task_name": job.task_name,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "correlation_id": job.correlation_id or job.request_id,
        "dlq_reason_code": job.dlq_reason_code,
        "error_summary": (job.last_error or "")[:160] or None,
        "enqueued_at": job.enqueued_at.isoformat(),
    }


class TaskQueueBackend(Protocol):
    def enqueue(self, job: BackgroundJob) -> str: ...
    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None: ...
    def claim(self, timeout_seconds: int = 1) -> tuple[BackgroundJob, str] | None: ...
    def ack(self, job_id: str, raw_entry: str) -> None: ...
    def nack_retry(
        self, job: BackgroundJob, raw_entry: str, error: str, backoff_seconds: float = 0.0
    ) -> None: ...
    def release(self, job: BackgroundJob, raw_entry: str) -> None: ...
    def send_to_dlq(
        self,
        job: BackgroundJob,
        error: str,
        *,
        reason_code: str = "MAX_RETRIES_EXCEEDED",
        raw_entry: str | None = None,
    ) -> None: ...
    def requeue_abandoned(self, visibility_timeout_seconds: int = 300) -> int: ...
    def queue_depth(self) -> int: ...
    def processing_depth(self) -> int: ...
    def dlq_count(self) -> int: ...
    def oldest_queued_age_seconds(self, now: datetime | None = None) -> float | None: ...
    def dlq_inspect(self, limit: int = 20) -> list[dict[str, Any]]: ...
    def dlq_replay_one(self, job_id: str) -> BackgroundJob | None: ...
    def dlq_replay_bounded(self, limit: int) -> dict[str, Any]: ...


class RedisTaskQueue:
    """Atomic Redis queue using BLMOVE into a processing list with explicit ACK/NACK/DLQ."""

    max_payload_bytes: int = MAX_JOB_PAYLOAD_BYTES

    def __init__(
        self,
        redis_url: str,
        queue_name: str = "geobal:jobs",
        processing_name: str = "geobal:processing",
        processing_meta_key: str = "geobal:processing:meta",
        dlq_name: str = "geobal:dlq",
        socket_timeout_seconds: float = 5.0,
        max_payload_bytes: int = MAX_JOB_PAYLOAD_BYTES,
    ) -> None:
        self.queue_name = queue_name
        self.processing_name = processing_name
        self.processing_meta_key = processing_meta_key
        self.dlq_name = dlq_name
        self.max_payload_bytes = max_payload_bytes
        self._client: Any = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=socket_timeout_seconds,
            socket_connect_timeout=socket_timeout_seconds,
        )

    def _quarantine_malformed(self, raw_entry: str, err: Exception) -> None:
        quarantine = BackgroundJob(
            task_name="__malformed__",
            attempts=1,
            max_attempts=1,
            last_error=type(err).__name__,
            dlq_reason_code="MALFORMED_PAYLOAD",
            raw_payload=raw_entry[:4096],
        )
        self._client.lpush(self.dlq_name, quarantine.model_dump_json())
        self._client.lrem(self.processing_name, 1, raw_entry)
        self._client.hdel(self.processing_meta_key, _entry_digest(raw_entry))

    def enqueue(self, job: BackgroundJob) -> str:
        serialized = job.model_dump_json()
        if len(serialized.encode("utf-8")) > self.max_payload_bytes:
            raise ValueError(
                f"Job payload exceeds maximum allowed size ({self.max_payload_bytes} bytes)"
            )
        self._client.lpush(self.queue_name, serialized)
        return job.id

    def claim(self, timeout_seconds: int = 1) -> tuple[BackgroundJob, str] | None:
        # Prefer BLMOVE (Redis >= 6.2) for atomic queue -> processing transfer.
        raw: Any = None
        if hasattr(self._client, "blmove"):
            raw = self._client.blmove(
                self.queue_name,
                self.processing_name,
                timeout_seconds,
                src="RIGHT",
                dest="LEFT",
            )
            if raw is None:
                return None
            raw_entry = str(raw)
            try:
                job = BackgroundJob.model_validate_json(raw_entry)
            except (ValidationError, ValueError) as exc:
                self._quarantine_malformed(raw_entry, exc)
                return None
            self._client.hset(self.processing_meta_key, _entry_digest(raw_entry), str(time.time()))
            return job.model_copy(update={"claimed_at": datetime.now(UTC)}), raw_entry

        # Fallback compatibility for stubs exposing BRPOP only (legacy callers/tests).
        result = self._client.brpop([self.queue_name], timeout=timeout_seconds)
        if not isinstance(result, (list, tuple)) or len(result) < 2:
            return None
        raw_entry = str(result[1])
        try:
            job = BackgroundJob.model_validate_json(raw_entry)
        except (ValidationError, ValueError) as exc:
            self._quarantine_malformed(raw_entry, exc)
            return None
        return job.model_copy(update={"claimed_at": datetime.now(UTC)}), raw_entry

    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None:
        claimed = self.claim(timeout_seconds=timeout_seconds)
        return claimed[0] if claimed is not None else None

    def ack(self, job_id: str, raw_entry: str) -> None:
        removed = int(self._client.lrem(self.processing_name, 1, raw_entry) or 0)
        self._client.hdel(self.processing_meta_key, _entry_digest(raw_entry))
        if removed == 0:
            logger.warning(
                "worker_ack_missing_processing_entry",
                extra={"extra_fields": {"job_id": job_id, "queue": self.processing_name}},
            )

    def nack_retry(
        self,
        job: BackgroundJob,
        raw_entry: str,
        error: str,
        backoff_seconds: float = 0.0,
    ) -> None:
        retry_at = (
            datetime.now(UTC) + timedelta(seconds=max(0.0, backoff_seconds))
            if backoff_seconds > 0
            else None
        )
        retried = job.model_copy(
            update={
                "last_error": error[:240],
                "claimed_at": None,
                "next_retry_at": retry_at,
            }
        )
        # Enqueue retry BEFORE removing processing entry so crash never drops the job.
        self._client.lpush(self.queue_name, retried.model_dump_json())
        self._client.lrem(self.processing_name, 1, raw_entry)
        self._client.hdel(self.processing_meta_key, _entry_digest(raw_entry))

    def release(self, job: BackgroundJob, raw_entry: str) -> None:
        released = job.model_copy(update={"claimed_at": None})
        self._client.rpush(self.queue_name, released.model_dump_json())
        self._client.lrem(self.processing_name, 1, raw_entry)
        self._client.hdel(self.processing_meta_key, _entry_digest(raw_entry))

    def send_to_dlq(
        self,
        job: BackgroundJob,
        error: str,
        *,
        reason_code: str = "MAX_RETRIES_EXCEEDED",
        raw_entry: str | None = None,
    ) -> None:
        failed = job.model_copy(
            update={
                "last_error": error[:240],
                "dlq_reason_code": reason_code,
                "claimed_at": None,
            }
        )
        self._client.lpush(self.dlq_name, failed.model_dump_json())
        if raw_entry is not None:
            self._client.lrem(self.processing_name, 1, raw_entry)
            self._client.hdel(self.processing_meta_key, _entry_digest(raw_entry))

    def requeue_abandoned(self, visibility_timeout_seconds: int = 300) -> int:
        now_ts = time.time()
        entries = self._client.lrange(self.processing_name, 0, -1) or []
        recovered = 0
        for raw in entries:
            raw_entry = str(raw)
            digest = _entry_digest(raw_entry)
            ts_val = self._client.hget(self.processing_meta_key, digest)
            if ts_val is not None:
                try:
                    age = now_ts - float(ts_val)
                except ValueError:
                    age = float(visibility_timeout_seconds) + 1.0
                if age < visibility_timeout_seconds:
                    continue
            try:
                job = BackgroundJob.model_validate_json(raw_entry)
            except (ValidationError, ValueError) as exc:
                self._quarantine_malformed(raw_entry, exc)
                recovered += 1
                continue
            next_attempt = job.attempts + 1
            if next_attempt >= job.max_attempts:
                self.send_to_dlq(
                    job.model_copy(update={"attempts": next_attempt}),
                    "Abandoned processing job exceeded max_attempts",
                    reason_code="ABANDONED_MAX_ATTEMPTS",
                    raw_entry=raw_entry,
                )
            else:
                self.nack_retry(
                    job.model_copy(update={"attempts": next_attempt}),
                    raw_entry,
                    "Recovered abandoned processing job",
                )
            recovered += 1
        return recovered

    def queue_depth(self) -> int:
        return int(self._client.llen(self.queue_name) or 0)

    def processing_depth(self) -> int:
        return int(self._client.llen(self.processing_name) or 0)

    def dlq_count(self) -> int:
        return int(self._client.llen(self.dlq_name) or 0)

    def inspect_oldest_queued_age(self, now: datetime | None = None) -> QueueAgeInspection:
        try:
            raw = self._client.lindex(self.queue_name, -1)
        except (RedisError, OSError, TimeoutError) as exc:
            return QueueAgeInspection(
                status="unavailable", age_seconds=None, detail=type(exc).__name__
            )
        return _inspect_raw_queue_age(raw, now=now)

    def oldest_queued_age_seconds(self, now: datetime | None = None) -> float | None:
        return self.inspect_oldest_queued_age(now=now).age_seconds

    def dlq_inspect(self, limit: int = 20) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), MAX_DLQ_REPLAY_BATCH))
        entries = self._client.lrange(self.dlq_name, 0, bounded - 1) or []
        inspected: list[dict[str, Any]] = []
        for raw in entries:
            raw_entry = str(raw)
            try:
                job = BackgroundJob.model_validate_json(raw_entry)
                inspected.append(_sanitize_job_metadata(job))
            except (ValidationError, ValueError):
                inspected.append(
                    {
                        "job_id": None,
                        "task_name": "__malformed__",
                        "dlq_reason_code": "MALFORMED_PAYLOAD",
                        "error_summary": "Invalid JSON or schema",
                    }
                )
        return inspected

    def dlq_replay_one(self, job_id: str) -> BackgroundJob | None:
        entries = self._client.lrange(self.dlq_name, 0, -1) or []
        for raw in entries:
            raw_entry = str(raw)
            try:
                job = BackgroundJob.model_validate_json(raw_entry)
            except (ValidationError, ValueError):
                continue
            if job.id != job_id:
                continue
            if job.task_name == "__malformed__" or job.raw_payload is not None:
                return None
            replayed = job.model_copy(
                update={
                    "attempts": 0,
                    "last_error": None,
                    "dlq_reason_code": None,
                    "claimed_at": None,
                    "next_retry_at": None,
                }
            )
            self._client.lpush(self.queue_name, replayed.model_dump_json())
            self._client.lrem(self.dlq_name, 1, raw_entry)
            return replayed
        return None

    def dlq_replay_bounded(self, limit: int) -> dict[str, Any]:
        if limit < 1 or limit > MAX_DLQ_REPLAY_BATCH:
            raise ValueError(f"Replay limit must be between 1 and {MAX_DLQ_REPLAY_BATCH}")
        replayed_ids: list[str] = []
        skipped_malformed = 0
        entries = self._client.lrange(self.dlq_name, 0, limit - 1) or []
        for raw in entries:
            raw_entry = str(raw)
            try:
                job = BackgroundJob.model_validate_json(raw_entry)
            except (ValidationError, ValueError):
                skipped_malformed += 1
                continue
            if job.task_name == "__malformed__" or job.raw_payload is not None:
                skipped_malformed += 1
                continue
            replayed = job.model_copy(
                update={
                    "attempts": 0,
                    "last_error": None,
                    "dlq_reason_code": None,
                    "claimed_at": None,
                    "next_retry_at": None,
                }
            )
            self._client.lpush(self.queue_name, replayed.model_dump_json())
            self._client.lrem(self.dlq_name, 1, raw_entry)
            replayed_ids.append(replayed.id)
        return {
            "requested_limit": limit,
            "replayed_count": len(replayed_ids),
            "replayed_job_ids": replayed_ids,
            "skipped_malformed": skipped_malformed,
            "remaining_dlq": self.dlq_count(),
        }

    def close(self) -> None:
        self._client.close()


class InMemoryTaskQueue:
    """In-memory reliable queue with processing buffer + DLQ for deterministic tests."""

    max_payload_bytes: int = MAX_JOB_PAYLOAD_BYTES

    def __init__(self, max_payload_bytes: int = MAX_JOB_PAYLOAD_BYTES) -> None:
        self.items: deque[BackgroundJob] = deque()
        self.processing: dict[str, tuple[BackgroundJob, float]] = {}
        self.dlq: list[BackgroundJob] = []
        self.max_payload_bytes = max_payload_bytes

    def enqueue(self, job: BackgroundJob) -> str:
        serialized = job.model_dump_json()
        if len(serialized.encode("utf-8")) > self.max_payload_bytes:
            raise ValueError(
                f"Job payload exceeds maximum allowed size ({self.max_payload_bytes} bytes)"
            )
        self.items.append(job)
        return job.id

    def claim(self, timeout_seconds: int = 1) -> tuple[BackgroundJob, str] | None:
        _ = timeout_seconds
        if not self.items:
            return None
        job = self.items.popleft()
        claimed = job.model_copy(update={"claimed_at": datetime.now(UTC)})
        token = f"{claimed.id}:{time.monotonic_ns()}"
        self.processing[token] = (claimed, time.time())
        return claimed, token

    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None:
        claimed = self.claim(timeout_seconds=timeout_seconds)
        return claimed[0] if claimed is not None else None

    def ack(self, job_id: str, raw_entry: str) -> None:
        _ = job_id
        self.processing.pop(raw_entry, None)

    def nack_retry(
        self,
        job: BackgroundJob,
        raw_entry: str,
        error: str,
        backoff_seconds: float = 0.0,
    ) -> None:
        retry_at = (
            datetime.now(UTC) + timedelta(seconds=max(0.0, backoff_seconds))
            if backoff_seconds > 0
            else None
        )
        self.items.append(
            job.model_copy(
                update={
                    "last_error": error[:240],
                    "claimed_at": None,
                    "next_retry_at": retry_at,
                }
            )
        )
        self.processing.pop(raw_entry, None)

    def release(self, job: BackgroundJob, raw_entry: str) -> None:
        self.items.appendleft(job.model_copy(update={"claimed_at": None}))
        self.processing.pop(raw_entry, None)

    def send_to_dlq(
        self,
        job: BackgroundJob,
        error: str,
        *,
        reason_code: str = "MAX_RETRIES_EXCEEDED",
        raw_entry: str | None = None,
    ) -> None:
        self.dlq.append(
            job.model_copy(
                update={
                    "last_error": error[:240],
                    "dlq_reason_code": reason_code,
                    "claimed_at": None,
                }
            )
        )
        if raw_entry is not None:
            self.processing.pop(raw_entry, None)

    def requeue_abandoned(self, visibility_timeout_seconds: int = 300) -> int:
        now_ts = time.time()
        recovered = 0
        for token, (job, claimed_ts) in list(self.processing.items()):
            if (now_ts - claimed_ts) < visibility_timeout_seconds:
                continue
            next_attempt = job.attempts + 1
            if next_attempt >= job.max_attempts:
                self.send_to_dlq(
                    job.model_copy(update={"attempts": next_attempt}),
                    "Abandoned processing job exceeded max_attempts",
                    reason_code="ABANDONED_MAX_ATTEMPTS",
                    raw_entry=token,
                )
            else:
                self.nack_retry(
                    job.model_copy(update={"attempts": next_attempt}),
                    token,
                    "Recovered abandoned processing job",
                )
            recovered += 1
        return recovered

    def queue_depth(self) -> int:
        return len(self.items)

    def processing_depth(self) -> int:
        return len(self.processing)

    def dlq_count(self) -> int:
        return len(self.dlq)

    def inspect_oldest_queued_age(self, now: datetime | None = None) -> QueueAgeInspection:
        if not self.items:
            return QueueAgeInspection(status="empty", age_seconds=0.0)
        return _inspect_raw_queue_age(self.items[0].model_dump_json(), now=now)

    def oldest_queued_age_seconds(self, now: datetime | None = None) -> float | None:
        return self.inspect_oldest_queued_age(now=now).age_seconds

    def dlq_inspect(self, limit: int = 20) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), MAX_DLQ_REPLAY_BATCH))
        return [_sanitize_job_metadata(j) for j in self.dlq[:bounded]]

    def dlq_replay_one(self, job_id: str) -> BackgroundJob | None:
        for idx, job in enumerate(self.dlq):
            if job.id != job_id:
                continue
            if job.task_name == "__malformed__" or job.raw_payload is not None:
                return None
            replayed = job.model_copy(
                update={
                    "attempts": 0,
                    "last_error": None,
                    "dlq_reason_code": None,
                    "claimed_at": None,
                    "next_retry_at": None,
                }
            )
            self.items.append(replayed)
            del self.dlq[idx]
            return replayed
        return None

    def dlq_replay_bounded(self, limit: int) -> dict[str, Any]:
        if limit < 1 or limit > MAX_DLQ_REPLAY_BATCH:
            raise ValueError(f"Replay limit must be between 1 and {MAX_DLQ_REPLAY_BATCH}")
        replayed_ids: list[str] = []
        skipped_malformed = 0
        remaining: list[BackgroundJob] = []
        for idx, job in enumerate(self.dlq):
            if idx >= limit:
                remaining.append(job)
                continue
            if job.task_name == "__malformed__" or job.raw_payload is not None:
                skipped_malformed += 1
                remaining.append(job)
                continue
            replayed = job.model_copy(
                update={
                    "attempts": 0,
                    "last_error": None,
                    "dlq_reason_code": None,
                    "claimed_at": None,
                    "next_retry_at": None,
                }
            )
            self.items.append(replayed)
            replayed_ids.append(replayed.id)
        self.dlq = remaining
        return {
            "requested_limit": limit,
            "replayed_count": len(replayed_ids),
            "replayed_job_ids": replayed_ids,
            "skipped_malformed": skipped_malformed,
            "remaining_dlq": len(self.dlq),
        }
