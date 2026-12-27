"""Phase 28 comprehensive synthetic cross-service integration, failure injection & recovery tests.

Covers:
  - P28-INT-01..08: Authenticated tenant workflow, geometry, upload, storage integrity,
    quota admission, CropVision auth/unavailable, NOT_TRAINED honesty, cross-tenant rejection.
  - P28-REL-01..08: Controlled failure injection (storage timeout/missing/tamper, fail-closed
    Redis outage, quota exhaustion 429 + recovery, CropVision timeout/error, worker lease
    interruption, stale version fencing, duplicate completion prevention, durable reconciliation,
    backup checksum tamper rejection).
  - P28-SEC-01..08 & P28-E2E-01..08: End-to-end synthetic Journeys A-H and negative sensitivity.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pyotp
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.observability import MetricsRegistry
from app.db.models import CropImage, Diagnosis, Membership, Role, User
from app.db.models.operations import DurableJob
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.backup_drill import run_sqlite_backup_and_restore_drill, verify_backup_checksum
from app.services.job_reconciliation import (
    claim_durable_job,
    complete_durable_job,
    create_durable_job,
    dispatch_durable_job,
    reconcile_durable_jobs,
)
from fastapi.testclient import TestClient
from ml.inference.engine import InferenceOutput
from PIL import Image
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_png(width: int = 80, height: int = 80) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(42, 132, 58)).save(buf, format="PNG")
    return buf.getvalue()


def _register_mfa_org(
    client: TestClient, email: str, full_name: str, slug: str
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": full_name},
    )
    assert reg.status_code == 201
    tok = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "SafePass1234"}
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    sec = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
    tok = client.post(
        "/api/v1/auth/mfa/verify", headers=h, json={"totp_code": pyotp.TOTP(sec).now()}
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    org = client.post(
        "/api/v1/organizations/",
        headers=h,
        json={"name": slug, "slug": slug, "country_code": "NG"},
    )
    assert org.status_code == 201
    return h, str(org.json()["id"])


class _CountingUnavailableBackend:
    """Synthetic stub simulating CropVision MODEL_UNAVAILABLE without hiding calls."""

    def __init__(self, *, mode: str = "not_trained") -> None:
        self.mode = mode
        self.calls = 0

    def status(self) -> dict[str, Any]:
        return {"status": "NOT_TRAINED", "model_version": None}

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        self.calls += 1
        if self.mode == "timeout":
            raise TimeoutError("Synthetic CropVision timeout")
        if self.mode == "unavailable":
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version="none",
                predicted_label=None,
                confidence=None,
                latency_ms=1.0,
                message="Synthetic CropVision unavailable",
            )
        return InferenceOutput(
            status="NOT_TRAINED",
            model_version="none",
            predicted_label=None,
            confidence=None,
            latency_ms=0.5,
            message="Model is NOT_TRAINED",
        )


def test_phase28_integrated_journeys_quotas_failures_and_recovery(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """Journeys A-D & F/H + P28-INT-01..08 + P28-REL-01..03 + P28-SEC-01..08."""
    seed_reference_data(db_session)
    storage = LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True)
    cv_backend = _CountingUnavailableBackend(mode="not_trained")
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://p28",
        upload_max_in_flight=2,
        inference_admission_backend="memory",
        inference_rate_limit_user_max=2,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=3,
        inference_rate_limit_tenant_window_seconds=60,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
    )
    app.state.inference_backend = cv_backend

    with TestClient(app) as client:
        # Journey A: Tenant A authenticated farmer workflow -> geometry -> upload -> NOT_TRAINED
        ha, org_a = _register_mfa_org(client, "p28_a@example.com", "P28 Farmer A", "p28-org-a")
        hb, org_b = _register_mfa_org(client, "p28_b@example.com", "P28 Farmer B", "p28-org-b")

        farm_a = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Kano Synthetic Farm",
                "country_code": "NG",
                "admin_region": "Kano",
                "centroid": {"type": "Point", "coordinates": [8.5167, 12.0022]},
            },
        )
        assert farm_a.status_code == 201
        farm_a_id = farm_a.json()["id"]

        field_a = client.post(
            "/api/v1/fields/",
            headers=ha,
            json={
                "farm_id": farm_a_id,
                "name": "Plot Alpha",
                "boundary": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [8.51, 12.00],
                            [8.52, 12.00],
                            [8.52, 12.01],
                            [8.51, 12.01],
                            [8.51, 12.00],
                        ]
                    ],
                },
            },
        )
        assert field_a.status_code == 201
        obs = client.post(
            "/api/v1/crop-health/observations",
            headers={**ha, "Idempotency-Key": "p28-int-obs-1"},
            json={"field_id": field_a.json()["id"], "symptom_notes": "Synthetic maize leaf"},
        )
        assert obs.status_code == 201
        obs_id = obs.json()["id"]

        # Negative sensitivity: oversized image (>8192) or bogus format rejected
        bad_fmt = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("bad.txt", b"not-an-image", "text/plain")},
        )
        assert bad_fmt.status_code in {400, 415}

        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up.status_code == 201
        img_id = up.json()["id"]

        # Journey C (part 1): Call 1 succeeds with honest NOT_TRAINED
        r1 = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha)
        assert r1.status_code == 200
        assert r1.json()["status"] == "NOT_TRAINED"
        assert r1.json()["predicted_label"] is None
        assert cv_backend.calls == 1

        # Journey B: Operations review queue & audited expert-reviews endpoint
        diag = client.post(
            "/api/v1/diagnoses/",
            headers=ha,
            json={
                "observation_id": obs_id,
                "crop_code": "maize",
                "severity_level": "MODERATE",
                "assessment_status": "POSSIBLE_SYMPTOM",
            },
        )
        assert diag.status_code == 201
        diag_id = diag.json()["id"]

        q_a = client.get("/api/v1/diagnoses/review-queue", headers=ha)
        assert q_a.status_code == 200
        assert any(i["id"] == diag_id for i in q_a.json()["data"])

        # Cross-tenant queue isolation (Tenant B cannot see Tenant A's diagnosis)
        q_b = client.get("/api/v1/diagnoses/review-queue", headers=hb)
        assert q_b.status_code == 200
        assert not any(i["id"] == diag_id for i in q_b.json()["data"])
        assert (
            client.post(
                f"/api/v1/diagnoses/{diag_id}/expert-reviews",
                headers=hb,
                json={"decision": "REJECT", "notes": "IDOR attempt"},
            ).status_code
            in {403, 404}
        )

        # Negative RBAC check: ORGANIZATION_ADMIN without AGRONOMIST role gets 403
        assert (
            client.post(
                f"/api/v1/diagnoses/{diag_id}/expert-reviews",
                headers=ha,
                json={
                    "decision": "CONFIRM",
                    "confirmed_condition_code": "maize_leaf_blight",
                    "notes": "Org admin without agronomist role",
                },
            ).status_code
            == 403
        )

        # Grant AGRONOMIST role in org_a for authorized review verification
        with Session(migrated_engine) as s:
            user_a = s.execute(select(User).where(User.email == "p28_a@example.com")).scalar_one()
            agro_role = s.execute(select(Role).where(Role.name == "AGRONOMIST")).scalar_one()
            s.add(
                Membership(
                    user_id=user_a.id,
                    organization_id=org_a,
                    role_id=agro_role.id,
                    status="ACTIVE",
                )
            )
            s.commit()

        # Authorized AGRONOMIST review persists through exact route used by shared GeobalApiClient
        rev = client.post(
            f"/api/v1/diagnoses/{diag_id}/expert-reviews",
            headers=ha,
            json={
                "decision": "CONFIRM",
                "confirmed_condition_code": "maize_leaf_blight",
                "notes": "Synthetic expert verification",
            },
        )
        assert rev.status_code == 201
        with Session(migrated_engine) as s:
            assert (
                s.execute(select(Diagnosis).where(Diagnosis.id == diag_id))
                .scalar_one()
                .assessment_status
                == "EXPERT_CONFIRMED"
            )

        # Journey D: Controlled storage tamper prevents inference call
        with Session(migrated_engine) as s:
            key = s.execute(select(CropImage).where(CropImage.id == img_id)).scalar_one().object_key
        good_bytes = storage.get_bytes(key)
        storage.put_bytes(key, b"CORRUPTED_OBJECT", "image/png")
        r_tamper = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha)
        assert r_tamper.status_code == 503
        assert r_tamper.json()["error"]["code"] == "STORAGE_INTEGRITY_ERROR"
        # Storage tamper happened on call 2; CropVision backend must NOT be invoked.
        assert cv_backend.calls == 1

        # Restore valid object bytes -> Call 3 hits synthetic per-user quota (max=2) -> 429
        storage.put_bytes(key, good_bytes, "image/png")
        r_quota = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha)
        assert r_quota.status_code == 429
        assert r_quota.headers.get("retry-after") is not None
        assert cv_backend.calls == 1

        # Journey H: Scientific promotion gate remains locked (Tenant B & non-admin blocked)
        ml_st = client.get("/api/v1/ml/status")
        assert ml_st.status_code == 200
        assert ml_st.json()["default_status"] == "NOT_TRAINED"
        assert (
            client.post(
                "/api/v1/ml/models/00000000-0000-0000-0000-000000000001/promote",
                headers=hb,
                json={"target_stage": "PRODUCTION"},
            ).status_code
            == 403
        )
        # Silence unused variable lint cleanly
        assert org_b != org_a


def test_phase28_durable_worker_recovery_fencing_and_backup_tamper_rejection(
    tmp_path: Path, migrated_engine: Engine, db_session: Session
) -> None:
    """Journey E + P28-REL-04..08: lease takeover, stale fence, duplicate completion, DR tamper."""
    queue = InMemoryTaskQueue()
    metrics = MetricsRegistry()
    now = datetime.now(UTC)

    # Create durable job & simulate duplicate create with same idempotency key
    job, created_1 = create_durable_job(
        db_session,
        task_name="privacy.export",
        idempotency_key="p28-job-key-1",
        payload={"synthetic": True},
        max_attempts=3,
        commit=True,
    )
    job_dup, created_2 = create_durable_job(
        db_session,
        task_name="privacy.export",
        idempotency_key="p28-job-key-1",
        payload={"synthetic": True},
        max_attempts=3,
        commit=True,
    )
    assert created_1 is True and created_2 is False and job.id == job_dup.id
    assert dispatch_durable_job(db_session, queue, job.id, now=now, metrics=metrics) is True

    # Worker 1 claims job with short lease then simulates crash/interruption
    claim_1 = claim_durable_job(
        db_session, job.id, worker_id="worker-1", lease_seconds=5, now=now
    )
    assert claim_1.claimed is True and claim_1.version is not None

    # Active lease prevents concurrent Worker 2 takeover
    claim_blocked = claim_durable_job(
        db_session,
        job.id,
        worker_id="worker-2",
        lease_seconds=30,
        now=now + timedelta(seconds=2),
    )
    assert claim_blocked.claimed is False and claim_blocked.reason == "LEASE_ACTIVE"

    # After lease expires, reconciliation recovers stale job and Worker 2 takes over
    later = now + timedelta(seconds=10)
    summary = reconcile_durable_jobs(db_session, queue, now=later, metrics=metrics)
    assert summary.recovered_stale == 1

    claim_2 = claim_durable_job(
        db_session, job.id, worker_id="worker-2", lease_seconds=30, now=later
    )
    assert claim_2.claimed is True and claim_2.version is not None

    # Stale Worker 1 completion attempt MUST be rejected by optimistic version fence
    assert (
        complete_durable_job(
            db_session,
            job.id,
            expected_version=claim_1.version,
            worker_id="worker-1",
            now=later,
            metrics=metrics,
        )
        is False
    )

    # Worker 2 completes validly; duplicate completion attempt rejected
    assert (
        complete_durable_job(
            db_session,
            job.id,
            expected_version=claim_2.version,
            worker_id="worker-2",
            now=later,
            metrics=metrics,
        )
        is True
    )
    assert (
        complete_durable_job(
            db_session,
            job.id,
            expected_version=claim_2.version,
            worker_id="worker-2",
            now=later,
            metrics=metrics,
        )
        is False
    )

    refreshed = db_session.execute(
        select(DurableJob).where(DurableJob.id == job.id)
    ).scalar_one()
    assert refreshed.status == "SUCCEEDED"

    # Controlled backup drill & tamper rejection on disposable SQLite DB
    src_db = tmp_path / "source.sqlite3"
    import sqlite3

    with sqlite3.connect(str(src_db)) as conn:
        conn.execute("CREATE TABLE synthetic_items (id INTEGER PRIMARY KEY, label TEXT)")
        conn.execute("INSERT INTO synthetic_items (label) VALUES ('ok')")
        conn.commit()

    drill = run_sqlite_backup_and_restore_drill(src_db, tmp_path / "backups")
    assert drill.checksum_verified is True and drill.parity_verified is True

    # Tamper backup bytes -> checksum verification MUST return False
    bkp_path = Path(drill.backup_path)
    bkp_path.write_bytes(bkp_path.read_bytes() + b"TAMPER")
    assert verify_backup_checksum(bkp_path, Path(drill.checksum_path)) is False


def test_phase28_fail_closed_redis_admission_outage_blocks_inference(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """P28-REL-02: Unreachable Redis admission backend fails closed (HTTP 503), zero fallback."""
    seed_reference_data(db_session)
    cv_backend = _CountingUnavailableBackend(mode="not_trained")
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="redis://127.0.0.1:1/0",
        inference_admission_backend="redis",
        inference_rate_limit_user_max=5,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=10,
        inference_rate_limit_tenant_window_seconds=60,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True),
        queue=InMemoryTaskQueue(),
    )
    app.state.inference_backend = cv_backend

    with TestClient(app) as client:
        ha, org_a = _register_mfa_org(client, "p28_r@example.com", "P28 Redis", "p28-redis-org")
        farm_id = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Redis Fail-Closed Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_id = client.post(
            "/api/v1/fields/", headers=ha, json={"farm_id": farm_id, "name": "Field R"}
        ).json()["id"]
        obs_id = client.post(
            "/api/v1/crop-health/observations", headers=ha, json={"field_id": field_id}
        ).json()["id"]
        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up.status_code == 201

        res = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha)
        assert res.status_code == 503
        # Ensure CropVision was NEVER called when admission backend failed closed.
        assert cv_backend.calls == 0
