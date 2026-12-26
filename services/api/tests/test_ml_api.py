"""API tests for /api/v1/ml governance, promotion gates, RBAC, IDOR, and quality integration."""

from __future__ import annotations

import io
from pathlib import Path

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.schemas import UserRole
from app.db.models import AuditLog, CropImage, Membership, Prediction, Role, User
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_textured_jpeg() -> bytes:
    img = Image.new("RGB", (220, 220), color=(50, 110, 50))
    draw = ImageDraw.Draw(img)
    for x in range(0, 220, 10):
        draw.line([(x, 0), (x, 220)], fill=(205, 230, 185), width=2)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _register_login_mfa(
    client: TestClient, email: str, *, with_mfa: bool = False
) -> tuple[str, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "ML Actor"},
    )
    assert reg.status_code == 201
    uid = str(reg.json()["id"])
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    return uid, headers


def _grant_role(db: Session, user_id: str, org_id: str, role_enum: UserRole) -> None:
    role_row = db.scalar(sa.select(Role).where(Role.name == role_enum.value))
    user_row = db.scalar(sa.select(User).where(User.email.is_not(None), User.id == user_id))
    assert role_row is not None and user_row is not None
    db.add(Membership(user_id=user_row.id, organization_id=org_id, role_id=role_row.id))
    db.commit()


