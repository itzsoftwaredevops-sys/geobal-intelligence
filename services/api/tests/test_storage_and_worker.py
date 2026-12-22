"""Tests for object storage safety, S3 SigV4 presigning, and worker retry/DLQ semantics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from app.adapters.queue import BackgroundJob, InMemoryTaskQueue, RedisTaskQueue
from app.adapters.storage import (
    LocalFilesystemStorageAdapter,
    S3ObjectStorageAdapter,
    validate_object_key,
)
from app.worker import TaskRegistry, WorkerRunner


def test_storage_rejects_path_traversal_and_unsafe_keys() -> None:
    for bad in ["../secret.env", "/abs/path.jpg", "a\\b.jpg", "", "bad key with spaces.jpg"]:
        with pytest.raises(ValueError):
            validate_object_key(bad)


def test_local_storage_round_trip(tmp_path: Path) -> None:
    store = LocalFilesystemStorageAdapter(tmp_path / "media")
    key = store.put_bytes("orgs/demo/obs/1/leaf.jpg", b"jpeg-bytes", "image/jpeg")
    assert key == "orgs/demo/obs/1/leaf.jpg"
    assert store.get_bytes(key) == b"jpeg-bytes"
    assert store.presign_url(key, expires_in=300).startswith("local://orgs/demo/obs/1/leaf.jpg")
    store.delete(key)
    assert store.health_check().status == "healthy"


def test_s3_presign_url_contains_sigv4_parameters() -> None:
    s3 = S3ObjectStorageAdapter(
        endpoint_url="http://localhost:9000",
        region="us-east-1",
        bucket="geobal-private-media",
        access_key_id="AKIAEXAMPLE",
        secret_access_key="SECRETEXAMPLEKEY",  # noqa: S106
    )
    url = s3.presign_url("orgs/demo/obs/1/img.jpg", method="GET", expires_in=600)
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in url
    assert "X-Amz-Expires=600" in url
    assert "X-Amz-Signature=" in url
    assert "/geobal-private-media/orgs/demo/obs/1/img.jpg" in url


def test_worker_processes_retries_and_dlq() -> None:
    queue = InMemoryTaskQueue()
    registry = TaskRegistry()
    attempts: list[int] = []

    def flaky_handler(payload: dict[str, Any]) -> dict[str, Any]:
        attempts.append(1)
        if len(attempts) < 2:
            raise RuntimeError("transient error")
        return {"ok": payload.get("id")}

    def always_fail(_payload: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("permanent failure")

    registry.register("task.flaky", flaky_handler)
    registry.register("task.fail", always_fail)

    runner = WorkerRunner(queue=queue, registry=registry)
    queue.enqueue(BackgroundJob(task_name="task.flaky", payload={"id": 1}, max_attempts=3))
    assert runner.process_one() is True  # fails attempt 1, re-queued
    assert len(queue.dlq) == 0
    assert runner.process_one() is True  # succeeds attempt 2
    assert len(attempts) == 2

    queue.enqueue(BackgroundJob(task_name="task.fail", max_attempts=2))
    runner.process_one()
    runner.process_one()
    assert len(queue.dlq) == 1
    assert queue.dlq[0].last_error == "permanent failure"

    queue.enqueue(BackgroundJob(task_name="task.unknown"))
    runner.process_one()
    assert len(queue.dlq) == 2


def test_redis_task_queue_dequeue_handles_none_tuple_and_list() -> None:
    job = BackgroundJob(task_name="task.sample", payload={"field": "a"})
    payload = job.model_dump_json()

    class _StubRedis:
        def __init__(self, responses: list[Any]) -> None:
            self._responses = list(responses)

        def brpop(self, _keys: list[str], timeout: int = 1) -> Any:
            _ = timeout
            return self._responses.pop(0)

    q = RedisTaskQueue.__new__(RedisTaskQueue)
    q.queue_name = "geobal:jobs"
    q.dlq_name = "geobal:dlq"
    q._client = _StubRedis(  # type: ignore[assignment]
        [
            None,
            ("geobal:jobs", payload),
            ["geobal:jobs", payload],
            ("geobal:jobs",),
        ]
    )

    assert q.dequeue() is None
    from_tuple = q.dequeue()
    assert from_tuple is not None and from_tuple.id == job.id
    from_list = q.dequeue()
    assert from_list is not None and from_list.id == job.id
    assert q.dequeue() is None
