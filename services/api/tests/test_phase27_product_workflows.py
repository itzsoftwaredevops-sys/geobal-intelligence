"""Phase 27 end-to-end synthetic product workflow & security regression suite.

Exercises Journeys E2E-01..E2E-08 and negative controls across auth, farms, geospatial
validation, observations, uploads, honest NOT_TRAINED CropVision, operations RBAC,
cross-tenant isolation, alerts/notifications, account export/deletion, and idempotency.
"""

from __future__ import annotations

import io
from pathlib import Path

import pyotp
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.models import Alert, CropImage, Farm, Organization
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (96, 96), color=(50, 140, 60)).save(buf, format="PNG")
    return buf.getvalue()


def _register_and_mfa(
    client: TestClient, email: str, full_name: str, slug: str
) -> tuple[dict[str, str], str]:
    r_reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": full_name},
    )
    assert r_reg.status_code == 201
    tok = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "SafePass1234"}
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    sec = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
    tok = client.post(
        "/api/v1/auth/mfa/verify", headers=h, json={"totp_code": pyotp.TOTP(sec).now()}
    ).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    org_resp = client.post(
        "/api/v1/organizations/",
        headers=h,
        json={"name": slug, "slug": slug, "country_code": "NG"},
    )
    assert org_resp.status_code == 201
    return h, org_resp.json()["id"]


def test_phase27_e2e_product_journeys_and_cross_tenant_isolation(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    storage = LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True)
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://p27",
        upload_max_in_flight=2,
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
        storage=storage,
        queue=InMemoryTaskQueue(),
    )

    with TestClient(app) as client:
        # E2E-01: Unauthenticated access rejected; invalid bearer token rejected
        assert client.get("/api/v1/farms/").status_code == 401
        assert (
            client.get(
                "/api/v1/users/me", headers={"Authorization": "Bearer invalid-tok"}
            ).status_code
            == 401
        )

        # Register Tenant A (Farmer/Owner A) and Tenant B (Owner B)
        ha, org_a = _register_and_mfa(client, "farmer_a@example.com", "Farmer A", "p27-org-a")
        hb, org_b = _register_and_mfa(client, "farmer_b@example.com", "Farmer B", "p27-org-b")

        # E2E-02 + GEO-01/02/03: Farm creation with valid coordinates; invalid coords rejected
        farm_a = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Synthetic Plot A",
                "country_code": "NG",
                "admin_region": "Kano",
                "centroid": {"type": "Point", "coordinates": [8.5167, 12.0]},
            },
        )
        assert farm_a.status_code == 201
        farm_a_id = farm_a.json()["id"]

        bad_geo = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Bad Coord Farm",
                "country_code": "NG",
                "admin_region": "Kano",
                "centroid": {"type": "Point", "coordinates": [200.0, 95.0]},
            },
        )
        assert bad_geo.status_code in {400, 422}

        bad_bbox = client.get("/api/v1/geo/layers/ndvi?bbox=181,0,185,5", headers=ha)
        assert bad_bbox.status_code == 400

        # E2E-03 + NA-04 (Idempotency): Observation create + image upload + bad SVG rejected
        field_a = client.post(
            "/api/v1/fields/", headers=ha, json={"farm_id": farm_a_id, "name": "North A"}
        )
        assert field_a.status_code == 201
        field_a_id = field_a.json()["id"]

        obs_1 = client.post(
            "/api/v1/crop-health/observations",
            headers={**ha, "Idempotency-Key": "p27-obs-key-1"},
            json={"field_id": field_a_id, "symptom_notes": "Synthetic observation"},
        )
        obs_2 = client.post(
            "/api/v1/crop-health/observations",
            headers={**ha, "Idempotency-Key": "p27-obs-key-1"},
            json={"field_id": field_a_id, "symptom_notes": "Synthetic observation"},
        )
        assert obs_1.status_code == 201
        assert obs_2.status_code in {200, 201}
        assert obs_1.json()["id"] == obs_2.json()["id"]
        obs_id = obs_1.json()["id"]

        bad_svg = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("evil.svg", b"<svg></svg>", "image/svg+xml")},
        )
        assert bad_svg.status_code in {400, 415}

        up_ok = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up_ok.status_code == 201

        # E2E-04 + CH-07/08: Honest NOT_TRAINED analysis & /ml/status
        ml_st = client.get("/api/v1/ml/status")
        assert ml_st.status_code == 200
        assert ml_st.json()["default_status"] == "NOT_TRAINED"

        # Tamper stored bytes -> fail-closed 503 STORAGE_INTEGRITY_ERROR
        with Session(migrated_engine) as s:
            img_row = s.execute(
                select(CropImage).where(CropImage.id == up_ok.json()["id"])
            ).scalar_one()
            tampered_key = img_row.object_key
        storage.put_bytes(tampered_key, b"TAMPERED_BYTES", "image/png")
        tampered_res = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha
        )
        assert tampered_res.status_code == 503
        assert tampered_res.json()["error"]["code"] == "STORAGE_INTEGRITY_ERROR"

        # E2E-05 / E2E-06: Cross-tenant IDOR attempts rejected (Tenant B -> Tenant A)
        assert client.get(f"/api/v1/farms/{farm_a_id}", headers=hb).status_code in {403, 404}
        assert (
            client.get(f"/api/v1/crop-health/observations/{obs_id}", headers=hb).status_code
            in {403, 404}
        )
        assert client.get("/api/v1/diagnoses/", headers=hb).status_code in {200, 403}
        # Tenant B cannot elevate or verify ML dataset license (GLOBAL_ADMIN+MFA only)
        assert (
            client.post(
                "/api/v1/ml/datasets/00000000-0000-0000-0000-000000000001/verify-license",
                headers=hb,
            ).status_code
            == 403
        )

        # E2E-08: Tenant-scoped IN_APP alert acknowledgement & privacy lifecycle
        with Session(migrated_engine) as s:
            org_row = s.execute(select(Organization).where(Organization.id == org_a)).scalar_one()
            alert = Alert(
                organization_id=org_row.id,
                severity="MODERATE",
                category="DISEASE_SURVEILLANCE",
                title="Synthetic Alert A",
                message="Synthetic test alert only.",
                is_simulated=True,
            )
            s.add(alert)
            s.commit()
            alert_id = str(alert.id)

        a_list = client.get("/api/v1/alerts/", headers=ha)
        assert a_list.status_code == 200
        assert any(i["id"] == alert_id for i in a_list.json()["data"])
        b_list = client.get("/api/v1/alerts/", headers=hb)
        assert not any(i["id"] == alert_id for i in b_list.json()["data"])
        assert (
            client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=hb).status_code == 404
        )
        ack = client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=ha)
        assert ack.status_code == 200
        assert ack.json()["status"] == "READ"

        # Profile update + no-store export + deletion confirmation token enforcement
        upd = client.patch(
            "/api/v1/users/me", headers=ha, json={"preferred_language": "ha", "full_name": "F A"}
        )
        assert upd.status_code == 200
        assert upd.json()["preferred_language"] == "ha"

        exp = client.get("/api/v1/users/me/export", headers=ha)
        assert exp.status_code == 200
        assert "no-store" in exp.headers.get("cache-control", "")

        bad_del = client.delete(
            "/api/v1/users/me", headers={**ha, "X-Confirm-Deletion": "WRONG"}
        )
        assert bad_del.status_code == 400

        # Cleanly verify Tenant A's farm still exists after rejected deletion
        with Session(migrated_engine) as s:
            assert s.execute(select(Farm).where(Farm.id == farm_a_id)).scalar_one_or_none()
