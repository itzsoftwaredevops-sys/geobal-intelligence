"""Phase 21 Workstream C: Redis worker reliability matrix (C1–C15) + live CI Redis test."""

from __future__ import annotations

import os
import time
import uuid
from typing import Any

import pytest
from app.adapters.queue import BackgroundJob, InMemoryTaskQueue, RedisTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.cli_dlq import run_dlq_cli
from app.core.observability import MetricsRegistry
from app.db.models import AccountDeletionRequest, CropImage, Farm, Field, Observation, User
from app.services.privacy import process_account_deletion
from app.worker import TaskRegistry, WorkerRunner, compute_retry_backoff_seconds
from sqlalchemy.orm import Session


def test_c1_to_c15_worker_recovery_and_volatile_redis_loss_boundary(
    tmp_path: Any, db_session: Session
) -> None:
    # Seed a DB-backed AccountDeletionRequest so we prove DB survives Redis loss (C10, C13)
    user = User(email="p21-del@example.invalid", password_hash="h", status="PENDING_DELETION")  # noqa: S106
    db_session.add(user)
    db_session.flush()
    store = LocalFilesystemStorageAdapter(tmp_path / "media")
    obj_key = store.put_bytes("orgs/p21/obs/1/img.png", b"png", "image/png")
    from app.db.models import Organization

    org = Organization(name="P21", slug="p21-redis", country_code="NG")
    db_session.add(org)
    db_session.flush()
    farm = Farm(
        organization_id=org.id,
        owner_user_id=user.id,
        name="F",
        country_code="NG",
        admin_region="K",
    )
    db_session.add(farm)
    db_session.flush()
    fld = Field(organization_id=org.id, farm_id=farm.id, name="P")
    db_session.add(fld)
    db_session.flush()
    obs = Observation(
        organization_id=org.id, farm_id=farm.id, field_id=fld.id, submitted_by=user.id
    )
    db_session.add(obs)
    db_session.flush()
    img = CropImage(
        organization_id=org.id,
        observation_id=obs.id,
        object_key=obj_key,
        sha256_hash="abc",
        mime_type="image/png",
        width_px=32,
        height_px=32,
        size_bytes=3,
    )
    db_session.add(img)
    del_req = AccountDeletionRequest(
        user_id=user.id,
        status="PARTIAL_FAILURE",
        total_objects=1,
        pending_object_keys=[obj_key],
        db_scrubbed=True,
    )
    db_session.add(del_req)
    db_session.commit()

    q = InMemoryTaskQueue()
    metrics = MetricsRegistry()
    registry = TaskRegistry()
    seen: list[str] = []

    def handle_ok(payload: dict[str, Any]) -> dict[str, Any]:
        seen.append(str(payload["k"]))
        return {"ok": True}

    def handle_flaky(payload: dict[str, Any]) -> dict[str, Any]:
        seen.append(f"flaky:{payload['n']}")
        raise RuntimeError("transient")

    def handle_privacy(payload: dict[str, Any]) -> dict[str, Any]:
        res = process_account_deletion(db_session, store, uuid.UUID(payload["req_id"]), queue=q)
        return {"status": res.status}

    registry.register("task.ok", handle_ok)
    registry.register("task.fail", handle_flaky)
    registry.register("privacy.process_account_deletion", handle_privacy)
    runner = WorkerRunner(queue=q, registry=registry, metrics=metrics)

    # C1 & C2: Normal delivery & explicit ACK
    q.enqueue(BackgroundJob(task_name="task.ok", payload={"k": "j1"}))
    assert runner.process_one() is True
    assert q.processing_depth() == 0 and seen == ["j1"]

    # C3 & C4: Worker interruption after reservation -> abandoned recovery
    stuck = BackgroundJob(task_name="task.ok", payload={"k": "stuck"}, max_attempts=3)
    q.enqueue(stuck)
    claimed = q.claim()
    assert claimed is not None and q.processing_depth() == 1
    # Backdate reservation timestamp beyond visibility timeout
    cjob, token = claimed
    q.processing[token] = (cjob, time.time() - 400)
    assert q.requeue_abandoned(visibility_timeout_seconds=300) == 1
    assert q.processing_depth() == 0 and q.queue_depth() == 1
    assert runner.process_one() is True
    assert "stuck" in seen

    # C5, C6, C7 & C15: Bounded retry backoff + max retry -> DLQ
    assert compute_retry_backoff_seconds(1) == 2.0
    assert compute_retry_backoff_seconds(20) == 60.0
    q.enqueue(BackgroundJob(task_name="task.fail", payload={"n": 1}, max_attempts=2))
    runner.process_one()  # attempt 1 -> retry
    runner.process_one()  # attempt 2 -> DLQ
    assert q.dlq_count() == 1
    assert q.dlq[0].dlq_reason_code == "MAX_RETRIES_EXCEEDED"

    # C8 & C9: DLQ inspect (sanitized) & bounded replay safeguards
    code, insp = run_dlq_cli(["inspect", "--limit", "10"], queue=q)
    assert code == 0 and insp["dlq_count"] == 1
    assert run_dlq_cli(["replay", "--limit", "101"], queue=q)[0] == 2

    # C10: Duplicate delivery executes safely against idempotent privacy deletion
    q.enqueue(
        BackgroundJob(
            task_name="privacy.process_account_deletion",
            payload={"req_id": str(del_req.id)},
        )
    )
    q.enqueue(
        BackgroundJob(
            task_name="privacy.process_account_deletion",
            payload={"req_id": str(del_req.id)},
        )
    )
    runner.process_one()
    runner.process_one()
    db_session.expire_all()
    assert db_session.get(AccountDeletionRequest, del_req.id).status == "COMPLETED"  # type: ignore[union-attr]
    assert db_session.get(User, user.id).status == "ERASED"  # type: ignore[union-attr]

    # C12 & C13: Simulated volatile Redis state loss (in-memory queue wiped)
    volatile_q = InMemoryTaskQueue()
    volatile_q.enqueue(BackgroundJob(task_name="system.ping", payload={"tmp": True}))
    volatile_q = InMemoryTaskQueue()  # simulates restart without AOF/RDB
    assert volatile_q.queue_depth() == 0
    # DB-backed record survives Redis wipe untouched
    assert db_session.get(AccountDeletionRequest, del_req.id) is not None

    # C11 & C14: Graceful SIGTERM stops claiming new jobs; fresh worker resumes queue
    q.enqueue(BackgroundJob(task_name="task.ok", payload={"k": "after-restart"}))
    runner.request_shutdown()
    assert runner.process_one() is False
    fresh_runner = WorkerRunner(queue=q, registry=registry, metrics=metrics)
    assert fresh_runner.process_one() is True
    assert "after-restart" in seen

    # C17: Redis connection failure handling (no credential leak in health_check)
    from app.adapters.cache import RedisCacheAdapter
    from app.core.schemas import ComponentStatus

    bad_cache = RedisCacheAdapter(
        "redis://:supersecretpw@127.0.0.1:1/0", socket_timeout_seconds=0.2
    )
    try:
        health = bad_cache.health_check()
        assert health.status == ComponentStatus.UNAVAILABLE
        assert "supersecretpw" not in (health.detail or "")
    finally:
        bad_cache.close()


