"""Regression tests for Phase 20 worker reliability, Redis BLMOVE/ACK, SIGTERM, and DLQ CLI."""

from __future__ import annotations

import time
from typing import Any

import pytest
from app.adapters.queue import BackgroundJob, InMemoryTaskQueue, RedisTaskQueue
from app.cli_dlq import run_dlq_cli
from app.core.observability import MetricsRegistry
from app.worker import TaskRegistry, WorkerRunner


class _FakeRedis:
    """Minimal in-memory Redis double implementing BLMOVE/LPUSH/RPUSH/LREM/LRANGE/HSET/HGET."""

    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.hashes: dict[str, dict[str, str]] = {}

    def lpush(self, key: str, value: str) -> int:
        lst = self.lists.setdefault(key, [])
        lst.insert(0, value)
        return len(lst)

    def rpush(self, key: str, value: str) -> int:
        lst = self.lists.setdefault(key, [])
        lst.append(value)
        return len(lst)

    def blmove(
        self, src_key: str, dst_key: str, _timeout: int, src: str = "RIGHT", dest: str = "LEFT"
    ) -> str | None:
        src_list = self.lists.setdefault(src_key, [])
        if not src_list:
            return None
        val = src_list.pop() if src == "RIGHT" else src_list.pop(0)
        dst_list = self.lists.setdefault(dst_key, [])
        if dest == "LEFT":
            dst_list.insert(0, val)
        else:
            dst_list.append(val)
        return val

    def lrem(self, key: str, count: int, value: str) -> int:
        lst = self.lists.setdefault(key, [])
        removed = 0
        new_lst: list[str] = []
        for item in lst:
            if item == value and (count == 0 or removed < abs(count)):
                removed += 1
                continue
            new_lst.append(item)
        self.lists[key] = new_lst
        return removed

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        lst = self.lists.setdefault(key, [])
        if end == -1:
            return list(lst[start:])
        return list(lst[start : end + 1])

    def llen(self, key: str) -> int:
        return len(self.lists.setdefault(key, []))

    def hset(self, key: str, field: str, value: str) -> int:
        self.hashes.setdefault(key, {})[field] = value
        return 1

    def hget(self, key: str, field: str) -> str | None:
        return self.hashes.get(key, {}).get(field)

    def hdel(self, key: str, field: str) -> int:
        return 1 if self.hashes.get(key, {}).pop(field, None) is not None else 0

    def close(self) -> None:
        return None


def _make_redis_queue() -> tuple[RedisTaskQueue, _FakeRedis]:
    fake = _FakeRedis()
    q = RedisTaskQueue.__new__(RedisTaskQueue)
    q.queue_name = "geobal:jobs"
    q.processing_name = "geobal:processing"
    q.processing_meta_key = "geobal:processing:meta"
    q.dlq_name = "geobal:dlq"
    q._client = fake
    return q, fake


def test_redis_blmove_ack_crash_recovery_and_malformed_quarantine() -> None:
    q, fake = _make_redis_queue()

    # 1. Malformed JSON quarantined to DLQ without crashing worker
    fake.lpush("geobal:jobs", "{not-valid-json")
    assert q.claim() is None
    assert q.queue_depth() == 0
    assert q.processing_depth() == 0
    assert q.dlq_count() == 1
    inspected = q.dlq_inspect(limit=5)
    assert inspected[0]["dlq_reason_code"] == "MALFORMED_PAYLOAD"

    # 2. Normal claim leaves job in processing until ACK
    job = BackgroundJob(task_name="system.ping", payload={"secret_token": "never-log"})
    q.enqueue(job)
    claimed = q.claim()
    assert claimed is not None
    cjob, raw = claimed
    assert cjob.id == job.id
    assert q.processing_depth() == 1
    assert q.queue_depth() == 0

    # Simulate worker crash -> processing job exceeds visibility timeout -> recovered
    for field in list(fake.hashes.get("geobal:processing:meta", {})):
        fake.hashes["geobal:processing:meta"][field] = str(time.time() - 600)
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 1
    assert q.processing_depth() == 0
    assert q.queue_depth() == 1

    # Re-claim & explicit ACK clears processing list
    claimed2 = q.claim()
    assert claimed2 is not None
    q.ack(claimed2[0].id, claimed2[1])
    assert q.processing_depth() == 0
    assert q.queue_depth() == 0


