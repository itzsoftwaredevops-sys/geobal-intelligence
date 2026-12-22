"""Lightweight background worker runtime with retry and dead-letter queue handling."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from app.adapters.queue import RedisTaskQueue, TaskQueueBackend
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx

logger = logging.getLogger("geobal.worker")

TaskHandler = Callable[[dict[str, Any]], dict[str, Any]]


class TaskRegistry:
    """Registry mapping task names to pure handler callables."""

    def __init__(self) -> None:
        self._handlers: dict[str, TaskHandler] = {}

    def register(self, name: str, handler: TaskHandler) -> None:
        self._handlers[name] = handler

    def get(self, name: str) -> TaskHandler | None:
        return self._handlers.get(name)


def build_default_registry() -> TaskRegistry:
    registry = TaskRegistry()
    registry.register("system.ping", lambda payload: {"pong": True, "echo": payload})
    registry.register(
        "reports.post_export_audit",
        lambda payload: {"audited": True, "report_id": payload.get("report_id")},
    )
    return registry


class WorkerRunner:
    """Processes queued jobs with bounded retries and DLQ isolation."""

    def __init__(self, queue: TaskQueueBackend, registry: TaskRegistry) -> None:
        self.queue = queue
        self.registry = registry

    def process_one(self, timeout_seconds: int = 1) -> bool:
        job = self.queue.dequeue(timeout_seconds=timeout_seconds)
        if job is None:
            return False

        token = request_id_ctx.set(job.request_id)
        try:
            handler = self.registry.get(job.task_name)
            if handler is None:
                self.queue.send_to_dlq(job, f"Unknown task: {job.task_name}")
                logger.error(
                    "job_unknown_task",
                    extra={"extra_fields": {"job_id": job.id, "task_name": job.task_name}},
                )
                return True

            attempt_job = job.model_copy(update={"attempts": job.attempts + 1})
            try:
                handler(attempt_job.payload)
                logger.info(
                    "job_completed",
                    extra={
                        "extra_fields": {
                            "job_id": attempt_job.id,
                            "task_name": attempt_job.task_name,
                            "attempts": attempt_job.attempts,
                        }
                    },
                )
            except Exception as exc:
                error_msg = str(exc)
                if attempt_job.attempts < attempt_job.max_attempts:
                    self.queue.enqueue(attempt_job.model_copy(update={"last_error": error_msg}))
                    logger.warning(
                        "job_retried",
                        extra={
                            "extra_fields": {
                                "job_id": attempt_job.id,
                                "attempts": attempt_job.attempts,
                                "error": error_msg,
                            }
                        },
                    )
                else:
                    self.queue.send_to_dlq(attempt_job, error_msg)
                    logger.error(
                        "job_sent_to_dlq",
                        extra={"extra_fields": {"job_id": attempt_job.id, "error": error_msg}},
                    )
            return True
        finally:
            request_id_ctx.reset(token)

    def run_forever(self) -> None:
        logger.info("GEOBAL background worker started")
        try:
            while True:
                self.process_one(timeout_seconds=2)
        except KeyboardInterrupt:
            logger.info("GEOBAL background worker stopped")


def main() -> None:
    settings = get_settings()
    configure_logging(level=settings.log_level, service_name="geobal-worker")
    queue = RedisTaskQueue(settings.redis_url)
    runner = WorkerRunner(queue=queue, registry=build_default_registry())
    runner.run_forever()


if __name__ == "__main__":
    main()
