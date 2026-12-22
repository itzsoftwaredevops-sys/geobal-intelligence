"""API tests for /api/v1/pest-risk & /api/v1/alerts RBAC, idempotency, alerts & IDOR."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pyotp
import sqlalchemy as sa
from app.core.schemas import UserRole
from app.db.models import AuditLog, Membership, Role, User, WeatherObservation
from app.db.seed import seed_reference_data
from app.services.agro_climate import compute_location_hash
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


def test_pest_risk_end_to_end_alerts_rbac_and_idor(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)

    h_admin_a = _register_login(test_client, "pr-admin-a@example.com", "Admin A", with_mfa=True)
    org_a_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_a,
        json={
            "name": "Pest Coop A",
            "slug": "pest-coop-a",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]

    h_farmer_a = _register_login(test_client, "pr-farmer-a@example.com", "Farmer A")
    _add_org_member(migrated_engine, "pr-farmer-a@example.com", org_a_id, UserRole.FARMER)
    h_viewer_a = _register_login(test_client, "pr-viewer-a@example.com", "Viewer A")
    _add_org_member(migrated_engine, "pr-viewer-a@example.com", org_a_id, UserRole.FARM_MANAGER)
    h_agro_a = _register_login(test_client, "pr-agro-a@example.com", "Agronomist A")
    _add_org_member(migrated_engine, "pr-agro-a@example.com", org_a_id, UserRole.AGRONOMIST)

    h_admin_b = _register_login(test_client, "pr-admin-b@example.com", "Admin B", with_mfa=True)
    test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_b,
        json={
            "name": "Pest Coop B",
            "slug": "pest-coop-b",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    )

    farm_id = test_client.post(
        "/api/v1/farms/",
        headers=h_farmer_a,
        json={
            "organization_id": org_a_id,
            "name": "Kano Pest Farm",
            "country_code": "NG",
            "admin_region": "Kano",
            "centroid": {"type": "Point", "coordinates": [8.59, 12.0]},
        },
    ).json()["id"]

    viewer_id = test_client.get("/api/v1/users/me", headers=h_viewer_a).json()["id"]
    test_client.post(
        f"/api/v1/farms/{farm_id}/members",
        headers=h_farmer_a,
        json={"user_id": viewer_id, "access_level": "VIEWER"},
    )

    f1_id = test_client.post(
        "/api/v1/fields/",
        headers=h_farmer_a,
        json={
            "farm_id": farm_id,
            "name": "Maize Plot 1",
            "location_point": {"type": "Point", "coordinates": [8.59, 12.0]},
        },
    ).json()["id"]
    f2_id = test_client.post(
        "/api/v1/fields/",
        headers=h_farmer_a,
        json={
            "farm_id": farm_id,
            "name": "Maize Plot 2",
            "location_point": {"type": "Point", "coordinates": [8.59, 12.0]},
        },
    ).json()["id"]

    planting = (datetime.now(UTC).date() - timedelta(days=25)).isoformat()
    cycle_id = test_client.post(
        "/api/v1/crops/cycles",
        headers=h_farmer_a,
        json={"field_id": f1_id, "crop_code": "maize", "planting_date": planting},
    ).json()["id"]

    # Seed favorable weather for FALL_ARMYWORM (28°C, 65% RH, 4 mm rain)
    with Session(migrated_engine) as db:
        db.add(
            WeatherObservation(
                location_hash=compute_location_hash(12.0, 8.59),
                provider_name="open_meteo_fixture",
                data_type="HISTORICAL",
                observed_at=datetime.now(UTC) - timedelta(days=2),
                temp_c=28.0,
                humidity_pct=65.0,
                rainfall_mm=4.0,
            )
        )
        db.commit()

    # Catalog check
    cat = test_client.get(
        "/api/v1/pest-risk/catalog", headers=h_farmer_a, params={"crop_code": "maize"}
    )
    assert cat.status_code == 200
    assert any(p["pest_code"] == "FALL_ARMYWORM" for p in cat.json())

    # Viewer blocked (403) and invalid Point rejected (400)
    assert (
        test_client.post(
            "/api/v1/pest-risk/reports",
            headers=h_viewer_a,
            json={
                "field_id": f1_id,
                "pest_code": "FALL_ARMYWORM",
                "incidence_level": "HIGH",
            },
        ).status_code
        == 403
    )
    assert (
        test_client.post(
            "/api/v1/pest-risk/reports",
            headers=h_farmer_a,
            json={
                "field_id": f1_id,
                "pest_code": "FALL_ARMYWORM",
                "incidence_level": "HIGH",
                "location": {"type": "Point", "coordinates": [999.0, 12.0]},
            },
        ).status_code
        == 400
    )

    # Create report with Idempotency-Key replay
    r1 = test_client.post(
        "/api/v1/pest-risk/reports",
        headers={**h_farmer_a, "Idempotency-Key": "pest-sync-key-01"},
        json={
            "field_id": f1_id,
            "crop_cycle_id": cycle_id,
            "pest_code": "FALL_ARMYWORM",
            "incidence_level": "HIGH",
            "count_per_plot": 14,
            "is_simulated": True,
        },
    )
    assert r1.status_code == 201, r1.text
    rep1_id = r1.json()["id"]

    r1_replay = test_client.post(
        "/api/v1/pest-risk/reports",
        headers={**h_farmer_a, "Idempotency-Key": "pest-sync-key-01"},
        json={
            "field_id": f1_id,
            "crop_cycle_id": cycle_id,
            "pest_code": "FALL_ARMYWORM",
            "incidence_level": "HIGH",
        },
    )
    assert r1_replay.status_code == 200
    assert r1_replay.json()["id"] == rep1_id

    # Second affected field creates regional cluster
    test_client.post(
        "/api/v1/pest-risk/reports",
        headers=h_farmer_a,
        json={
            "field_id": f2_id,
            "pest_code": "FALL_ARMYWORM",
            "incidence_level": "MODERATE",
        },
    )

    # Verification RBAC: Farmer & Org Admin -> 403; Agronomist -> 200
    assert (
        test_client.post(f"/api/v1/pest-risk/reports/{rep1_id}/verify", headers=h_farmer_a)
        .status_code
        == 403
    )
    assert (
        test_client.post(f"/api/v1/pest-risk/reports/{rep1_id}/verify", headers=h_admin_a)
        .status_code
        == 403
    )
    verified = test_client.post(f"/api/v1/pest-risk/reports/{rep1_id}/verify", headers=h_agro_a)
    assert verified.status_code == 200
    assert verified.json()["is_verified"] is True

    # Assess risk -> CRITICAL + outbreak alert created
    assess = test_client.post(
        "/api/v1/pest-risk/assess",
        headers=h_agro_a,
        json={"field_id": f1_id, "pest_code": "FALL_ARMYWORM", "trigger_alert": True},
    )
    assert assess.status_code == 201, assess.text
    ab = assess.json()
    assert ab["risk_level"] == "CRITICAL"
    assert ab["is_ml_model"] is False
    assert ab["provenance_class"] == "MODEL_ESTIMATE"
    assert "NOT_TRAINED" in ab["limitations"]
    assert ab["alert_id"] is not None
    alert_id = ab["alert_id"]

    # Alerts list & acknowledge flow
    alerts_before = test_client.get("/api/v1/alerts/", headers=h_farmer_a)
    assert alerts_before.status_code == 200
    assert len(alerts_before.json()["data"]) == 1
    assert alerts_before.json()["data"][0]["acknowledged"] is False

    ack = test_client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=h_farmer_a)
    assert ack.status_code == 200
    assert ack.json()["status"] == "READ"

    alerts_after = test_client.get("/api/v1/alerts/", headers=h_farmer_a)
    assert alerts_after.json()["data"][0]["acknowledged"] is True

    # Regional risk overview
    regional = test_client.get("/api/v1/pest-risk/regional-risk", headers=h_admin_a)
    assert regional.status_code == 200
    rb = regional.json()
    assert rb["is_ml_model"] is False
    assert rb["contains_simulated"] is True
    assert len(rb["regions"]) == 1
    cell = rb["regions"][0]
    assert cell["total_reports_30d"] == 2
    assert cell["verified_reports_30d"] == 1
    assert cell["affected_fields_count"] == 2
    assert cell["active_alerts_count"] == 1

    # Cross-tenant IDOR: Org B Admin receives 404 across every Org A PestRisk/Alert endpoint
    assert (
        test_client.post(
            "/api/v1/pest-risk/reports",
            headers=h_admin_b,
            json={"field_id": f1_id, "pest_code": "FALL_ARMYWORM", "incidence_level": "LOW"},
        ).status_code
        == 404
    )
    assert (
        test_client.post(f"/api/v1/pest-risk/reports/{rep1_id}/verify", headers=h_admin_b)
        .status_code
        == 404
    )
    assert (
        test_client.post(
            "/api/v1/pest-risk/assess",
            headers=h_admin_b,
            json={"field_id": f1_id},
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            "/api/v1/pest-risk/risk-assessments", headers=h_admin_b, params={"field_id": f1_id}
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            "/api/v1/pest-risk/regional-risk",
            headers=h_admin_b,
            params={"organization_id": org_a_id},
        ).status_code
        == 404
    )
    assert (
        test_client.patch(f"/api/v1/alerts/{alert_id}/acknowledge", headers=h_admin_b).status_code
        == 404
    )

    with Session(migrated_engine) as db:
        actions = set(db.scalars(sa.select(AuditLog.action)).all())
        assert "pest_reports.create" in actions
        assert "pest_reports.verify" in actions
        assert "pest_risk.assess" in actions
        assert "alerts.create" in actions
        assert "alerts.acknowledge" in actions