def test_worker_retry_backoff_dlq_duplicate_and_graceful_shutdown() -> None:
    q = InMemoryTaskQueue()
    registry = TaskRegistry()
    metrics = MetricsRegistry()
    calls: list[str] = []

    def handler(payload: dict[str, Any]) -> dict[str, Any]:
        calls.append(str(payload.get("k")))
        if payload.get("fail"):
            raise RuntimeError("boom")
        return {"ok": True}

    registry.register("task.work", handler)
    runner = WorkerRunner(queue=q, registry=registry, metrics=metrics)

    # Duplicate delivery executes cleanly (at-least-once semantics)
    q.enqueue(BackgroundJob(task_name="task.work", payload={"k": "dup-1"}))
    q.enqueue(BackgroundJob(task_name="task.work", payload={"k": "dup-1"}))
    assert runner.process_one() is True
    assert runner.process_one() is True
    assert calls == ["dup-1", "dup-1"]
    assert q.processing_depth() == 0

    # Exhausted retries move job to DLQ with explicit reason code
    fail_job = BackgroundJob(
        task_name="task.work", payload={"k": "bad", "fail": True}, max_attempts=2
    )
    q.enqueue(fail_job)
    assert runner.process_one() is True  # attempt 1 -> retried
    assert q.dlq_count() == 0
    assert q.items[0].next_retry_at is not None
    assert runner.process_one() is True  # attempt 2 -> DLQ
    assert q.dlq_count() == 1
    assert q.dlq[0].dlq_reason_code == "MAX_RETRIES_EXCEEDED"

    # Graceful shutdown stops claiming new jobs
    q.enqueue(BackgroundJob(task_name="task.work", payload={"k": "after-stop"}))
    runner.request_shutdown()
    assert runner.shutting_down is True
    assert runner.process_one() is False
    assert q.queue_depth() == 1

    # Metrics recorded
    prom = metrics.render_prometheus_text()
    assert "geobal_worker_jobs_total" in prom


def test_dlq_cli_inspect_replay_one_bounded_and_rejects_unbounded() -> None:
    q = InMemoryTaskQueue()
    j1 = BackgroundJob(task_name="system.ping", payload={"email": "hidden@example.com"})
    j2 = BackgroundJob(task_name="system.ping", payload={"n": 2})
    bad = BackgroundJob(task_name="__malformed__", raw_payload="{bad")
    q.send_to_dlq(j1, "err1", reason_code="MAX_RETRIES_EXCEEDED")
    q.send_to_dlq(j2, "err2", reason_code="MAX_RETRIES_EXCEEDED")
    q.send_to_dlq(bad, "JSONDecodeError", reason_code="MALFORMED_PAYLOAD")

    code, cnt = run_dlq_cli(["count"], queue=q)
    assert code == 0 and cnt["dlq_count"] == 3

    code, insp = run_dlq_cli(["inspect", "--limit", "10"], queue=q)
    assert code == 0
    # Sanitized inspection never exposes payload values
    assert "hidden@example.com" not in str(insp)

    # Rejects missing or out-of-range --limit
    assert run_dlq_cli(["replay"], queue=q)[0] == 2
    assert run_dlq_cli(["replay", "--limit", "0"], queue=q)[0] == 2
    assert run_dlq_cli(["replay", "--limit", "500"], queue=q)[0] == 2

    # Replay single job
    code, one = run_dlq_cli(["replay-one", "--job-id", j1.id], queue=q)
    assert code == 0 and one["replayed"] is True
    assert q.queue_depth() == 1

    # Malformed payload cannot be replayed
    code, bad_res = run_dlq_cli(["replay-one", "--job-id", bad.id], queue=q)
    assert code == 1 and bad_res["replayed"] is False

    # Bounded batch replay skips malformed payload cleanly
    code, batch = run_dlq_cli(["replay", "--limit", "5"], queue=q)
    assert code == 0
    assert batch["replayed_count"] == 1
    assert batch["skipped_malformed"] == 1
    assert batch["remaining_dlq"] == 1

    with pytest.raises(ValueError):
        q.dlq_replay_bounded(101)
