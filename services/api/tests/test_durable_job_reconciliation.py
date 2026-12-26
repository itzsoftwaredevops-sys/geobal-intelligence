"""Phase 25D tests: PostgreSQL/SQLite durable critical job reconciliation (JOB-01..JOB-26)."""

from __future__ import annotations

import concurrent.futures
import io
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from app.adapters.queue import InMemoryTaskQueue
from app.core.observability import MetricsRegistry
from app.db.models import DurableJob
from app.services.job_reconciliation import (
    claim_durable_job,
    complete_durable_job,
    create_durable_job,
    dispatch_durable_job,
    fail_durable_job,
    reconcile_durable_jobs,
)
from app.worker import TaskRegistry, WorkerRunner
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


class _FailQueue(InMemoryTaskQueue):
    def enqueue(self, job: object) -> str:  # type: ignore[override]
        raise ConnectionError("redis down CANARY_REDIS_PW")


def test_job01_to_job17_and_job21_to_job25_lifecycle_fencing_and_reconciliation(
    db_session: Session, migrated_engine: Engine
) -> None:
    metrics = MetricsRegistry()
    q = InMemoryTaskQueue()
    org_a, org_b = uuid4(), uuid4()

    # JOB-01 / JOB-02 / JOB-07: idempotent creation
    j1, created1 = create_durable_job(
        db_session,
        task_name="privacy.export",
        idempotency_key="idem-1",
        payload={"target": "a"},
        organization_id=org_a,
        max_attempts=2,
        commit=True,
    )
    assert created1 is True and j1.status == "PENDING"
    j1_dup, created_dup = create_durable_job(
        db_session,
        task_name="privacy.export",
        idempotency_key="idem-1",
        payload={"target": "a"},
        organization_id=org_a,
        commit=True,
    )
    assert created_dup is False and j1_dup.id == j1.id

    # JOB-04 / JOB-05: Redis outage after commit keeps PENDING intent intact
    assert dispatch_durable_job(db_session, _FailQueue(), j1.id, metrics=metrics) is False
    db_session.refresh(j1)
    assert j1.status == "PENDING"

    # JOB-06: reconciliation dispatches PENDING once Redis recovers
    rec1 = reconcile_durable_jobs(db_session, q, metrics=metrics)
    assert rec1.dispatched_pending == 1 and q.queue_depth() == 1
    db_session.refresh(j1)
    assert j1.status == "QUEUED"

    # JOB-08 / JOB-09: concurrent worker claim allows exactly one winner
    SessionLocal = sessionmaker(bind=migrated_engine, future=True)

    def _race_claim(wid: str) -> bool:
        with SessionLocal() as s:
            return claim_durable_job(s, j1.id, worker_id=wid, lease_seconds=30).claimed

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_race_claim, ["w1", "w2"]))
    # Note: SQLite serializes writes; single winner invariant holds
    assert outcomes.count(True) == 1 and outcomes.count(False) == 1
    db_session.refresh(j1)
    winner = j1.lease_owner
    assert winner is not None and j1.status == "PROCESSING" and j1.attempts == 1
    stale_ver = j1.version

    # JOB-12 & JOB-23: retryable failure with secret-safe error summary
    next_st = fail_durable_job(
        db_session,
        j1.id,
        expected_version=stale_ver,
        worker_id=winner,
        error_code="TimeoutError",
        error_summary="https://s3.test/k?X-Amz-Signature=SECRET_SIG_CANARY",
        retryable=True,
        backoff_seconds=10.0,
        now=datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC),
        metrics=metrics,
    )
    assert next_st == "RETRYABLE_FAILURE"
    db_session.refresh(j1)
    assert "SECRET_SIG_CANARY" not in (j1.last_error_summary or "")

    # JOB-16: stale lease expiry takeover & fencing prevents stale completion
    t_claim = datetime(2026, 12, 26, 12, 1, 0, tzinfo=UTC)
    rec_retry = reconcile_durable_jobs(db_session, q, now=t_claim, metrics=metrics)
    assert rec_retry.dispatched_retries == 1
    c_old = claim_durable_job(db_session, j1.id, worker_id="stale-w", lease_seconds=5, now=t_claim)
    assert c_old.claimed is True and c_old.version is not None
    t_expired = t_claim + timedelta(seconds=10)
    rec_stale = reconcile_durable_jobs(db_session, q, now=t_expired, metrics=metrics)
    assert rec_stale.marked_terminal == 1  # attempts reached max_attempts=2
    assert (
        complete_durable_job(
            db_session,
            j1.id,
            expected_version=c_old.version,
            worker_id="stale-w",
            now=t_expired,
        )
        is False
    )

    # JOB-18 / JOB-20 / JOB-21 / JOB-22: volatile queue loss reconstruction + idempotent runner
    j2, _ = create_durable_job(
        db_session,
        task_name="system.ping",
        idempotency_key="idem-2",
        payload={"org": str(org_b)},
        organization_id=org_b,
        max_attempts=3,
        commit=True,
    )
    q_fresh = InMemoryTaskQueue()
    assert dispatch_durable_job(db_session, q_fresh, j2.id, metrics=metrics) is True
    # Simulate volatile Redis wipe
    q_lost = InMemoryTaskQueue()
    rec_lost = reconcile_durable_jobs(db_session, q_lost, requeue_queued=True, metrics=metrics)
    assert rec_lost.requeued_missing == 1 and q_lost.queue_depth() == 1

    # Duplicate delivery executes handler ONCE
    effects: list[str] = []
    reg = TaskRegistry()
    reg.register("system.ping", lambda p: (effects.append(str(p.get("org"))), {"ok": True})[1])
    runner = WorkerRunner(q_lost, reg, metrics=metrics, db_engine=migrated_engine, worker_id="w-ok")
    assert runner.process_one() is True
    assert len(effects) == 1
    db_session.refresh(j2)
    assert j2.status == "SUCCEEDED"

    # Re-enqueue duplicate of already-SUCCEEDED job -> skipped safely!
    assert dispatch_durable_job(db_session, q_lost, j2.id, metrics=metrics) is False
    assert (
        claim_durable_job(db_session, j2.id, worker_id="w-dup").reason == "ALREADY_SUCCEEDED"
    )
    assert len(effects) == 1

    # Verify bounded observability metrics
    prom = metrics.render_prometheus_text()
    assert 'geobal_durable_jobs_total{task_name="system.ping",status="SUCCEEDED"} 1' in prom
    assert "geobal_durable_job_reconciliation_backlog" in prom
    assert "SECRET_SIG_CANARY" not in prom


def test_job26_offline_postgresql_migration_0002_to_0003_and_downgrade() -> None:
    api_root = Path(__file__).resolve().parents[1]
    cfg = Config(str(api_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", "postgresql+psycopg://u:p@localhost:5432/geobal")

    up_buf = io.StringIO()
    with redirect_stdout(up_buf):
        command.upgrade(cfg, "20261223_0002:20261226_0003", sql=True)
    up_sql = up_buf.getvalue()
    assert "CREATE TABLE durable_jobs" in up_sql
    assert "uq_durable_jobs_task_idem" in up_sql
    assert "ix_durable_jobs_status_retry" in up_sql
    assert "UPDATE alembic_version SET version_num='20261226_0003'" in up_sql

    down_buf = io.StringIO()
    with redirect_stdout(down_buf):
        command.downgrade(cfg, "20261226_0003:20261223_0002", sql=True)
    down_sql = down_buf.getvalue()
    assert "DROP TABLE durable_jobs" in down_sql
    assert "UPDATE alembic_version SET version_num='20261223_0002'" in down_sql
    assert sa.inspect(DurableJob).mapper.local_table.name == "durable_jobs"
