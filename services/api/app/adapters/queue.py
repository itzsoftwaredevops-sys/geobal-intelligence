"""Background job queue abstraction with Redis LPUSH/BRPOP and dead-letter queue support."""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

import redis
from pydantic import BaseModel, Field


class BackgroundJob(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    task_name: str
    payload: dict[str, Any] = Field(default_factory=dict)
    attempts: int = 0
    max_attempts: int = 3
    request_id: str | None = None
    last_error: str | None = None
    enqueued_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TaskQueueBackend(Protocol):
    def enqueue(self, job: BackgroundJob) -> str: ...
    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None: ...
    def send_to_dlq(self, job: BackgroundJob, error: str) -> None: ...


class RedisTaskQueue:
    """Lightweight Redis list queue (avoids heavyweight broker deps during early phases)."""

    def __init__(
        self,
        redis_url: str,
        queue_name: str = "geobal:jobs",
        dlq_name: str = "geobal:dlq",
        socket_timeout_seconds: float = 5.0,
    ) -> None:
        self.queue_name = queue_name
        self.dlq_name = dlq_name
        self._client = redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=socket_timeout_seconds,
            socket_connect_timeout=socket_timeout_seconds,
        )

    def enqueue(self, job: BackgroundJob) -> str:
        self._client.lpush(self.queue_name, job.model_dump_json())
        return job.id

    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None:
        result = self._client.brpop([self.queue_name], timeout=timeout_seconds)
        if not isinstance(result, (list, tuple)) or len(result) < 2:
            return None
        raw = result[1]
        return BackgroundJob.model_validate_json(str(raw))

    def send_to_dlq(self, job: BackgroundJob, error: str) -> None:
        failed = job.model_copy(update={"last_error": error})
        self._client.lpush(self.dlq_name, failed.model_dump_json())

    def close(self) -> None:
        self._client.close()


class InMemoryTaskQueue:
    """In-memory FIFO queue + DLQ for deterministic unit tests."""

    def __init__(self) -> None:
        self.items: deque[BackgroundJob] = deque()
        self.dlq: list[BackgroundJob] = []

    def enqueue(self, job: BackgroundJob) -> str:
        self.items.append(job)
        return job.id

    def dequeue(self, timeout_seconds: int = 1) -> BackgroundJob | None:
        _ = timeout_seconds
        if not self.items:
            return None
        return self.items.popleft()

    def send_to_dlq(self, job: BackgroundJob, error: str) -> None:
        self.dlq.append(job.model_copy(update={"last_error": error}))
