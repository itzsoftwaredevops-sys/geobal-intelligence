"""API tests for /api/v1/institutions and /api/v1/reports (k-anonymity, grants, exports)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pyotp
import sqlalchemy as sa
from app.core.schemas import UserRole
from app.db.models import (
    AuditLog,
    Farm,
    Field,
    Membership,
    Role,
    SatelliteObservation,
    User,
    VegetationIndex,
)
from app.db.seed import seed_reference_data
from app.services.geospatial import geometry_to_ewkt
from app.worker import WorkerRunner, build_default_registry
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


def test_institutions_k_anonymity_grants_simulated_isolation_and_reports(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)

    # Org A (data owner) + Farmer + Org B (research institute)
    h_admin_a = _register_login(test_client, "fs-admin-a@example.com", "Admin A", with_mfa=True)
    org_a_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_a,
        json={
            "name": "Sahel Coop A",
            "slug": "sahel-coop-a",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]

    h_farmer_a = _register_login(test_client, "fs-farmer-a@example.com", "Secret Farmer Name")
    _add_org_member(migrated_engine, "fs-farmer-a@example.com", org_a_id, UserRole.FARMER)

    h_admin_b = _register_login(test_client, "fs-admin-b@example.com", "Admin B", with_mfa=True)
    org_b_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_b,
        json={
            "name": "Food Research B",
            "slug": "food-research-b",
            "org_type": "RESEARCH",
            "country_code": "NG",
        },
    ).json()["id"]
    h_researcher_b = _register_login(test_client, "fs-res-b@example.com", "Researcher B")
    _add_org_member(migrated_engine, "fs-res-b@example.com", org_b_id, UserRole.RESEARCHER)

    # Seed 10 real farms in Kaduna (released at k=10), 3 real farms in Kano (suppressed),
    # and 1 simulated farm in DemoState (excluded unless include_simulated=true).
    now = datetime.now(UTC)
    with Session(migrated_engine) as db:
        owner = db.scalar(sa.select(User).where(User.email == "fs-farmer-a@example.com"))
        assert owner is not None
        org_a_uuid = uuid.UUID(org_a_id)

        for i in range(10):
            farm = Farm(
                organization_id=org_a_uuid,
                owner_user_id=owner.id,
                name=f"PrivateKadunaFarm-{i}",
                country_code="NG",
                admin_region="Kaduna",
                centroid=geometry_to_ewkt({"type": "Point", "coordinates": [7.43, 10.52]}),
                is_simulated=False,
            )
            db.add(farm)
            db.flush()
            fld = Field(
                organization_id=org_a_uuid,
                farm_id=farm.id,
                name=f"PrivatePlot-{i}",
                location_point=geometry_to_ewkt({"type": "Point", "coordinates": [7.43, 10.52]}),
                is_simulated=False,
            )
            db.add(fld)
            db.flush()
            # Good SCL scene on farm 0..4, cloudy scene on farm 5 (must be ignored!)
            if i < 5:
                good = SatelliteObservation(
                    field_id=fld.id,
                    provider_name="copernicus_sentinel2",
                    scene_id=f"S2_FS_OK_{i}",
                    sensor="MSI",
                    acquired_at=now - timedelta(days=2),
                    cloud_cover_pct=8.0,
                    scl_quality_passed=True,
                    attribution="Copernicus",
                )
                db.add(good)
                db.flush()
                db.add(
                    VegetationIndex(
                        satellite_observation_id=good.id,
                        field_id=fld.id,
                        index_type="NDVI",
                        mean_val=0.30,
                        valid_pixel_pct=90.0,
                        anomaly_flag=True,
                    )
                )
            if i == 5:
                cloudy = SatelliteObservation(
                    field_id=fld.id,
                    provider_name="copernicus_sentinel2",
                    scene_id="S2_FS_CLOUDY",
                    sensor="MSI",
                    acquired_at=now - timedelta(days=1),
                    cloud_cover_pct=92.0,
                    scl_quality_passed=False,
                    attribution="Copernicus",
                )
                db.add(cloudy)
                db.flush()
                db.add(
                    VegetationIndex(
                        satellite_observation_id=cloudy.id,
                        field_id=fld.id,
                        index_type="NDVI",
                        mean_val=0.01,
                        valid_pixel_pct=8.0,
                        anomaly_flag=True,
                    )
                )

        for j in range(3):
            small_farm = Farm(
                organization_id=org_a_uuid,
                owner_user_id=owner.id,
                name=f"PrivateKanoFarm-{j}",
                country_code="NG",
                admin_region="Kano",
                centroid=geometry_to_ewkt({"type": "Point", "coordinates": [8.52, 12.00]}),
                is_simulated=False,
            )
            db.add(small_farm)

        db.add(
            Farm(
                organization_id=org_a_uuid,
                owner_user_id=owner.id,
                name="SimulatedDemoFarm",
                country_code="NG",
                admin_region="DemoState",
                centroid=geometry_to_ewkt({"type": "Point", "coordinates": [6.5, 9.0]}),
                is_simulated=True,
            )
        )
        db.commit()

    # 1. RBAC: FARMER blocked (403) on institutional endpoints
    assert test_client.get("/api/v1/institutions/overview", headers=h_farmer_a).status_code == 403
    assert (
        test_client.get("/api/v1/institutions/regional-indicators", headers=h_farmer_a).status_code
        == 403
    )
    assert (
        test_client.get("/api/v1/institutions/vulnerability-map", headers=h_farmer_a).status_code
        == 403
    )

    # 2. k-anonymity check & simulated isolation (Org A admin)
    ind_res = test_client.get(
        f"/api/v1/institutions/regional-indicators?organization_id={org_a_id}",
        headers=h_admin_a,
    )
    assert ind_res.status_code == 200, ind_res.text
    ind_body = ind_res.json()
    assert ind_body["contains_simulated"] is False
    assert ind_body["k_anonymity_threshold"] == 10
    assert ind_body["released_regions_count"] == 1
    assert ind_body["suppressed_regions_count"] == 1
    by_code = {r["region_code"]: r for r in ind_body["regions"]}
    assert "NG:DemoState" not in by_code
    assert by_code["NG:Kano"]["k_anonymity_suppressed"] is True
    assert by_code["NG:Kano"]["distinct_farms_count"] is None
    assert by_code["NG:Kano"]["coarse_centroid"] is None
    assert by_code["NG:Kaduna"]["k_anonymity_suppressed"] is False
    assert by_code["NG:Kaduna"]["distinct_farms_count"] == 10
    # Cloudy NDVI 0.01 must NOT corrupt mean 0.30
    assert by_code["NG:Kaduna"]["mean_ndvi_scl_passed"] == 0.3
    # Coarse grid snapped (not exact 7.43, 10.52)
    assert by_code["NG:Kaduna"]["coarse_centroid"] == {
        "type": "Point",
        "coordinates": [7.25, 10.75],
    }

    # With include_simulated=true -> DemoState appears with banner
    ind_sim = test_client.get(
        f"/api/v1/institutions/regional-indicators?organization_id={org_a_id}&include_simulated=true",
        headers=h_admin_a,
    ).json()
    assert ind_sim["contains_simulated"] is True
    assert ind_sim["simulated_data_banner"] is not None
    assert any(r["region_code"] == "NG:DemoState" for r in ind_sim["regions"])

    # Vulnerability map excludes suppressed cells
    vmap = test_client.get(
        f"/api/v1/institutions/vulnerability-map?organization_id={org_a_id}",
        headers=h_admin_a,
    ).json()
    assert vmap["released_regions_count"] == 1
    assert vmap["suppressed_regions_count"] == 1
    assert len(vmap["features"]) == 1
    assert vmap["features"][0]["properties"]["region_code"] == "NG:Kaduna"

    # 3. Cross-org DataAccessGrant lifecycle for Researcher B
    assert (
        test_client.get(
            f"/api/v1/institutions/overview?organization_id={org_a_id}",
            headers=h_researcher_b,
        ).status_code
        == 404
    )
    grant_res = test_client.post(
        "/api/v1/institutions/data-access-grants",
        headers=h_admin_a,
        json={
            "grantor_org_id": org_a_id,
            "grantee_org_id": org_b_id,
            "scope": "AGGREGATED_ONLY",
            "purpose": "Quarterly food security monitoring",
            "expires_at": (now + timedelta(days=30)).isoformat(),
        },
    )
    assert grant_res.status_code == 201, grant_res.text
    grant_id = grant_res.json()["id"]

    # After grant, Researcher B can read Org A's k-anonymized overview
    ov_b = test_client.get(
        f"/api/v1/institutions/overview?organization_id={org_a_id}",
        headers=h_researcher_b,
    )
    assert ov_b.status_code == 200, ov_b.text
    assert ov_b.json()["regions_released"] == 1
    assert ov_b.json()["regions_suppressed"] == 1

    # Revoke grant -> blocked again (404)
    rev = test_client.post(
        f"/api/v1/organizations/{org_a_id}/data-access-grants/{grant_id}/revoke",
        headers=h_admin_a,
    )
    assert rev.status_code == 200
    assert (
        test_client.get(
            f"/api/v1/institutions/overview?organization_id={org_a_id}",
            headers=h_researcher_b,
        ).status_code
        == 404
    )

    # 4. Reports lifecycle (CSV, JSON, GEOJSON), zero PII, worker job, IDOR & audit logs
    rep_csv = test_client.post(
        "/api/v1/reports/generate",
        headers=h_admin_a,
        json={
            "organization_id": org_a_id,
            "report_type": "REGIONAL_FOOD_SECURITY",
            "format": "CSV",
            "include_simulated": False,
        },
    )
    assert rep_csv.status_code == 201, rep_csv.text
    rep_id = rep_csv.json()["id"]
    assert rep_csv.json()["status"] == "READY"
    assert rep_csv.json()["contains_simulated"] is False

    rep_gj = test_client.post(
        "/api/v1/reports/generate",
        headers=h_admin_a,
        json={
            "organization_id": org_a_id,
            "report_type": "REGIONAL_FOOD_SECURITY",
            "format": "GEOJSON",
            "include_simulated": True,
        },
    )
    assert rep_gj.status_code == 201
    assert rep_gj.json()["contains_simulated"] is True

    # Status & download (presigned URL + inline bytes checked for zero PII)
    st = test_client.get(f"/api/v1/reports/{rep_id}/status", headers=h_admin_a)
    assert st.status_code == 200 and st.json()["status"] == "READY"

    dl_meta = test_client.get(f"/api/v1/reports/{rep_id}/download", headers=h_admin_a)
    assert dl_meta.status_code == 200
    assert "download_url" in dl_meta.json()
    assert dl_meta.json()["expires_in_seconds"] <= 300

    dl_inline = test_client.get(
        f"/api/v1/reports/{rep_id}/download?inline=true", headers=h_admin_a
    )
    assert dl_inline.status_code == 200
    csv_body = dl_inline.content.decode("utf-8")
    assert "NG:Kaduna" in csv_body
    assert "Secret Farmer Name" not in csv_body
    assert "fs-farmer-a@example.com" not in csv_body
    assert "PrivateKadunaFarm-0" not in csv_body

    # Cross-tenant Org B cannot read or download Org A reports (404)
    assert test_client.get(f"/api/v1/reports/{rep_id}/status", headers=h_admin_b).status_code == 404
    assert (
        test_client.get(f"/api/v1/reports/{rep_id}/download", headers=h_admin_b).status_code == 404
    )
    assert (
        test_client.get(
            f"/api/v1/reports/?organization_id={org_a_id}", headers=h_admin_b
        ).status_code
        == 404
    )

    # Worker processes queued post-export audit jobs
    worker = WorkerRunner(queue=test_client.app.state.queue, registry=build_default_registry())
    assert worker.process_one() is True
    assert worker.process_one() is True

    with Session(migrated_engine) as db:
        actions = set(
            db.scalars(
                sa.select(AuditLog.action).where(AuditLog.organization_id == uuid.UUID(org_a_id))
            ).all()
        )
        assert {"data_access_grants.create", "reports.generate", "reports.download"}.issubset(
            actions
        )