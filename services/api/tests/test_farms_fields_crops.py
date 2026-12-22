"""Tests for farms, farm_memberships, fields, crops, calendars, cycles, activities, and IDOR."""

from __future__ import annotations

import pyotp
from app.db.seed import seed_reference_data
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _signup_login(
    client: TestClient, email: str, *, with_mfa: bool = False
) -> tuple[str, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": email.split("@")[0]},  # noqa: S106
    )
    assert reg.status_code == 201, reg.text
    uid = str(reg.json()["id"])
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        assert ver.status_code == 200
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    return uid, headers


def test_full_farm_field_crop_lifecycle_and_idor_isolation(
    test_client: TestClient, db_session: Session
) -> None:
    seed_reference_data(db_session)

    # Crop catalog & calendars are available
    cat = test_client.get("/api/v1/crops/catalog")
    assert cat.status_code == 200
    codes = {c["code"] for c in cat.json()}
    assert codes == {"maize", "rice", "sorghum"}
    maize = next(c for c in cat.json() if c["code"] == "maize")
    assert set(maize["localized_names"].keys()) == {"en", "ha", "yo", "ig", "fr"}

    cals = test_client.get("/api/v1/crops/calendars?country_code=NG&crop_code=maize")
    assert cals.status_code == 200
    assert len(cals.json()) == 4

    # Setup Org A (Admin + Viewer Farmer) and Org B (Admin)
    _admin_a, ha = _signup_login(test_client, "farm-admin-a@example.com", with_mfa=True)
    viewer_id, hv = _signup_login(test_client, "viewer-a@example.com")
    _admin_b, hb = _signup_login(test_client, "farm-admin-b@example.com", with_mfa=True)

    org_a_id = test_client.post(
        "/api/v1/organizations/",
        headers=ha,
        json={"name": "Alpha Coop", "slug": "alpha-farm-coop", "country_code": "NG"},
    ).json()["id"]
    org_b_id = test_client.post(
        "/api/v1/organizations/",
        headers=hb,
        json={"name": "Beta Coop", "slug": "beta-farm-coop", "country_code": "GH"},
    ).json()["id"]

    # Invite viewer as FARMER into Org A
    assert (
        test_client.post(
            f"/api/v1/organizations/{org_a_id}/invitations",
            headers=ha,
            json={"email": "viewer-a@example.com", "role": "FARMER"},
        ).status_code
        == 201
    )

    # Create farm in Org A
    farm_res = test_client.post(
        "/api/v1/farms/",
        headers=ha,
        json={
            "organization_id": org_a_id,
            "name": "Kano North Farm",
            "country_code": "NG",
            "admin_region": "Kano",
            "centroid": {"type": "Point", "coordinates": [8.5167, 12.0022]},
        },
    )
    assert farm_res.status_code == 201, farm_res.text
    farm_id = farm_res.json()["id"]

    # Grant viewer VIEWER membership on farm_id -> can read, cannot write (403)
    assert (
        test_client.post(
            f"/api/v1/farms/{farm_id}/members",
            headers=ha,
            json={"user_id": viewer_id, "access_level": "VIEWER"},
        ).status_code
        == 201
    )
    assert test_client.get(f"/api/v1/farms/{farm_id}", headers=hv).status_code == 200
    assert (
        test_client.patch(
            f"/api/v1/farms/{farm_id}", headers=hv, json={"name": "Unauthorized"}
        ).status_code
        == 403
    )

    # Geometry validation dry-run endpoint
    poly = {
        "type": "Polygon",
        "coordinates": [
            [[8.51, 12.0], [8.512, 12.0], [8.512, 12.002], [8.51, 12.002], [8.51, 12.0]]
        ],
    }
    val = test_client.post("/api/v1/fields/validate-geometry", headers=ha, json={"geometry": poly})
    assert val.status_code == 200
    assert val.json()["valid"] is True
    assert val.json()["computed_area_ha"] > 4.0

    # Create field with valid polygon
    field_res = test_client.post(
        "/api/v1/fields/",
        headers=ha,
        json={"farm_id": farm_id, "name": "East Block", "boundary": poly, "soil_type": "loam"},
    )
    assert field_res.status_code == 201, field_res.text
    field_id = field_res.json()["id"]
    assert field_res.json()["computed_area_ha"] > 4.0

    # Invalid crop cycle date rejected (400)
    bad_cycle = test_client.post(
        "/api/v1/crops/cycles",
        headers=ha,
        json={
            "field_id": field_id,
            "crop_code": "maize",
            "planting_date": "2026-07-01",
            "expected_harvest_date": "2026-06-01",
        },
    )
    assert bad_cycle.status_code == 400

    # Valid crop cycle & activity
    cycle_res = test_client.post(
        "/api/v1/crops/cycles",
        headers=ha,
        json={
            "field_id": field_id,
            "crop_code": "maize",
            "variety": "SAMMAZ-15",
            "planting_date": "2026-06-15",
            "expected_harvest_date": "2026-10-05",
        },
    )
    assert cycle_res.status_code == 201
    cycle_id = cycle_res.json()["id"]

    act = test_client.post(
        "/api/v1/crops/activities",
        headers=ha,
        json={"field_id": field_id, "crop_cycle_id": cycle_id, "activity_type": "PLANTING"},
    )
    assert act.status_code == 201

    # Strict cross-tenant IDOR protection: Org B admin receives 404 everywhere
    assert test_client.get(f"/api/v1/farms/{farm_id}", headers=hb).status_code == 404
    assert (
        test_client.patch(
            f"/api/v1/farms/{farm_id}", headers=hb, json={"name": "Cross Tenant"}
        ).status_code
        == 404
    )
    assert test_client.get(f"/api/v1/fields/{field_id}", headers=hb).status_code == 404
    assert (
        test_client.get(f"/api/v1/crops/cycles?field_id={field_id}", headers=hb).status_code
        == 404
    )
    assert (
        test_client.patch(
            f"/api/v1/crops/cycles/{cycle_id}", headers=hb, json={"status": "FAILED"}
        ).status_code
        == 404
    )
    assert (
        test_client.get(f"/api/v1/crops/activities?field_id={field_id}", headers=hb).status_code
        == 404
    )

    # Cannot create farm inside another org
    assert (
        test_client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_b_id,
                "name": "Cross Org Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).status_code
        == 404
    )

    # Soft-archive farm removes it from subsequent GET
    assert test_client.delete(f"/api/v1/farms/{farm_id}", headers=ha).status_code == 200
    assert test_client.get(f"/api/v1/farms/{farm_id}", headers=ha).status_code == 404