def test_ml_governance_rbac_promotion_and_inference_idor(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
        inference_admission_backend="memory",
        inference_rate_limit_user_max=10,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=20,
        inference_rate_limit_tenant_window_seconds=60,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media"),
        queue=InMemoryTaskQueue(),
    )

    with TestClient(app) as client:
        # Honest baseline status
        st = client.get("/api/v1/ml/status")
        assert st.status_code == 200
        assert st.json()["default_status"] == "NOT_TRAINED"

        admin_id, h_admin_no_mfa = _register_login_mfa(client, "ml-global@example.com")
        res_id, h_researcher = _register_login_mfa(client, "ml-research@example.com")
        _farm_b_id, h_org_b = _register_login_mfa(client, "ml-orgb@example.com", with_mfa=True)

        org_a_id = client.post(
            "/api/v1/organizations/",
            headers=h_admin_no_mfa,
            json={"name": "Research Org", "slug": "ml-research-org", "country_code": "NG"},
        ).json()["id"]
        _org_b_id = client.post(
            "/api/v1/organizations/",
            headers=h_org_b,
            json={"name": "Other Org", "slug": "ml-other-org", "country_code": "GH"},
        ).json()["id"]

        _grant_role(db_session, admin_id, org_a_id, UserRole.GLOBAL_ADMIN)
        _grant_role(db_session, res_id, org_a_id, UserRole.RESEARCHER)

        # Unprivileged Org B admin cannot access /ml/datasets (403)
        assert client.get("/api/v1/ml/datasets", headers=h_org_b).status_code == 403

        # Researcher creates dataset (license_verified=False by default)
        ds = client.post(
            "/api/v1/ml/datasets",
            headers=h_researcher,
            json={
                "name": "Pilot Maize Dataset",
                "source_origin": "GEOBAL Field Pilot",
                "license_name": "CC-BY-4.0 (pending review)",
            },
        )
        assert ds.status_code == 201
        ds_id = ds.json()["id"]
        assert ds.json()["license_verified"] is False

        # RANDOM split strictly rejected (400)
        bad_ver = client.post(
            f"/api/v1/ml/datasets/{ds_id}/versions",
            headers=h_researcher,
            json={
                "version_tag": "v1",
                "manifest_hash_sha256": "b" * 64,
                "split_strategy": "RANDOM",
                "record_count": 100,
            },
        )
        assert bad_ver.status_code == 400

        # Grouped split accepted
        dv = client.post(
            f"/api/v1/ml/datasets/{ds_id}/versions",
            headers=h_researcher,
            json={
                "version_tag": "v1",
                "manifest_hash_sha256": "b" * 64,
                "split_strategy": "FARM_GROUPED",
                "class_distribution": {"healthy": 50, "blight": 50},
                "record_count": 100,
            },
        )
        assert dv.status_code == 201
        dv_id = dv.json()["id"]

        # Experiment blocked before license verification (403)
        blocked_exp = client.post(
            "/api/v1/ml/experiments",
            headers=h_researcher,
            json={
                "dataset_version_id": dv_id,
                "architecture": "mobilenet_v3_small",
                "code_commit_sha": "ecf34bc",
            },
        )
        assert blocked_exp.status_code == 403

        # Researcher cannot verify license (403);
        # GLOBAL_ADMIN without MFA blocked (403 MFA_REQUIRED).
        assert (
            client.post(
                f"/api/v1/ml/datasets/{ds_id}/verify-license",
                headers=h_researcher,
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/ml/datasets/{ds_id}/verify-license", headers=h_admin_no_mfa
            ).status_code
            == 403
        )

        # Enable MFA on GLOBAL_ADMIN and verify license
        secret = client.post("/api/v1/auth/mfa/setup", headers=h_admin_no_mfa).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=h_admin_no_mfa,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        h_admin = {"Authorization": f"Bearer {ver.json()['access_token']}"}
        assert (
            client.post(f"/api/v1/ml/datasets/{ds_id}/verify-license", headers=h_admin).status_code
            == 200
        )

        # Now experiment succeeds
        exp = client.post(
            "/api/v1/ml/experiments",
            headers=h_researcher,
            json={
                "dataset_version_id": dv_id,
                "architecture": "mobilenet_v3_small",
                "code_commit_sha": "ecf34bc",
            },
        )
        assert exp.status_code == 201

        # Register model and walk promotion gates
        mv = client.post(
            "/api/v1/ml/models",
            headers=h_researcher,
            json={
                "engine": "CropVision",
                "version_tag": "cv-maize-test-1",
                "experiment_id": exp.json()["id"],
                "artifact_uri": "s3://geobal-models/cv-maize-test-1.onnx",
                "onnx_sha256": "c" * 64,
                "lifecycle_stage": "EXPERIMENT",
            },
        )
        assert mv.status_code == 201
        model_id = mv.json()["id"]

        # Researcher cannot promote
        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_researcher,
                json={"target_stage": "CANDIDATE"},
            ).status_code
            == 403
        )

        # EXPERIMENT -> CANDIDATE passes
        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_admin,
                json={"target_stage": "CANDIDATE"},
            ).status_code
            == 200
        )

        # CANDIDATE -> STAGING blocked without INDEPENDENT_TEST eval
        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_admin,
                json={"target_stage": "STAGING"},
            ).status_code
            == 400
        )

        # Record INDEPENDENT_TEST eval computed from predictions
        ev_ind = client.post(
            f"/api/v1/ml/models/{model_id}/evaluations",
            headers=h_researcher,
            json={
                "dataset_version_id": dv_id,
                "eval_type": "INDEPENDENT_TEST",
                "labels": ["healthy", "blight"],
                "y_true": ["healthy", "blight", "healthy", "blight"],
                "y_pred": ["healthy", "blight", "healthy", "blight"],
                "y_probs": [[0.9, 0.1], [0.1, 0.9], [0.85, 0.15], [0.12, 0.88]],
            },
        )
        assert ev_ind.status_code == 201
        assert ev_ind.json()["macro_f1"] == 1.0

        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_admin,
                json={"target_stage": "STAGING"},
            ).status_code
            == 200
        )

        # STAGING -> PRODUCTION blocked without EXTERNAL_OOD + agronomist sign-off
        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_admin,
                json={"target_stage": "PRODUCTION", "agronomist_signoff": True},
            ).status_code
            == 400
        )

        # Record EXTERNAL_OOD and promote
        client.post(
            f"/api/v1/ml/models/{model_id}/evaluations",
            headers=h_researcher,
            json={
                "dataset_version_id": dv_id,
                "eval_type": "EXTERNAL_OOD",
                "accuracy": 0.82,
                "macro_f1": 0.81,
            },
        )
        assert (
            client.post(
                f"/api/v1/ml/models/{model_id}/promote",
                headers=h_admin,
                json={"target_stage": "PRODUCTION", "agronomist_signoff": False},
            ).status_code
            == 400
        )
        prod = client.post(
            f"/api/v1/ml/models/{model_id}/promote",
            headers=h_admin,
            json={"target_stage": "PRODUCTION", "agronomist_signoff": True},
        )
        assert prod.status_code == 200
        assert prod.json()["lifecycle_stage"] == "PRODUCTION"

        # Verify audit log recorded promotion
        assert (
            db_session.scalar(sa.select(AuditLog).where(AuditLog.action == "ml.models.promote"))
            is not None
        )

        # Observation image quality score + analyze persists Prediction + IDOR 404
        farm_id = client.post(
            "/api/v1/farms/",
            headers=h_admin,
            json={
                "organization_id": org_a_id,
                "name": "Quality Test Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_id = client.post(
            "/api/v1/fields/",
            headers=h_admin,
            json={"farm_id": farm_id, "name": "Quality Field"},
        ).json()["id"]
        obs_id = client.post(
            "/api/v1/crop-health/observations",
            headers=h_admin,
            json={"field_id": field_id},
        ).json()["id"]
        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=h_admin,
            files={"file": ("sharp.jpg", _make_textured_jpeg(), "image/jpeg")},
        )
        assert up.status_code == 201
        assert up.json()["quality_status"] == "PASSED"
        assert up.json()["quality_score"] == 1.0

        img_row = db_session.scalar(sa.select(CropImage).where(CropImage.id == up.json()["id"]))
        assert img_row is not None and img_row.quality_status == "PASSED"

        an = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=h_admin)
        assert an.status_code == 200
        assert an.json()["status"] == "NOT_TRAINED"
        assert an.json()["prediction_id"] is not None
        pred_row = db_session.scalar(
            sa.select(Prediction).where(Prediction.id == an.json()["prediction_id"])
        )
        assert pred_row is not None and pred_row.status == "NOT_TRAINED"

        rec_id = an.json()["inference_record_id"]
        assert client.get(f"/api/v1/ml/inference/{rec_id}", headers=h_admin).status_code == 200
        assert client.get(f"/api/v1/ml/inference/{rec_id}", headers=h_org_b).status_code == 404
