"""Phase 22 Track B5: Deterministic Redis queue-age, worker recovery, and durability tests.

IMPORTANT: These tests exercise RedisTaskQueue, WorkerRunner, RedisCacheAdapter, and
MetricsRegistry against a command-faithful in-memory Redis List/Hash fake. They do NOT
establish live Redis 7 server behavior or disk persistence durability.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from app.adapters.cache import RedisCacheAdapter
from app.adapters.queue import (
    MAX_JOB_PAYLOAD_BYTES,
    BackgroundJob,
    InMemoryTaskQueue,
    RedisTaskQueue,
)
from app.cli_dlq import run_dlq_cli
from app.core.logging import redact_presigned_urls
from app.core.observability import MetricsRegistry
from app.core.schemas import ComponentStatus
from app.worker import TaskRegistry, WorkerRunner, compute_retry_backoff_seconds
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

REPO_ROOT = Path(__file__).resolve().parents[3]


class _FakeRedisListHash:
    """Minimal command-faithful Redis List/Hash implementation with fault injection."""

    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.hashes: dict[str, dict[str, str]] = {}
        self.calls: list[str] = []
        self.fail_lindex: Exception | None = None
        self.fail_lrem: Exception | None = None
        self.fail_llen: Exception | None = None

    def lpush(self, key: str, value: str) -> int:
        self.calls.append("lpush")
        lst = self.lists.setdefault(key, [])
        lst.insert(0, str(value))
        return len(lst)

    def rpush(self, key: str, value: str) -> int:
        self.calls.append("rpush")
        lst = self.lists.setdefault(key, [])
        lst.append(str(value))
        return len(lst)

    def blmove(
        self,
        first_list: str,
        second_list: str,
        timeout: int,
        src: str = "RIGHT",
        dest: str = "LEFT",
    ) -> str | None:
        _ = timeout
        self.calls.append("blmove")
        src_lst = self.lists.get(first_list, [])
        if not src_lst:
            return None
        item = src_lst.pop() if src.upper() == "RIGHT" else src_lst.pop(0)
        dst_lst = self.lists.setdefault(second_list, [])
        if dest.upper() == "LEFT":
            dst_lst.insert(0, item)
        else:
            dst_lst.append(item)
        return item

    def lindex(self, key: str, index: int) -> str | None:
        self.calls.append("lindex")
        if self.fail_lindex is not None:
            raise self.fail_lindex
        lst = self.lists.get(key, [])
        try:
            return lst[index]
        except IndexError:
            return None

    def llen(self, key: str) -> int:
        self.calls.append("llen")
        if self.fail_llen is not None:
            raise self.fail_llen
        return len(self.lists.get(key, []))

    def lrange(self, key: str, start: int, end: int) -> list[str]:
        self.calls.append("lrange")
        lst = self.lists.get(key, [])
        if end == -1:
            return list(lst[start:])
        return list(lst[start : end + 1])

    def lrem(self, key: str, count: int, value: str) -> int:
        self.calls.append("lrem")
        if self.fail_lrem is not None:
            raise self.fail_lrem
        lst = self.lists.get(key, [])
        removed = 0
        new_lst: list[str] = []
        for item in lst:
            if item == value and (count == 0 or removed < abs(count)):
                removed += 1
                continue
            new_lst.append(item)
        self.lists[key] = new_lst
        return removed

    def hset(self, key: str, field: str, value: str) -> int:
        self.calls.append("hset")
        h = self.hashes.setdefault(key, {})
        is_new = field not in h
        h[field] = str(value)
        return 1 if is_new else 0

    def hget(self, key: str, field: str) -> str | None:
        self.calls.append("hget")
        return self.hashes.get(key, {}).get(field)

    def hdel(self, key: str, field: str) -> int:
        self.calls.append("hdel")
        h = self.hashes.get(key, {})
        if field in h:
            del h[field]
            return 1
        return 0

    def delete(self, key: str) -> int:
        existed = int(key in self.lists or key in self.hashes)
        self.lists.pop(key, None)
        self.hashes.pop(key, None)
        return existed

    def close(self) -> None:
        return None


def _make_fake_redis_queue() -> tuple[RedisTaskQueue, _FakeRedisListHash]:
    q = RedisTaskQueue(
        "redis://127.0.0.1:1/0",
        queue_name="geobal:b5:jobs",
        processing_name="geobal:b5:processing",
        processing_meta_key="geobal:b5:meta",
        dlq_name="geobal:b5:dlq",
    )
    fake = _FakeRedisListHash()
    q._client = fake
    return q, fake


# ---------------------------------------------------------------------------
# Workstream B — Queue-Age Semantic Contract (10 scenarios)
# ---------------------------------------------------------------------------


def test_queue_age_semantics_and_o1_lindex_behavior() -> None:
    q, fake = _make_fake_redis_queue()
    ref = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
    metrics = MetricsRegistry()

    # 1. Empty queue -> 0.0 (documented empty value)
    empty_res = q.inspect_oldest_queued_age(now=ref)
    assert empty_res.status == "empty"
    assert empty_res.age_seconds == 0.0
    assert q.oldest_queued_age_seconds(now=ref) == 0.0

    # 2 & 3. Multiple messages -> FIFO oldest at tail (-1), non-destructive & O(1) (no LRANGE)
    older = BackgroundJob(
        task_name="system.ping",
        payload={"user_id": "secret-user-1"},
        enqueued_at=ref - timedelta(seconds=120),
    )
    newer = BackgroundJob(
        task_name="system.ping",
        enqueued_at=ref - timedelta(seconds=15),
    )
    q.enqueue(older)
    q.enqueue(newer)
    fake.calls.clear()
    age_res = q.inspect_oldest_queued_age(now=ref)
    assert age_res.status == "ok"
    assert age_res.age_seconds == pytest.approx(120.0)
    assert q.queue_depth() == 2
    assert "lindex" in fake.calls
    assert "lrange" not in fake.calls

    # 4. Malformed JSON -> unknown (None), Prometheus renders NaN (never fabricated 0.0)
    q_mal, fake_mal = _make_fake_redis_queue()
    fake_mal.lpush(q_mal.queue_name, "{not-valid-json")
    mal_res = q_mal.inspect_oldest_queued_age(now=ref)
    assert mal_res.status == "malformed"
    assert mal_res.age_seconds is None
    assert q_mal.oldest_queued_age_seconds(now=ref) is None
    metrics.update_worker_queue_gauges(
        queue_depth=1, active_processing=0, dlq_depth=0, oldest_age_seconds=mal_res.age_seconds
    )
    prom_nan = metrics.render_prometheus_text()
    assert "geobal_worker_oldest_queued_job_age_seconds NaN" in prom_nan
    assert "secret-user-1" not in prom_nan
    assert older.id not in prom_nan

    # 5. Missing enqueued_at -> missing_timestamp (None), NOT fabricated current time
    q_miss, fake_miss = _make_fake_redis_queue()
    fake_miss.lpush(q_miss.queue_name, json.dumps({"id": "j1", "task_name": "system.ping"}))
    miss_res = q_miss.inspect_oldest_queued_age(now=ref)
    assert miss_res.status == "missing_timestamp"
    assert miss_res.age_seconds is None

    # 6. Invalid enqueued_at string -> invalid_timestamp (None)
    q_inv, fake_inv = _make_fake_redis_queue()
    fake_inv.lpush(
        q_inv.queue_name,
        json.dumps({"id": "j2", "task_name": "system.ping", "enqueued_at": "not-a-date"}),
    )
    inv_res = q_inv.inspect_oldest_queued_age(now=ref)
    assert inv_res.status == "invalid_timestamp"
    assert inv_res.age_seconds is None

    # 7. Future timestamp -> clamped to 0.0 (never negative)
    q_fut, _ = _make_fake_redis_queue()
    q_fut.enqueue(BackgroundJob(task_name="system.ping", enqueued_at=ref + timedelta(seconds=60)))
    fut_res = q_fut.inspect_oldest_queued_age(now=ref)
    assert fut_res.status == "future_clamped"
    assert fut_res.age_seconds == 0.0

    # 8. Naive timestamp normalized cleanly to UTC
    q_naive, fake_naive = _make_fake_redis_queue()
    fake_naive.lpush(
        q_naive.queue_name,
        json.dumps({"id": "j3", "task_name": "system.ping", "enqueued_at": "2026-12-25T11:59:00"}),
    )
    naive_res = q_naive.inspect_oldest_queued_age(now=ref.replace(tzinfo=None))
    assert naive_res.status == "ok"
    assert naive_res.age_seconds == pytest.approx(60.0)

    # 9. Redis unavailable & timeout -> unavailable (None)
    fake.fail_lindex = RedisConnectionError("redis://:pw@secret-host:6379/0")
    unavail = q.inspect_oldest_queued_age(now=ref)
    assert unavail.status == "unavailable"
    assert unavail.age_seconds is None
    assert "pw" not in (unavail.detail or "")

    fake.fail_lindex = RedisTimeoutError("timed out")
    to_res = q.inspect_oldest_queued_age(now=ref)
    assert to_res.status == "unavailable"
    assert to_res.age_seconds is None

    # 10. InMemoryTaskQueue matches empty/future/valid contract
    mem = InMemoryTaskQueue()
    assert mem.inspect_oldest_queued_age(now=ref).status == "empty"
    mem.enqueue(BackgroundJob(task_name="system.ping", enqueued_at=ref - timedelta(seconds=30)))
    assert mem.oldest_queued_age_seconds(now=ref) == pytest.approx(30.0)


# ---------------------------------------------------------------------------
# Workstreams C, E, F — BLMOVE, ACK Failure, Recovery, DLQ, Shutdown, Security
# ---------------------------------------------------------------------------


def test_blmove_ack_isolation_ack_failure_and_abandoned_recovery() -> None:
    q, fake = _make_fake_redis_queue()
    reg = TaskRegistry()
    metrics = MetricsRegistry()
    executed: list[str] = []

    def _ok(payload: dict[str, Any]) -> dict[str, Any]:
        executed.append(str(payload["id"]))
        return {"ok": True}

    reg.register("task.ok", _ok)
    runner = WorkerRunner(queue=q, registry=reg, metrics=metrics)

    # Enqueue two jobs; claim both so processing list has 2 entries
    j1 = BackgroundJob(task_name="task.ok", payload={"id": "j1"}, max_attempts=2)
    j2 = BackgroundJob(task_name="task.ok", payload={"id": "j2"}, max_attempts=2)
    q.enqueue(j1)
    q.enqueue(j2)
    claimed1 = q.claim()
    claimed2 = q.claim()
    assert claimed1 is not None and claimed2 is not None
    assert q.processing_depth() == 2 and q.queue_depth() == 0

    # ACK removes ONLY exact raw_entry; unrelated entry remains intact
    q.ack(claimed1[0].id, claimed1[1])
    assert q.processing_depth() == 1
    assert fake.lists[q.processing_name] == [claimed2[1]]

    # Abandoned recovery: non-expired entry stays untouched; expired entry recovers cleanly
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 0
    assert q.processing_depth() == 1
    # Backdate j2 meta timestamp beyond timeout
    from app.adapters.queue import _entry_digest

    fake.hashes[q.processing_meta_key][_entry_digest(claimed2[1])] = str(time.time() - 400)
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 1
    assert q.processing_depth() == 0 and q.queue_depth() == 1

    # Abandoned job reaching max_attempts moves to DLQ (ABANDONED_MAX_ATTEMPTS)
    claimed2_again = q.claim()
    assert claimed2_again is not None
    fake.hashes[q.processing_meta_key][_entry_digest(claimed2_again[1])] = str(time.time() - 400)
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 1
    assert q.dlq_count() == 1
    assert json.loads(fake.lists[q.dlq_name][0])["dlq_reason_code"] == "ABANDONED_MAX_ATTEMPTS"

    # ACK failure after successful handler: NOT marked completed, NOT sent to DLQ
    q3 = BackgroundJob(task_name="task.ok", payload={"id": "j3"}, max_attempts=2)
    q.enqueue(q3)
    fake.fail_lrem = RedisConnectionError("lost connection during ACK")
    assert runner.process_one() is True
    fake.fail_lrem = None
    assert "j3" in executed
    # Entry remains in processing for recovery under at-least-once semantics
    assert q.processing_depth() == 1
    prom = metrics.render_prometheus_text()
    assert 'geobal_worker_jobs_total{task_name="task.ok",outcome="ack_failed"} 1' in prom
    assert 'geobal_worker_jobs_total{task_name="task.ok",outcome="completed"}' not in prom
    assert 'geobal_worker_job_failures_total{task_name="task.ok",reason="ACK_FAILED"} 1' in prom


def test_malformed_quarantine_retry_dlq_shutdown_and_security_controls() -> None:
    q, fake = _make_fake_redis_queue()
    reg = TaskRegistry()
    metrics = MetricsRegistry()
    reg.register(
        "task.secret_fail",
        lambda _p: (_ for _ in ()).throw(
            RuntimeError("failed redis://:supersecretpw@host:6379/0")
        ),
    )
    runner = WorkerRunner(queue=q, registry=reg, metrics=metrics)

    # Malformed payload quarantined to DLQ and blocked from replay
    fake.lpush(q.queue_name, "{corrupt-entry")
    assert q.claim() is None
    assert q.processing_depth() == 0 and q.dlq_count() == 1
    mal_entry = json.loads(fake.lists[q.dlq_name][0])
    assert mal_entry["dlq_reason_code"] == "MALFORMED_PAYLOAD"
    assert q.dlq_replay_one(mal_entry["id"]) is None
    replay_res = q.dlq_replay_bounded(10)
    assert replay_res["replayed_count"] == 0 and replay_res["skipped_malformed"] == 1

    # Retry exhaustion + bounded backoff + secret redaction in stored DLQ error
    assert compute_retry_backoff_seconds(1) == 2.0
    assert compute_retry_backoff_seconds(3) == 8.0
    assert compute_retry_backoff_seconds(99) == 60.0
    fail_job = BackgroundJob(
        task_name="task.secret_fail", payload={"email": "p@ex.invalid"}, max_attempts=2
    )
    q.enqueue(fail_job)
    assert runner.process_one() is True  # attempt 1 -> retry
    assert runner.process_one() is True  # attempt 2 -> DLQ
    dlq_insp = run_dlq_cli(["inspect", "--limit", "10"], queue=q)[1]
    assert "supersecretpw" not in str(dlq_insp)
    assert "p@ex.invalid" not in str(dlq_insp)

    # Payload size limit rejected before enqueue
    oversized = BackgroundJob(
        task_name="system.ping",
        payload={"blob": "x" * (MAX_JOB_PAYLOAD_BYTES + 100)},
    )
    with pytest.raises(ValueError, match="maximum allowed size"):
        q.enqueue(oversized)
    with pytest.raises(ValueError, match="maximum allowed size"):
        InMemoryTaskQueue().enqueue(oversized)

    # Graceful shutdown stops claiming & release() returns job without burning attempts
    shut_job = BackgroundJob(task_name="system.ping", attempts=0, max_attempts=3)
    q.enqueue(shut_job)
    claimed = q.claim()
    assert claimed is not None
    q.release(claimed[0], claimed[1])
    assert q.processing_depth() == 0 and q.queue_depth() == 1
    assert json.loads(fake.lindex(q.queue_name, -1) or "{}")["attempts"] == 0
    runner.request_shutdown()
    assert runner.process_one() is False

    # Worker refresh_observability survives Redis outage without crashing
    fake.fail_llen = RedisConnectionError("redis://:topsecret@127.0.0.1:1/0")
    runner.refresh_observability()
    fake.fail_llen = None

    # RedisCacheAdapter.health_check() never leaks raw Redis error string / credentials
    bad_cache = RedisCacheAdapter("redis://:pw12345@127.0.0.1:1/0", socket_timeout_seconds=0.1)
    try:
        health = bad_cache.health_check()
        assert health.status == ComponentStatus.UNAVAILABLE
        assert "pw12345" not in (health.detail or "")
        assert "redis://" not in (health.detail or "")
    finally:
        bad_cache.close()

    # Centralized URI credential redaction covers redis/rediss/postgresql URIs
    for raw in (
        "redis://:secretpw@redis.internal:6379/0",
        "rediss://user:secretpw@redis.internal:6380/1",
        "postgresql+psycopg://app:secretpw@db.internal:5432/geobal",
    ):
        assert "secretpw" not in redact_presigned_urls(raw)

    # Compose durability baseline check (untouched & accurately documented as ephemeral)
    compose_text = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert '"--save", "", "--appendonly", "no"' in compose_text