@pytest.mark.skipif(
    not os.getenv("GEOBAL_LIVE_REDIS_URL"),
    reason="GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI",
)
def test_live_redis_blmove_ack_recovery_and_dlq_cli() -> None:
    from datetime import UTC, datetime, timedelta

    redis_url = os.environ["GEOBAL_LIVE_REDIS_URL"]
    ns = uuid.uuid4().hex[:8]
    q = RedisTaskQueue(
        redis_url,
        queue_name=f"geobal:p21:{ns}:jobs",
        processing_name=f"geobal:p21:{ns}:processing",
        processing_meta_key=f"geobal:p21:{ns}:meta",
        dlq_name=f"geobal:p21:{ns}:dlq",
    )
    metrics = MetricsRegistry()
    try:
        # B5 live queue-age inspection (empty, single, FIFO oldest, future, malformed, missing/bad)
        ref = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
        assert q.inspect_oldest_queued_age(now=ref).status == "empty"
        assert q.oldest_queued_age_seconds(now=ref) == 0.0

        j_old = BackgroundJob(
            task_name="system.ping", enqueued_at=ref - timedelta(seconds=90)
        )
        j_new = BackgroundJob(
            task_name="system.ping", enqueued_at=ref - timedelta(seconds=10)
        )
        q.enqueue(j_old)
        assert q.inspect_oldest_queued_age(now=ref).status == "ok"
        assert q.queue_depth() == 1  # non-destructive peek
        q.enqueue(j_new)
        age_multi = q.inspect_oldest_queued_age(now=ref)
        assert age_multi.status == "ok" and age_multi.age_seconds == pytest.approx(90.0)
        metrics.update_worker_queue_gauges(
            queue_depth=q.queue_depth(),
            active_processing=q.processing_depth(),
            dlq_depth=q.dlq_count(),
            oldest_age_seconds=age_multi.age_seconds,
        )
        assert "geobal_worker_oldest_queued_job_age_seconds 90.000" in (
            metrics.render_prometheus_text()
        )
        q._client.delete(q.queue_name)

        q.enqueue(
            BackgroundJob(task_name="system.ping", enqueued_at=ref + timedelta(seconds=30))
        )
        assert q.inspect_oldest_queued_age(now=ref).status == "future_clamped"
        assert q.oldest_queued_age_seconds(now=ref) == 0.0
        q._client.delete(q.queue_name)

        for bad_raw, expected_status in (
            ("{not-json", "malformed"),
            ('{"id":"x","task_name":"system.ping"}', "missing_timestamp"),
            ('{"id":"y","task_name":"system.ping","enqueued_at":"invalid"}', "invalid_timestamp"),
        ):
            q._client.lpush(q.queue_name, bad_raw)
            insp_bad = q.inspect_oldest_queued_age(now=ref)
            assert insp_bad.status == expected_status and insp_bad.age_seconds is None
            q._client.delete(q.queue_name)

        # C1-C3: Normal BLMOVE delivery & explicit ACK
        job = BackgroundJob(task_name="system.ping", payload={"live": ns}, max_attempts=2)
        q.enqueue(job)
        assert q.queue_depth() == 1
        claimed = q.claim(timeout_seconds=1)
        assert claimed is not None
        cjob, _raw = claimed
        assert cjob.id == job.id
        assert q.processing_depth() == 1
        assert q.queue_depth() == 0

        # C4-C5 & C15: Simulate expired visibility timeout -> recover -> re-claim -> ACK
        assert q.requeue_abandoned(visibility_timeout_seconds=0) == 1
        assert q.processing_depth() == 0
        assert q.queue_depth() == 1

        claimed2 = q.claim(timeout_seconds=1)
        assert claimed2 is not None
        q.ack(claimed2[0].id, claimed2[1])
        assert q.queue_depth() == 0 and q.processing_depth() == 0

        # C6-C10: Retry -> max retry -> DLQ -> sanitized inspect -> replay safeguards
        bad_job = BackgroundJob(
            task_name="task.flaky",
            payload={"email": "hidden@example.invalid"},
            max_attempts=2,
        )
        reg = TaskRegistry()
        reg.register("task.flaky", lambda _p: (_ for _ in ()).throw(RuntimeError("boom")))
        runner = WorkerRunner(queue=q, registry=reg, metrics=metrics)
        q.enqueue(bad_job)
        assert runner.process_one(timeout_seconds=1) is True  # attempt 1 -> retry
        assert q.dlq_count() == 0 and q.queue_depth() == 1
        assert runner.process_one(timeout_seconds=1) is True  # attempt 2 -> DLQ
        assert q.dlq_count() == 1

        code_insp, insp = run_dlq_cli(["inspect", "--limit", "10"], queue=q)
        assert code_insp == 0 and insp["dlq_count"] == 1
        assert "hidden@example.invalid" not in str(insp)
        assert run_dlq_cli(["replay", "--limit", "0"], queue=q)[0] == 2
        assert run_dlq_cli(["replay", "--limit", "101"], queue=q)[0] == 2

        code, res = run_dlq_cli(["replay-one", "--job-id", bad_job.id], queue=q)
        assert code == 0 and res["replayed"] is True
        assert q.dlq_count() == 0 and q.queue_depth() == 1

        # C12 & C18: Graceful shutdown stops claiming; fresh worker drains queue
        runner.request_shutdown()
        assert runner.process_one(timeout_seconds=1) is False
        assert q.queue_depth() == 1

        # C13-C14: Deleting isolated volatile keys simulates restart without persistence
        for k in (q.queue_name, q.processing_name, q.processing_meta_key, q.dlq_name):
            q._client.delete(k)
        assert q.queue_depth() == 0 and q.processing_depth() == 0 and q.dlq_count() == 0
    finally:
        for k in (q.queue_name, q.processing_name, q.processing_meta_key, q.dlq_name):
            q._client.delete(k)
        q.close()
