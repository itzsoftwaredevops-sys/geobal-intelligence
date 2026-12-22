"""API tests for /api/v1/crop-growth records, harvest, timeline, anomalies, RBAC & IDOR."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pyotp
import sqlalchemy as sa
from app.core.schemas import UserRole
from app.db.models import AuditLog, Membership, Role, User
from app.db.seed import seed_reference_data
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _register_login(
    client: TestClient, email: str, name: str, *, with_mfa: bool = False
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        assert ver.status_code == 200, ver.text
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    return headers


def _add_org_member(engine: Engine, email: str, org_id: str, role_enum: UserRole) -> None:
    import uuid

    with Session(engine) as db:
        user = db.scalar(sa.select(User).where(User.email == email))
        role = db.scalar(sa.select(Role).where(Role.name == role_enum.value))
        assert user is not None and role is not None
        db.add(
            Membership(
                user_id=user.id,
                organization_id=uuid.UUID(org_id),
                role_id=role.id,
                status="ACTIVE",
            )
        )
        db.commit()


def test_crop_growth_lifecycle_timeline_anomalies_harvest_and_idor(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)

    h_admin_a = _register_login(test_client, "cg-admin-a@example.com", "Admin A", with_mfa=True)
    org_a_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_a,
        json={
            "name": "Growth Coop A",
            "slug": "growth-coop-a",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]
    h_farmer_a = _register_login(test_client, "cg-farmer-a@example.com", "Farmer A")
    _add_org_member(migrated_engine, "cg-farmer-a@example.com", org_a_id, UserRole.FARMER)
    h_viewer_a = _register_login(test_client, "cg-viewer-a@example.com", "Viewer A")
    _add_org_member(migrated_engine, "cg-viewer-a@example.com", org_a_id, UserRole.FARM_MANAGER)

    h_admin_b = _register_login(test_client, "cg-admin-b@example.com", "Admin B", with_mfa=True)
    test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_b,
        json={
            "name": "Growth Coop B",
            "slug": "growth-coop-b",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    )

    farm_id = test_client.post(
        "/api/v1/farms/",
        headers=h_farmer_a,
        json={
            "organization_id": org_a_id,
            "name": "Kano Growth Farm",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]

    viewer_id = test_client.get("/api/v1/users/me", headers=h_viewer_a).json()["id"]
    test_client.post(
        f"/api/v1/farms/{farm_id}/members",
        headers=h_farmer_a,
        json={"user_id": viewer_id, "access_level": "VIEWER"},
    )

    field_id = test_client.post(
        "/api/v1/fields/",
        headers=h_farmer_a,
        json={
            "farm_id": farm_id,
            "name": "East Maize Field",
            "boundary": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [8.50, 12.00],
                        [8.51, 12.00],
                        [8.51, 12.01],
                        [8.50, 12.01],
                        [8.50, 12.00],
                    ]
                ],
            },
        },
    ).json()["id"]

    today = datetime.now(UTC).date()
    planting = today - timedelta(days=65)
    cycle_id = test_client.post(
        "/api/v1/crops/cycles",
        headers=h_farmer_a,
        json={
            "field_id": field_id,
            "crop_code": "maize",
            "variety": "SAMMAZ 15",
            "planting_date": planting.isoformat(),
            "expected_harvest_date": (planting + timedelta(days=115)).isoformat(),
        },
    ).json()["id"]

    # Viewer blocked (403) and absurd pre-planting timestamp rejected (400)
    assert (
        test_client.post(
            "/api/v1/crop-growth/growth-records",
            headers=h_viewer_a,
            json={
                "crop_cycle_id": cycle_id,
                "stage_code": "VEGETATIVE",
                "stage_label": "Vegetative",
            },
        ).status_code
        == 403
    )
    assert (
        test_client.post(
            "/api/v1/crop-growth/growth-records",
            headers=h_farmer_a,
            json={
                "crop_cycle_id": cycle_id,
                "stage_code": "EMERGENCE",
                "stage_label": "Too Early",
                "observed_at": datetime(
                    planting.year, planting.month, planting.day, tzinfo=UTC
                ).replace(tzinfo=UTC).__sub__(timedelta(days=30)).isoformat(),
            },
        ).status_code
        == 400
    )

    # Create delayed, stunted field growth record with Idempotency-Key replay
    g_payload = {
        "crop_cycle_id": cycle_id,
        "stage_code": "VEGETATIVE",
        "stage_label": "Delayed Vegetative",
        "observed_height_cm": 28.0,
        "health_note": "Uneven vigor after dry spell.",
        "observed_at": datetime.now(UTC).isoformat(),
        "is_simulated": True,
    }
    g1 = test_client.post(
        "/api/v1/crop-growth/growth-records",
        headers={**h_farmer_a, "Idempotency-Key": "cg-idem-01"},
        json=g_payload,
    )
    assert g1.status_code == 201, g1.text
    g1_id = g1.json()["id"]
    assert g1.json()["source_kind"] == "FIELD_OBSERVED"
    assert g1.json()["provenance_class"] == "OBSERVED"

    g1_replay = test_client.post(
        "/api/v1/crop-growth/growth-records",
        headers={**h_farmer_a, "Idempotency-Key": "cg-idem-01"},
        json=g_payload,
    )
    assert g1_replay.status_code == 200
    assert g1_replay.json()["id"] == g1_id

    # Log a field activity linked to the cycle
    test_client.post(
        "/api/v1/crops/activities",
        headers=h_farmer_a,
        json={
            "field_id": field_id,
            "crop_cycle_id": cycle_id,
            "activity_type": "WEEDING",
            "notes": "Manual inter-row weeding completed.",
        },
    )

    # Ingest 1 cloudy scene (must be excluded) + 1 valid low-NDVI scene (~0.29)
    low_ndvi_bands = {
        "b02": [0.06] * 10,
        "b04": [0.22] * 10,
        "b08": [0.40] * 10,
        "b11": [0.25] * 10,
        "scl": [4] * 9 + [5],
    }
    test_client.post(
        f"/api/v1/geo/fields/{field_id}/ingest-scene",
        headers=h_farmer_a,
        json={
            "provider_name": "fixture_s2",
            "scene_id": "CG_CLOUDY",
            "acquired_at": (datetime.now(UTC) - timedelta(days=10)).isoformat(),
            "cloud_cover_pct": 60.0,
            "attribution": "Contains modified Copernicus Sentinel data [2026]",
            "band_samples": low_ndvi_bands,
            "is_simulated": True,
        },
    )
    test_client.post(
        f"/api/v1/geo/fields/{field_id}/ingest-scene",
        headers=h_farmer_a,
        json={
            "provider_name": "fixture_s2",
            "scene_id": "CG_LOW_NDVI",
            "acquired_at": (datetime.now(UTC) - timedelta(days=3)).isoformat(),
            "cloud_cover_pct": 8.0,
            "attribution": "Contains modified Copernicus Sentinel data [2026]",
            "band_samples": low_ndvi_bands,
            "is_simulated": True,
        },
    )

    # Verify timeline excludes cloudy scene and separates FIELD_OBSERVED vs SATELLITE_PROXY
    tl = test_client.get(f"/api/v1/crop-growth/cycles/{cycle_id}/timeline", headers=h_farmer_a)
    assert tl.status_code == 200, tl.text
    tb = tl.json()
    assert tb["stage_alignment_status"] == "DELAYED"
    assert tb["contains_simulated"] is True
    proxy_events = [e for e in tb["events"] if e["event_type"] == "VEGETATION_PROXY"]
    assert len(proxy_events) == 1
    assert proxy_events[0]["source_kind"] == "SATELLITE_PROXY"
    assert proxy_events[0]["provenance_class"] == "MODEL_ESTIMATE"
    event_types = {e["event_type"] for e in tb["events"]}
    assert {"PLANTING", "GROWTH_OBSERVATION", "FIELD_ACTIVITY", "VEGETATION_PROXY"} <= event_types

    # Verify anomalies detect STAGE_DELAY, HEIGHT_BELOW_EXPECTED_RANGE, and SATELLITE_VIGOR_LOW
    anom = test_client.get(f"/api/v1/crop-growth/cycles/{cycle_id}/anomalies", headers=h_farmer_a)
    assert anom.status_code == 200, anom.text
    ab = anom.json()
    codes = {a["code"] for a in ab["anomalies"]}
    assert "STAGE_DELAY" in codes
    assert "HEIGHT_BELOW_EXPECTED_RANGE" in codes
    assert "SATELLITE_VIGOR_LOW" in codes
    assert ab["satellite_observations_count"] == 1

    # Record harvest: invalid early date -> 400; valid harvest -> HARVESTED + yield_t_per_ha
    assert (
        test_client.post(
            f"/api/v1/crop-growth/cycles/{cycle_id}/harvest",
            headers=h_farmer_a,
            json={"actual_harvest_date": (planting - timedelta(days=5)).isoformat()},
        ).status_code
        == 400
    )
    harv = test_client.post(
        f"/api/v1/crop-growth/cycles/{cycle_id}/harvest",
        headers=h_farmer_a,
        json={
            "actual_harvest_date": today.isoformat(),
            "yield_kg": 4200.0,
            "notes": "Harvested dry maize ears cleanly.",
        },
    )
    assert harv.status_code == 200, harv.text
    hb = harv.json()
    assert hb["status"] == "HARVESTED"
    assert hb["yield_t_per_ha"] is not None and hb["yield_t_per_ha"] > 0

    tl_after = test_client.get(
        f"/api/v1/crop-growth/cycles/{cycle_id}/timeline", headers=h_farmer_a
    )
    assert any(e["event_type"] == "HARVEST" for e in tl_after.json()["events"])

    # Cross-tenant IDOR: Org B Admin receives 404 across all CropGrowth routes
    assert (
        test_client.post(
            "/api/v1/crop-growth/growth-records",
            headers=h_admin_b,
            json=g_payload,
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            "/api/v1/crop-growth/growth-records",
            headers=h_admin_b,
            params={"crop_cycle_id": cycle_id},
        ).status_code
        == 404
    )
    assert (
        test_client.post(
            f"/api/v1/crop-growth/cycles/{cycle_id}/harvest",
            headers=h_admin_b,
            json={"actual_harvest_date": today.isoformat()},
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/crop-growth/cycles/{cycle_id}/timeline", headers=h_admin_b
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/crop-growth/cycles/{cycle_id}/anomalies", headers=h_admin_b
        ).status_code
        == 404
    )

    with Session(migrated_engine) as db:
        actions = set(db.scalars(sa.select(AuditLog.action)).all())
        assert "growth_records.create" in actions
        assert "crop_cycles.harvest" in actions
