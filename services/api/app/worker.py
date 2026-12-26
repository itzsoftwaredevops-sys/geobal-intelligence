"""Reliable background worker runtime: claim/ack/nack, bounded retries, DLQ, and SIGTERM."""

from __future__ import annotations

import logging
import signal
import threading
import time
from collections.abc import Callable
from types import FrameType
from typing import Any
from uuid import UUID

from redis.exceptions import RedisError
from sqlalchemy.engine import Engine

from app.adapters.queue import RedisTaskQueue, TaskQueueBackend
from app.adapters.storage import (
    LocalFilesystemStorageAdapter,
    ObjectStorageBackend,
    S3ObjectStorageAdapter,
)
from app.core.config import get_settings
from app.core.logging import configure_logging, redact_presigned_urls, request_id_ctx
from app.core.observability import MetricsRegistry
from app.db.session import create_db_engine, make_session_factory
from app.services.privacy import process_account_deletion

logger = logging.getLogger("geobal.worker")

TaskHandler = Callable[[dict[str, Any]], dict[str, Any]]


def compute_retry_backoff_seconds(attempt: int, base: float = 2.0, cap: float = 60.0) -> float:
    """Bounded exponential retry backoff."""
    return min(cap, base * (2 ** max(0, attempt - 1)))


class TaskRegistry:
    """Registry mapping task names to handler callables."""

    def __init__(self) -> None:
        self._handlers: dict[str, TaskHandler] = {}

    def register(self, name: str, handler: TaskHandler) -> None:
        self._handlers[name] = handler

    def get(self, name: str) -> TaskHandler | None:
        return self._handlers.get(name)


def build_default_registry(
    *,
    db_engine: Engine | None = None,
    storage: ObjectStorageBackend | None = None,
    queue: TaskQueueBackend | None = None,
    metrics: MetricsRegistry | None = None,
) -> TaskRegistry:
    registry = TaskRegistry()
    registry.register("system.ping", lambda payload: {"pong": True, "echo_keys": sorted(payload)})
    registry.register(
        "reports.post_export_audit",
        lambda payload: {"audited": True, "report_id": payload.get("report_id")},
    )
    if db_engine is not None and storage is not None:
        session_factory = make_session_factory(db_engine)

        def _handle_account_deletion(payload: dict[str, Any]) -> dict[str, Any]:
            deletion_id = UUID(str(payload["deletion_request_id"]))
            with session_factory() as db:
                req = process_account_deletion(
                    db,
                    storage,
                    deletion_id,
                    queue=queue,
                    request_id=request_id_ctx.get(),
                    metrics=metrics,
                )
                return {
                    "deletion_request_id": str(req.id),
                    "status": req.status,
                    "objects_pending": len(req.pending_object_keys or []),
                }

        registry.register("privacy.process_account_deletion", _handle_account_deletion)
    return registry


