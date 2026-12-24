"""Deterministic tests for Phase 22 Track A worker observability metrics & CI Node 24."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import BackgroundJob, InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import MetricsRegistry
from app.worker import TaskRegistry, WorkerRunner
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

REPO_ROOT = Path(__file__).resolve().parents[3]
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def test_worker_observability_metrics_lifecycle_and_low_cardinality() -> None:
    queue = InMemoryTaskQueue()
    metrics = MetricsRegistry()
    reg = TaskRegistry()
    reg.register("system.ping", lambda _p: {"pong": True})

    def _always_fail(_p: dict[str, object]) -> dict[str, object]:
        raise RuntimeError("transient_error")

    reg.register("job.fail_once", _always_fail)
    runner = WorkerRunner(queue, reg, metrics=metrics, visibility_timeout_seconds=1)

    # Idle worker still refreshes heartbeat and reports zero depths
    t_idle = time.time()
    runner.refresh_observability(now_ts=t_idle)
    idle_prom = metrics.render_prometheus_text()
    assert f"geobal_worker_heartbeat_timestamp_seconds {t_idle:.3f}" in idle_prom
    assert "geobal_worker_queue_depth 0" in idle_prom
    assert "geobal_worker_oldest_queued_job_age_seconds 0.000" in idle_prom
    assert "geobal_worker_active_processing 0" in idle_prom
    assert "geobal_worker_dlq_depth 0" in idle_prom

    # Oldest queued age reflects enqueued_at timestamp of head job
    old_job = BackgroundJob(
        task_name="system.ping",
        payload={"user_id": "pii-user-123", "email": "farmer@example.invalid"},
        enqueued_at=datetime.now(UTC) - timedelta(seconds=120),
    )
    queue.enqueue(old_job)
    age = queue.oldest_queued_age_seconds()
    assert 115.0 <= age <= 130.0
    assert runner.process_one() is True

    # Retry + DLQ failure accounting
    fail_job = BackgroundJob(task_name="job.fail_once", max_attempts=2)
    queue.enqueue(fail_job)
    assert runner.process_one() is True  # attempt 1 -> retry
    assert runner.process_one() is True  # attempt 2 -> DLQ

    # Unknown task -> DLQ with UNKNOWN_TASK reason
    queue.enqueue(BackgroundJob(task_name="unknown.task", max_attempts=1))
    assert runner.process_one() is True

    # Abandoned recovery counter
    metrics.record_worker_recovery(2)

    prom = metrics.render_prometheus_text()
    assert 'geobal_worker_jobs_total{task_name="system.ping",outcome="completed"} 1' in prom
    assert 'geobal_worker_job_failures_total{task_name="job.fail_once",reason="RETRY"} 1' in prom
    assert (
        'geobal_worker_job_failures_total{task_name="job.fail_once",'
        'reason="MAX_RETRIES_EXCEEDED"} 1' in prom
    )
    assert (
        'geobal_worker_job_failures_total{task_name="unknown.task",reason="UNKNOWN_TASK"} 1'
        in prom
    )
    assert "geobal_worker_dlq_depth 2" in prom
    assert "geobal_worker_recoveries_total 2" in prom
    assert 'geobal_worker_job_duration_seconds_count{task_name="system.ping"} 1' in prom

    # Zero PII, payloads, or high-cardinality IDs in rendered metrics
    for forbidden in ("pii-user-123", "farmer@example.invalid", old_job.id, fail_job.id):
        assert forbidden not in prom


def test_metrics_endpoint_refreshes_queue_gauges_and_idle_worker_keeps_api_ready(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str
) -> None:
    queue = InMemoryTaskQueue()
    queue.enqueue(
        BackgroundJob(
            task_name="system.ping",
            payload={"secret_token": "do-not-expose"},
            enqueued_at=datetime.now(UTC) - timedelta(seconds=45),
        )
    )
    queue.send_to_dlq(BackgroundJob(task_name="system.ping"), "err")

    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
    )
    from app.main import create_app

    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True),
        queue=queue,
    )
    with TestClient(app) as client:
        # API readiness stays 200 even though no worker is consuming the queue
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["status"] == "healthy"

        text = client.get("/metrics").text
        assert "geobal_worker_queue_depth 1" in text
        assert "geobal_worker_dlq_depth 1" in text
        assert "do-not-expose" not in text


def test_ci_workflow_node24_modernization_preserves_six_jobs_and_gates() -> None:
    ci_text = CI_YML.read_text(encoding="utf-8")

    # Deprecated Node 20 action pins removed
    for old_pin in (
        "actions/checkout@v4",
        "actions/setup-python@v5",
        "actions/setup-node@v4",
        "pnpm/action-setup@v4",
        "actions/upload-artifact@v4",
    ):
        assert old_pin not in ci_text

    # Verified Node 24 pins present
    for new_pin in (
        "actions/checkout@v7",
        "actions/setup-python@v7",
        "actions/setup-node@v7",
        "pnpm/action-setup@v6",
        "actions/upload-artifact@v7",
    ):
        assert new_pin in ci_text

    # All 6 independent required jobs preserved with zero continue-on-error masking on required jobs
    for job_key in (
        "  frontend:",
        "  backend-static-and-unit:",
        "  postgres-migrations:",
        "  backup-restore-drill:",
        "  redis-worker-reliability:",
        "  supply-chain-security:",
    ):
        assert job_key in ci_text
    assert "permissions:\n  contents: read" in ci_text
    assert "version: 12.30.1" in ci_text

    for job_name, next_name in (
        ("  frontend:", "  backend-static-and-unit:"),
        ("  backend-static-and-unit:", "  postgres-migrations:"),
        ("  postgres-migrations:", "  backup-restore-drill:"),
        ("  backup-restore-drill:", "  redis-worker-reliability:"),
        ("  redis-worker-reliability:", "  supply-chain-security:"),
    ):
        block = ci_text[ci_text.index(job_name) : ci_text.index(next_name)]
        assert "continue-on-error" not in block
