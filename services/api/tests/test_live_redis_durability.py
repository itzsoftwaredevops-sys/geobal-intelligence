"""Live Redis 7 durable job reconciliation suite (Phase 25D, JOB-18/JOB-20/JOB-22)."""

from __future__ import annotations

import os
import uuid

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from app.adapters.queue import RedisTaskQueue
from app.db.session import create_db_engine
from app.services.job_reconciliation import (
    create_durable_job,
    dispatch_durable_job,
    reconcile_durable_jobs,
)
from app.worker import TaskRegistry, WorkerRunner
from sqlalchemy.orm import sessionmaker

_REQUIRED = os.getenv("GEOBAL_REQUIRE_LIVE_REDIS") == "1"
_LIVE_URL = os.getenv("GEOBAL_LIVE_REDIS_URL", "").strip()


def test_live_redis_durable_job_loss_and_reconciliation(tmp_path: object) -> None:
    if not _LIVE_URL:
        if _REQUIRED:
            pytest.fail("GEOBAL_REQUIRE_LIVE_REDIS=1 but GEOBAL_LIVE_REDIS_URL is missing.")
        pytest.skip("GEOBAL_LIVE_REDIS_URL not set; runs against live redis:7-alpine in CI")

    from pathlib import Path

    db_path = Path(str(tmp_path)) / "durable_live.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    engine = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=engine, future=True)
    ns = uuid.uuid4().hex[:8]
    q = RedisTaskQueue(
        _LIVE_URL,
        queue_name=f"geobal:p25:{ns}:jobs",
        processing_name=f"geobal:p25:{ns}:proc",
        processing_meta_key=f"geobal:p25:{ns}:meta",
        dlq_name=f"geobal:p25:{ns}:dlq",
    )
    try:
        with SessionLocal() as db:
            job, created = create_durable_job(
                db,
                task_name="system.ping",
                idempotency_key=f"live-{ns}",
                payload={"ns": ns},
                commit=True,
            )
            assert created is True
            job_id = job.id
            assert dispatch_durable_job(db, q, job_id) is True
            assert q.queue_depth() == 1

            # Simulate volatile Redis queue loss (isolated namespace keys only — NO FLUSHALL)
            q._client.delete(q.queue_name, q.processing_name, q.processing_meta_key, q.dlq_name)
            assert q.queue_depth() == 0

            # Reconcile reconstructs lost queued job from durable DB record
            rec = reconcile_durable_jobs(db, q, requeue_queued=True)
            assert rec.requeued_missing == 1
            assert q.queue_depth() == 1

        seen: list[str] = []
        reg = TaskRegistry()
        reg.register("system.ping", lambda p: (seen.append(str(p.get("ns"))), {"ok": True})[1])
        runner = WorkerRunner(q, reg, db_engine=engine, worker_id=f"live-w-{ns}")
        assert runner.process_one(timeout_seconds=1) is True
        assert seen == [ns]

        with SessionLocal() as db:
            from app.db.models import DurableJob

            status_val = db.scalar(sa.select(DurableJob.status).where(DurableJob.id == job_id))
            assert status_val == "SUCCEEDED"
        print("LIVE_REDIS_DURABLE_RECONCILIATION_VERIFIED=true")
    finally:
        q._client.delete(q.queue_name, q.processing_name, q.processing_meta_key, q.dlq_name)
        q.close()
        engine.dispose()
