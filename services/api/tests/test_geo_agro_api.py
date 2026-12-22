"""Offline API tests for /api/v1/geo endpoints, SCL gating, anomalies, compare, layer & IDOR."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.satellite import SatelliteScenePayload, SpectralBandSamples
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.core.schemas import UserRole
from app.db.models import AuditLog, Membership, Role, User
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


class _FakeSatelliteProvider:
    provider_name = "copernicus_sentinel2_fake"
    attribution = "Contains modified Copernicus Sentinel data [2026] (OFFLINE FIXTURE)"
    license_note = "Offline test fixture"
    is_configured = True

    def __init__(self, scenes: list[SatelliteScenePayload]) -> None:
        self._scenes = scenes

    def search_scenes(
        self,
        bbox: tuple[float, float, float, float],
        start_date: date,
        end_date: date,
        max_cloud_cover_pct: float = 40.0,
    ) -> list[SatelliteScenePayload]:
        _ = (bbox, start_date, end_date, max_cloud_cover_pct)
        return self._scenes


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


def _dense_square(lon0: float, lat0: float, size: float = 0.01) -> dict[str, object]:
    steps = 4
    ring = (
        [[lon0 + i * (size / steps), lat0] for i in range(steps)]
        + [[lon0 + size, lat0 + i * (size / steps)] for i in range(steps)]
        + [[lon0 + size - i * (size / steps), lat0 + size] for i in range(steps)]
        + [[lon0, lat0 + size - i * (size / steps)] for i in range(steps)]
    )
    ring.append(ring[0])
    return {"type": "Polygon", "coordinates": [ring]}


def test_unconfigured_provider_returns_honest_503(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)
    ha = _register_login(test_client, "geo-unconf-a@example.com", "Admin A", with_mfa=True)
    org_id = test_client.post(
        "/api/v1/organizations/",
        headers=ha,
        json={
            "name": "Geo Unconf Coop",
            "slug": "geo-unconf-coop",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]
    farm_id = test_client.post(
        "/api/v1/farms/",
        headers=ha,
        json={
            "organization_id": org_id,
            "name": "Unconf Farm",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]
    field_id = test_client.post(
        "/api/v1/fields/",
        headers=ha,
        json={"farm_id": farm_id, "name": "Plot 1", "boundary": _dense_square(8.50, 12.00)},
    ).json()["id"]

    res = test_client.post(
        f"/api/v1/geo/fields/{field_id}/sync",
        headers=ha,
        json={
            "start_date": (date.today() - timedelta(days=10)).isoformat(),
            "end_date": date.today().isoformat(),
        },
    )
    assert res.status_code == 503
    assert "PROVIDER_UNAVAILABLE" in res.text
    _ = migrated_engine


def test_geo_agro_api_sync_scl_anomaly_compare_layer_and_idor(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    base_dt = datetime(2026, 11, 1, 10, 0, tzinfo=UTC)
    healthy = SpectralBandSamples(
        b02=[0.04] * 10,
        b04=[0.06] * 10,
        b08=[0.48] * 10,
        b11=[0.18] * 10,
        scl=[4] * 8 + [5, 4],
    )
    stressed = SpectralBandSamples(
        b02=[0.08] * 10,
        b04=[0.18] * 10,
        b08=[0.42] * 10,
        b11=[0.28] * 10,
        scl=[4] * 9 + [8],
    )
    scenes = [
        SatelliteScenePayload(
            provider_name="copernicus_sentinel2_fake",
            scene_id="S2_CLOUDY",
            sensor="Sentinel-2 L2A",
            acquired_at=base_dt,
            cloud_cover_pct=55.0,
            bbox=(8.50, 12.00, 8.51, 12.01),
            attribution="Contains modified Copernicus Sentinel data [2026]",
            band_samples=healthy,
        ),
        SatelliteScenePayload(
            provider_name="copernicus_sentinel2_fake",
            scene_id="S2_CLEAN_1",
            sensor="Sentinel-2 L2A",
            acquired_at=base_dt + timedelta(days=5),
            cloud_cover_pct=8.0,
            bbox=(8.50, 12.00, 8.51, 12.01),
            attribution="Contains modified Copernicus Sentinel data [2026]",
            band_samples=healthy,
        ),
        SatelliteScenePayload(
            provider_name="copernicus_sentinel2_fake",
            scene_id="S2_CLEAN_2",
            sensor="Sentinel-2 L2A",
            acquired_at=base_dt + timedelta(days=10),
            cloud_cover_pct=6.0,
            bbox=(8.50, 12.00, 8.51, 12.01),
            attribution="Contains modified Copernicus Sentinel data [2026]",
            band_samples=healthy,
        ),
        SatelliteScenePayload(
            provider_name="copernicus_sentinel2_fake",
            scene_id="S2_DROP_3",
            sensor="Sentinel-2 L2A",
            acquired_at=base_dt + timedelta(days=15),
            cloud_cover_pct=12.0,
            bbox=(8.50, 12.00, 8.51, 12.01),
            attribution="Contains modified Copernicus Sentinel data [2026]",
            band_samples=stressed,
        ),
    ]

    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media", healthy=True),
        queue=InMemoryTaskQueue(),
        satellite_providers=[_FakeSatelliteProvider(scenes)],
    )

    with TestClient(app) as client:
        h_admin_a = _register_login(client, "geo-admin-a@example.com", "Admin A", with_mfa=True)
        org_a_id = client.post(
            "/api/v1/organizations/",
            headers=h_admin_a,
            json={
                "name": "Geo Coop A",
                "slug": "geo-coop-a",
                "org_type": "COOPERATIVE",
                "country_code": "NG",
            },
        ).json()["id"]
        h_farmer_a = _register_login(client, "geo-farmer-a@example.com", "Farmer A")
        _add_org_member(migrated_engine, "geo-farmer-a@example.com", org_a_id, UserRole.FARMER)
        h_viewer_a = _register_login(client, "geo-viewer-a@example.com", "Viewer A")
        _add_org_member(
            migrated_engine, "geo-viewer-a@example.com", org_a_id, UserRole.FARM_MANAGER
        )

        h_admin_b = _register_login(client, "geo-admin-b@example.com", "Admin B", with_mfa=True)
        org_b_id = client.post(
            "/api/v1/organizations/",
            headers=h_admin_b,
            json={
                "name": "Geo Coop B",
                "slug": "geo-coop-b",
                "org_type": "COOPERATIVE",
                "country_code": "NG",
            },
        ).json()["id"]

        farm_a_id = client.post(
            "/api/v1/farms/",
            headers=h_farmer_a,
            json={
                "organization_id": org_a_id,
                "name": "Kano EO Farm A",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        viewer_id = client.get("/api/v1/users/me", headers=h_viewer_a).json()["id"]
        client.post(
            f"/api/v1/farms/{farm_a_id}/members",
            headers=h_farmer_a,
            json={"user_id": viewer_id, "access_level": "VIEWER"},
        )

        f1_id = client.post(
            "/api/v1/fields/",
            headers=h_farmer_a,
            json={"farm_id": farm_a_id, "name": "Block 1", "boundary": _dense_square(8.50, 12.00)},
        ).json()["id"]
        f2_id = client.post(
            "/api/v1/fields/",
            headers=h_farmer_a,
            json={"farm_id": farm_a_id, "name": "Block 2", "boundary": _dense_square(8.52, 12.00)},
        ).json()["id"]

        farm_b_id = client.post(
            "/api/v1/farms/",
            headers=h_admin_b,
            json={
                "organization_id": org_b_id,
                "name": "Kano EO Farm B",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        fb_id = client.post(
            "/api/v1/fields/",
            headers=h_admin_b,
            json={
                "farm_id": farm_b_id,
                "name": "Org B Plot",
                "boundary": _dense_square(8.50, 12.00),
            },
        ).json()["id"]

        # Viewer blocked (403) on sync
        assert (
            client.post(
                f"/api/v1/geo/fields/{f1_id}/sync",
                headers=h_viewer_a,
                json={"start_date": "2026-10-30", "end_date": "2026-11-25"},
            ).status_code
            == 403
        )

        # Sync Block 1 -> 4 scenes fetched, 3 passed SCL (cloudy rejected), 9 index rows
        sync_res = client.post(
            f"/api/v1/geo/fields/{f1_id}/sync",
            headers=h_farmer_a,
            json={"start_date": "2026-10-30", "end_date": "2026-11-25"},
        )
        assert sync_res.status_code == 200, sync_res.text
        sb = sync_res.json()
        assert sb["scenes_fetched"] == 4
        assert sb["scenes_passed_scl"] == 3
        assert sb["indices_created"] == 9
        assert sb["disclaimer_code"] == "ANOMALY_NOT_DISEASE_CONFIRMATION"

        # Vegetation indices exclude cloudy scene and flag the sharp drop on scene 3
        trends = client.get(
            f"/api/v1/geo/fields/{f1_id}/vegetation-indices",
            headers=h_farmer_a,
            params={"index_type": "NDVI"},
        )
        assert trends.status_code == 200
        tb = trends.json()
        assert tb["summary"]["valid_observation_count"] == 3
        assert tb["summary"]["anomaly_detected"] is True
        assert tb["summary"]["disclaimer_code"] == "ANOMALY_NOT_DISEASE_CONFIRMATION"
        assert tb["points"][-1]["anomaly_flag"] is True
        assert "(B08 - B04)" in tb["summary"]["formula"]

        # Manual ingest-scene on Block 2 (healthy)
        ing = client.post(
            f"/api/v1/geo/fields/{f2_id}/ingest-scene",
            headers=h_farmer_a,
            json={
                "provider_name": "manual_fixture",
                "scene_id": "FIX_F2_1",
                "sensor": "Sentinel-2 L2A",
                "acquired_at": "2026-11-16T10:00:00Z",
                "cloud_cover_pct": 5.0,
                "attribution": "Contains modified Copernicus Sentinel data [2026]",
                "band_samples": {
                    "b02": healthy.b02,
                    "b04": healthy.b04,
                    "b08": healthy.b08,
                    "b11": healthy.b11,
                    "scl": healthy.scl,
                },
                "is_simulated": True,
            },
        )
        assert ing.status_code == 201, ing.text
        assert ing.json()["indices_created"] == 3

        # Compare Org A fields -> 200; mixing in Org B field -> 404
        cmp_ok = client.get(
            "/api/v1/geo/fields/compare",
            headers=h_farmer_a,
            params=[("field_ids", f1_id), ("field_ids", f2_id)],
        )
        assert cmp_ok.status_code == 200, cmp_ok.text
        cb = cmp_ok.json()
        assert len(cb["fields"]) == 2
        assert cb["contains_simulated"] is True
        assert cb["disclaimer_code"] == "ANOMALY_NOT_DISEASE_CONFIRMATION"

        cmp_idor = client.get(
            "/api/v1/geo/fields/compare",
            headers=h_farmer_a,
            params=[("field_ids", f1_id), ("field_ids", fb_id)],
        )
        assert cmp_idor.status_code == 404

        # MapLibre NDVI layer returns only Org A fields intersecting bbox with simplified geometry
        layer = client.get(
            "/api/v1/geo/layers/ndvi",
            headers=h_farmer_a,
            params={"bbox": "8.49,11.99,8.54,12.02", "zoom": 10.0},
        )
        assert layer.status_code == 200, layer.text
        lb = layer.json()
        assert lb["type"] == "FeatureCollection"
        returned_ids = {f["id"] for f in lb["features"]}
        assert returned_ids == {f1_id, f2_id}
        assert fb_id not in returned_ids
        assert lb["metadata"]["simplified"] is True
        assert lb["metadata"]["disclaimer_code"] == "ANOMALY_NOT_DISEASE_CONFIRMATION"

        # Invalid bbox -> 400
        assert (
            client.get(
                "/api/v1/geo/layers/ndvi",
                headers=h_farmer_a,
                params={"bbox": "999,1,2,3"},
            ).status_code
            == 400
        )

        # Cross-tenant IDOR: Org B admin receives 404 on Org A routes
        assert (
            client.get(
                f"/api/v1/geo/fields/{f1_id}/satellite-observations", headers=h_admin_b
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/geo/fields/{f1_id}/vegetation-indices", headers=h_admin_b
            ).status_code
            == 404
        )
        assert (
            client.post(
                f"/api/v1/geo/fields/{f1_id}/sync",
                headers=h_admin_b,
                json={"start_date": "2026-10-30", "end_date": "2026-11-25"},
            ).status_code
            == 404
        )

    with Session(migrated_engine) as db:
        actions = set(db.scalars(sa.select(AuditLog.action)).all())
        assert "geo.sync" in actions
        assert "geo.ingest_scene" in actions