class WorkerRunner:
    """At-least-once job runner with explicit ACK/NACK, abandoned-job recovery, and SIGTERM."""

    def __init__(
        self,
        queue: TaskQueueBackend,
        registry: TaskRegistry,
        *,
        metrics: MetricsRegistry | None = None,
        db_engine: Engine | None = None,
        worker_id: str | None = None,
        visibility_timeout_seconds: int = 300,
        recovery_interval_seconds: float = 30.0,
    ) -> None:
        self.queue = queue
        self.registry = registry
        self.metrics = metrics
        self.db_engine = db_engine
        self.worker_id = worker_id or f"worker-{id(self)}"
        self.visibility_timeout_seconds = visibility_timeout_seconds
        self.recovery_interval_seconds = recovery_interval_seconds
        self._stop_event = threading.Event()

    def reconcile_pending_durable_jobs(self, *, requeue_queued: bool = False) -> int:
        if self.db_engine is None:
            return 0
        from app.services.job_reconciliation import reconcile_durable_jobs

        session_factory = make_session_factory(self.db_engine)
        with session_factory() as db:
            summary = reconcile_durable_jobs(
                db,
                self.queue,
                requeue_queued=requeue_queued,
                metrics=self.metrics,
            )
            return (
                summary.dispatched_pending
                + summary.dispatched_retries
                + summary.recovered_stale
                + summary.requeued_missing
            )

    def request_shutdown(self, _signum: int | None = None, _frame: FrameType | None = None) -> None:
        """Stop claiming new jobs after the current job finishes cleanly."""
        self._stop_event.set()
        logger.info("worker_shutdown_requested")

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.request_shutdown)
        signal.signal(signal.SIGINT, self.request_shutdown)

    @property
    def shutting_down(self) -> bool:
        return self._stop_event.is_set()

    def _record_metric(self, task_name: str, outcome: str) -> None:
        if self.metrics is not None:
            self.metrics.record_worker_job(task_name, outcome)

    def refresh_observability(self, now_ts: float | None = None) -> None:
        """Update worker heartbeat and queue depth/age gauges with low-cardinality labels."""
        if self.metrics is None:
            return
        self.metrics.record_worker_heartbeat(time.time() if now_ts is None else now_ts)
        try:
            self.metrics.update_worker_queue_gauges(
                queue_depth=self.queue.queue_depth(),
                active_processing=self.queue.processing_depth(),
                dlq_depth=self.queue.dlq_count(),
                oldest_age_seconds=self.queue.oldest_queued_age_seconds(),
            )
        except (RedisError, OSError, TimeoutError) as exc:
            logger.warning(
                "worker_observability_refresh_failed",
                extra={"extra_fields": {"error_type": type(exc).__name__}},
            )

    def process_one(self, timeout_seconds: int = 1) -> bool:
        if self._stop_event.is_set():
            return False

        self.refresh_observability()
        claimed = self.queue.claim(timeout_seconds=timeout_seconds)
        if claimed is None:
            return False

        self.refresh_observability()
        job, raw_entry = claimed
        corr_id = job.correlation_id or job.request_id
        token = request_id_ctx.set(corr_id)
        started = time.perf_counter()
        try:
            handler = self.registry.get(job.task_name)
            if handler is None:
                self.queue.send_to_dlq(
                    job,
                    f"Unknown task: {job.task_name}",
                    reason_code="UNKNOWN_TASK",
                    raw_entry=raw_entry,
                )
                self._record_metric(job.task_name, "dlq_unknown_task")
                if self.metrics is not None:
                    self.metrics.record_worker_job_failure(job.task_name, "UNKNOWN_TASK")
                    self.metrics.record_worker_job_duration(
                        job.task_name, time.perf_counter() - started
                    )
                logger.error(
                    "job_unknown_task",
                    extra={
                        "extra_fields": {
                            "job_id": job.id,
                            "correlation_id": corr_id,
                            "task_name": job.task_name,
                            "dlq_reason_code": "UNKNOWN_TASK",
                        }
                    },
                )
                return True

            if self._stop_event.is_set():
                # Graceful shutdown raced with claim: return job cleanly without burning attempts.
                self.queue.release(job, raw_entry)
                self._record_metric(job.task_name, "released_shutdown")
                return True

            attempt_job = job.model_copy(update={"attempts": job.attempts + 1})
            durable_job_id_raw = attempt_job.payload.get("_durable_job_id")
            durable_claim_version: int | None = None
            durable_uuid: UUID | None = None
            if durable_job_id_raw and self.db_engine is not None:
                from app.services.job_reconciliation import claim_durable_job

                durable_uuid = UUID(str(durable_job_id_raw))
                with make_session_factory(self.db_engine)() as dbs:
                    claim = claim_durable_job(
                        dbs,
                        durable_uuid,
                        worker_id=self.worker_id,
                        lease_seconds=self.visibility_timeout_seconds,
                    )
                if not claim.claimed:
                    self.queue.ack(attempt_job.id, raw_entry)
                    self._record_metric(attempt_job.task_name, "duplicate_skipped")
                    return True
                durable_claim_version = claim.version

            handler_succeeded = False
            try:
                handler(attempt_job.payload)
                handler_succeeded = True
                if durable_uuid is not None and durable_claim_version is not None and (
                    self.db_engine is not None
                ):
                    from app.services.job_reconciliation import complete_durable_job

                    with make_session_factory(self.db_engine)() as dbs:
                        complete_durable_job(
                            dbs,
                            durable_uuid,
                            expected_version=durable_claim_version,
                            worker_id=self.worker_id,
                            metrics=self.metrics,
                        )
            except Exception as exc:
                duration_s = time.perf_counter() - started
                error_code = type(exc).__name__
                raw_err = redact_presigned_urls(str(exc)) if str(exc) else error_code
                safe_error = raw_err[:200]
                if durable_uuid is not None and durable_claim_version is not None and (
                    self.db_engine is not None
                ):
                    from app.services.job_reconciliation import fail_durable_job

                    with make_session_factory(self.db_engine)() as dbs:
                        fail_durable_job(
                            dbs,
                            durable_uuid,
                            expected_version=durable_claim_version,
                            worker_id=self.worker_id,
                            error_code=error_code,
                            error_summary=safe_error,
                            retryable=True,
                            backoff_seconds=compute_retry_backoff_seconds(attempt_job.attempts),
                            metrics=self.metrics,
                        )
                if self.metrics is not None:
                    self.metrics.record_worker_job_duration(attempt_job.task_name, duration_s)
                if attempt_job.attempts < attempt_job.max_attempts:
                    backoff = compute_retry_backoff_seconds(attempt_job.attempts)
                    self.queue.nack_retry(
                        attempt_job,
                        raw_entry,
                        safe_error,
                        backoff_seconds=backoff,
                    )
                    self._record_metric(attempt_job.task_name, "retried")
                    if self.metrics is not None:
                        self.metrics.record_worker_job_failure(attempt_job.task_name, "RETRY")
                    logger.warning(
                        "job_retried",
                        extra={
                            "extra_fields": {
                                "job_id": attempt_job.id,
                                "correlation_id": corr_id,
                                "task_name": attempt_job.task_name,
                                "attempts": attempt_job.attempts,
                                "max_attempts": attempt_job.max_attempts,
                                "backoff_seconds": backoff,
                                "error_type": error_code,
                            }
                        },
                    )
                else:
                    self.queue.send_to_dlq(
                        attempt_job,
                        safe_error,
                        reason_code="MAX_RETRIES_EXCEEDED",
                        raw_entry=raw_entry,
                    )
                    self._record_metric(attempt_job.task_name, "dlq_max_retries")
                    if self.metrics is not None:
                        self.metrics.record_worker_job_failure(
                            attempt_job.task_name, "MAX_RETRIES_EXCEEDED"
                        )
                    logger.error(
                        "job_sent_to_dlq",
                        extra={
                            "extra_fields": {
                                "job_id": attempt_job.id,
                                "correlation_id": corr_id,
                                "task_name": attempt_job.task_name,
                                "attempts": attempt_job.attempts,
                                "max_attempts": attempt_job.max_attempts,
                                "dlq_reason_code": "MAX_RETRIES_EXCEEDED",
                                "error_type": error_code,
                            }
                        },
                    )

            if handler_succeeded:
                try:
                    self.queue.ack(attempt_job.id, raw_entry)
                except Exception as ack_exc:
                    # Do NOT report completed or send a succeeded job to DLQ; leave in processing
                    # for abandoned-job recovery under at-least-once + idempotency semantics.
                    ack_error_code = type(ack_exc).__name__
                    self._record_metric(attempt_job.task_name, "ack_failed")
                    if self.metrics is not None:
                        self.metrics.record_worker_job_failure(
                            attempt_job.task_name, "ACK_FAILED"
                        )
                    logger.error(
                        "job_ack_failed",
                        extra={
                            "extra_fields": {
                                "job_id": attempt_job.id,
                                "correlation_id": corr_id,
                                "task_name": attempt_job.task_name,
                                "attempts": attempt_job.attempts,
                                "error_type": ack_error_code,
                            }
                        },
                    )
                else:
                    duration_s = time.perf_counter() - started
                    duration_ms = round(duration_s * 1000, 2)
                    self._record_metric(attempt_job.task_name, "completed")
                    if self.metrics is not None:
                        self.metrics.record_worker_job_duration(attempt_job.task_name, duration_s)
                    logger.info(
                        "job_completed",
                        extra={
                            "extra_fields": {
                                "job_id": attempt_job.id,
                                "correlation_id": corr_id,
                                "task_name": attempt_job.task_name,
                                "attempts": attempt_job.attempts,
                                "max_attempts": attempt_job.max_attempts,
                                "duration_ms": duration_ms,
                            }
                        },
                    )
            return True
        finally:
            self.refresh_observability()
            request_id_ctx.reset(token)

    def run_forever(self) -> None:
        logger.info("GEOBAL background worker started")
        last_recovery = 0.0
        while not self._stop_event.is_set():
            now = time.monotonic()
            if now - last_recovery >= self.recovery_interval_seconds:
                recovered = self.queue.requeue_abandoned(
                    visibility_timeout_seconds=self.visibility_timeout_seconds
                )
                if recovered:
                    if self.metrics is not None:
                        self.metrics.record_worker_recovery(recovered)
                    logger.warning(
                        "worker_recovered_abandoned_jobs",
                        extra={"extra_fields": {"recovered_count": recovered}},
                    )
                last_recovery = now
            self.process_one(timeout_seconds=2)
        self.refresh_observability()
        logger.info("GEOBAL background worker stopped cleanly")


def main() -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, service_name="geobal-worker")
    engine = create_db_engine(settings.database_url, echo=settings.db_echo)
    storage: ObjectStorageBackend
    if settings.storage_backend == "s3":
        storage = S3ObjectStorageAdapter(
            endpoint_url=settings.s3_endpoint_url,
            region=settings.s3_region,
            bucket=settings.s3_bucket,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
            timeout_seconds=settings.s3_timeout_seconds,
            addressing_style=settings.s3_addressing_style,
            verify_tls=settings.s3_verify_tls,
            max_object_bytes=settings.max_upload_bytes,
        )
    else:
        storage = LocalFilesystemStorageAdapter(settings.local_storage_dir)

    queue = RedisTaskQueue(settings.redis_url)
    metrics = MetricsRegistry()
    runner = WorkerRunner(
        queue=queue,
        registry=build_default_registry(
            db_engine=engine, storage=storage, queue=queue, metrics=metrics
        ),
        metrics=metrics,
    )
    runner.install_signal_handlers()
    try:
        runner.run_forever()
    finally:
        queue.close()
        engine.dispose()


if __name__ == "__main__":
    main()
