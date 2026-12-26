"""Phase 25H observability cardinality, secret-safety, and synthetic E2E-25 integration tests."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pyotp
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import MetricsRegistry
from app.db.models import CropImage
from app.db.models.operations import DurableJob
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.job_reconciliation import (
    create_durable_job,
    dispatch_durable_job,
    reconcile_durable_jobs,
)
from app.worker import TaskRegistry, WorkerRunner
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(34, 139, 34)).save(buf, format="PNG")
    return buf.getvalue()


def test_phase25h_observability_metrics_low_cardinality_and_secret_safety() -> None:
    metrics = MetricsRegistry()
    metrics.record_storage_request("get_bytes", "ok")
    metrics.record_storage_request("get_bytes", "integrity_rejected")
    metrics.record_storage_request("evil_unbounded_op", "CANARY_SECRET_USER_ID")
    metrics.record_upload_admission("admitted")
    metrics.record_upload_admission("rejected_capacity")
    metrics.record_upload_admission("CANARY_ORG_UUID")
    metrics.record_durable_job("privacy.export", "QUEUED")
    metrics.record_durable_job("privacy.export", "SUCCEEDED")
    metrics.record_durable_job("privacy.export", "CANARY_RAW_ERROR")
    metrics.set_durable_reconciliation_backlog(3)

    text = metrics.render_prometheus_text()
    assert 'geobal_storage_requests_total{operation="get_bytes",outcome="ok"} 1' in text
    assert (
        'geobal_storage_requests_total{operation="get_bytes",outcome="integrity_rejected"} 1'
        in text
    )
    assert 'geobal_storage_requests_total{operation="other",outcome="other"} 1' in text
    assert 'geobal_upload_admission_total{outcome="admitted"} 1' in text
    assert 'geobal_upload_admission_total{outcome="rejected_capacity"} 1' in text
    assert 'geobal_upload_admission_total{outcome="other"} 1' in text
    assert 'geobal_durable_jobs_total{task_name="privacy.export",status="QUEUED"} 1' in text
    assert 'geobal_durable_jobs_total{task_name="privacy.export",status="SUCCEEDED"} 1' in text
    assert 'geobal_durable_jobs_total{task_name="privacy.export",status="other"} 1' in text
    assert "geobal_durable_job_reconciliation_backlog 3" in text
    for canary in ("CANARY_SECRET_USER_ID", "CANARY_ORG_UUID", "CANARY_RAW_ERROR"):
        assert canary not in text


def test_e2e25_synthetic_upload_integrity_durable_job_and_metrics_flow(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """Synthetic E2E-25: config -> upload -> integrity read -> durable job -> metrics scrape."""
    seed_reference_data(db_session)
    png_bytes = _make_png()

    storage = LocalFilesystemStorageAdapter(
        tmp_path / "media", healthy=True, max_object_bytes=1024 * 1024
    )
    queue = InMemoryTaskQueue()
    metrics = MetricsRegistry()
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://e2e25",
        upload_max_in_flight=2,
    )
    assert "e2e25" not in repr(settings) and "redis_url='***'" in repr(settings)

    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=queue,
    )
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "e2e25@example.com", "password": "SafePass1234", "full_name": "E2E"},
        )
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "e2e25@example.com", "password": "SafePass1234"},
        ).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        sec = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
        tok = client.post(
            "/api/v1/auth/mfa/verify", headers=h, json={"totp_code": pyotp.TOTP(sec).now()}
        ).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}
        org_id = client.post(
            "/api/v1/organizations/",
            headers=h,
            json={"name": "E2E25 Org", "slug": "e2e25-org", "country_code": "NG"},
        ).json()["id"]
        farm_id = client.post(
            "/api/v1/farms/",
            headers=h,
            json={
                "organization_id": org_id,
                "name": "E2E25 Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_id = client.post(
            "/api/v1/fields/", headers=h, json={"farm_id": farm_id, "name": "Plot A"}
        ).json()["id"]
        obs_id = client.post(
            "/api/v1/crop-health/observations", headers=h, json={"field_id": field_id}
        ).json()["id"]

        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=h,
            files={"file": ("leaf.png", png_bytes, "image/png")},
        )
        assert up.status_code == 201
        img_meta = up.json()
        assert len(img_meta["sha256_hash"]) == 64
        with Session(migrated_engine) as s:
            img_row = s.execute(
                select(CropImage).where(CropImage.id == img_meta["id"])
            ).scalar_one()
            stored_key = img_row.object_key
            stored_hash = img_row.sha256_hash
        assert stored_hash == img_meta["sha256_hash"]
        # Verify integrity-checked bounded read matches exact stored digest
        fetched = storage.get_bytes(stored_key, expected_sha256=stored_hash)
        assert hashlib.sha256(fetched).hexdigest() == stored_hash

        # Create, dispatch, reconcile, and process a durable job through WorkerRunner
        with Session(migrated_engine) as s:
            job, created = create_durable_job(
                s,
                task_name="system.ping",
                payload={"canary": "DO_NOT_LEAK_PAYLOAD"},
                idempotency_key="e2e25-ping-1",
            )
            assert created is True
            s.commit()
            job_id = job.id

        with Session(migrated_engine) as s:
            assert dispatch_durable_job(s, queue, job_id, metrics=metrics) is True

        with Session(migrated_engine) as s:
            reconcile_durable_jobs(s, queue, metrics=metrics, requeue_queued=False)
        reg = TaskRegistry()
        reg.register("system.ping", lambda _p: {"pong": True})
        runner = WorkerRunner(queue, reg, metrics=metrics, db_engine=migrated_engine)
        assert runner.process_one() is True

        with Session(migrated_engine) as s:
            done_job = s.execute(select(DurableJob).where(DurableJob.id == job_id)).scalar_one()
            assert done_job.status == "SUCCEEDED"

        metrics_txt = client.get("/metrics").text
        assert 'geobal_upload_admission_total{outcome="admitted"} 1' in metrics_txt
        assert "DO_NOT_LEAK_PAYLOAD" not in metrics_txt
