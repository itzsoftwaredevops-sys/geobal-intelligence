"""Offline API tests for /api/v1/climate endpoints, caching, fallback, RBAC, and IDOR."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.adapters.weather import (
    DailyWeatherPoint,
    WeatherProviderError,
    WeatherSeriesResult,
)
from app.core.config import Settings
from app.core.schemas import UserRole
from app.db.models import AuditLog, Membership, Role, User, WeatherObservation
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


class _FakeWeatherProvider:
    provider_name = "open_meteo_fake"
    attribution = "Fake Open-Meteo Test Provider (OFFLINE)"
    license_note = "Offline test fixture"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.forecast_calls = 0
        self.history_calls = 0

    def fetch_forecast(self, lat: float, lon: float, days: int) -> WeatherSeriesResult:
        self.forecast_calls += 1
        if self.fail:
            raise WeatherProviderError(self.provider_name, "simulated outage", retryable=True)
        today = datetime.now(UTC).date()
        points = [
            DailyWeatherPoint(
                observed_date=today + timedelta(days=i),
                temp_min_c=22.0,
                temp_max_c=35.5 if i < 3 else 32.0,
                temp_mean_c=28.5,
                humidity_pct=82.0 if i < 3 else 62.0,
                rainfall_mm=30.0 if i == 0 else 0.0,
                wind_speed_ms=5.0,
                soil_moisture=None,
            )
            for i in range(days)
        ]
        return WeatherSeriesResult(
            provider_name=self.provider_name,
            attribution=self.attribution,
            license_note=self.license_note,
            data_type="FORECAST",
            latitude=round(lat, 2),
            longitude=round(lon, 2),
            retrieved_at=datetime.now(UTC),
            daily=points,
            soil_moisture_available=False,
        )

    def fetch_history(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> WeatherSeriesResult:
        self.history_calls += 1
        if self.fail:
            raise WeatherProviderError(self.provider_name, "simulated outage", retryable=True)
        span = (end_date - start_date).days + 1
        points = [
            DailyWeatherPoint(
                observed_date=start_date + timedelta(days=i),
                temp_min_c=21.0,
                temp_max_c=33.0,
                temp_mean_c=27.0,
                humidity_pct=68.0,
                rainfall_mm=2.5 if i % 4 == 0 else 0.0,
                wind_speed_ms=4.0,
                soil_moisture=None,
            )
            for i in range(span)
        ]
        return WeatherSeriesResult(
            provider_name=self.provider_name,
            attribution=self.attribution,
            license_note=self.license_note,
            data_type="HISTORICAL",
            latitude=round(lat, 2),
            longitude=round(lon, 2),
            retrieved_at=datetime.now(UTC),
            daily=points,
            soil_moisture_available=False,
        )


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


def test_climate_api_cache_indicators_station_ingest_outage_and_idor(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    provider = _FakeWeatherProvider(fail=False)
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
        weather_providers=[provider],
    )

    with TestClient(app) as client:
        h_admin_a = _register_login(client, "cl-admin-a@example.com", "Admin A", with_mfa=True)
        org_a_id = client.post(
            "/api/v1/organizations/",
            headers=h_admin_a,
            json={
                "name": "Climate Coop A",
                "slug": "climate-coop-a",
                "org_type": "COOPERATIVE",
                "country_code": "NG",
            },
        ).json()["id"]

        h_farmer_a = _register_login(client, "cl-farmer-a@example.com", "Farmer A")
        _add_org_member(migrated_engine, "cl-farmer-a@example.com", org_a_id, UserRole.FARMER)

        h_viewer_a = _register_login(client, "cl-viewer-a@example.com", "Viewer A")
        _add_org_member(migrated_engine, "cl-viewer-a@example.com", org_a_id, UserRole.FARM_MANAGER)

        h_admin_b = _register_login(client, "cl-admin-b@example.com", "Admin B", with_mfa=True)
        client.post(
            "/api/v1/organizations/",
            headers=h_admin_b,
            json={
                "name": "Climate Coop B",
                "slug": "climate-coop-b",
                "org_type": "COOPERATIVE",
                "country_code": "NG",
            },
        )

        farm_id = client.post(
            "/api/v1/farms/",
            headers=h_farmer_a,
            json={
                "organization_id": org_a_id,
                "name": "Kano Climate Farm",
                "country_code": "NG",
                "admin_region": "Kano",
                "centroid": {"type": "Point", "coordinates": [8.5919, 12.0022]},
            },
        ).json()["id"]

        viewer_id = client.get("/api/v1/users/me", headers=h_viewer_a).json()["id"]
        client.post(
            f"/api/v1/farms/{farm_id}/members",
            headers=h_farmer_a,
            json={"user_id": viewer_id, "access_level": "VIEWER"},
        )

        field_id = client.post(
            "/api/v1/fields/",
            headers=h_farmer_a,
            json={
                "farm_id": farm_id,
                "name": "Plot West",
                "boundary": {
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [8.590, 12.000],
                            [8.592, 12.000],
                            [8.592, 12.002],
                            [8.590, 12.002],
                            [8.590, 12.000],
                        ]
                    ],
                },
            },
        ).json()["id"]

        planting_date = (datetime.now(UTC).date() - timedelta(days=25)).isoformat()
        client.post(
            "/api/v1/crops/cycles",
            headers=h_farmer_a,
            json={"field_id": field_id, "crop_code": "maize", "planting_date": planting_date},
        )

        # 1. Live forecast -> cached forecast
        fc1 = client.get(
            "/api/v1/climate/forecast", headers=h_farmer_a, params={"field_id": field_id}
        )
        assert fc1.status_code == 200, fc1.text
        b1 = fc1.json()
        assert b1["metadata"]["is_cached"] is False
        assert b1["metadata"]["is_stale"] is False
        assert b1["metadata"]["provenance_class"] == "FORECAST"
        assert "Open-Meteo" in b1["metadata"]["attribution"]
        assert provider.forecast_calls == 1

        fc2 = client.get(
            "/api/v1/climate/forecast", headers=h_farmer_a, params={"field_id": field_id}
        )
        assert fc2.status_code == 200
        assert fc2.json()["metadata"]["is_cached"] is True
        assert fc2.json()["metadata"]["is_stale"] is False
        assert provider.forecast_calls == 1

        # 2. History validation & valid query
        today = datetime.now(UTC).date()
        assert (
            client.get(
                "/api/v1/climate/history",
                headers=h_farmer_a,
                params={
                    "lat": 12.0,
                    "lon": 8.59,
                    "start_date": today.isoformat(),
                    "end_date": (today - timedelta(days=2)).isoformat(),
                },
            ).status_code
            == 400
        )
        assert (
            client.get(
                "/api/v1/climate/history",
                headers=h_farmer_a,
                params={
                    "lat": 12.0,
                    "lon": 8.59,
                    "start_date": (today - timedelta(days=120)).isoformat(),
                    "end_date": (today - timedelta(days=1)).isoformat(),
                },
            ).status_code
            == 400
        )
        hist = client.get(
            "/api/v1/climate/history",
            headers=h_farmer_a,
            params={
                "field_id": field_id,
                "start_date": (today - timedelta(days=5)).isoformat(),
                "end_date": (today - timedelta(days=1)).isoformat(),
            },
        )
        assert hist.status_code == 200
        assert hist.json()["metadata"]["provenance_class"] == "OBSERVED"

        # 3. Indicators endpoint
        ind = client.get(
            "/api/v1/climate/indicators",
            headers=h_farmer_a,
            params={"field_id": field_id, "crop_code": "maize"},
        )
        assert ind.status_code == 200
        ind_body = ind.json()
        assert ind_body["heavy_rain_days"] >= 1
        assert ind_body["soil_moisture_available"] is False
        assert "does NOT independently confirm" in ind_body["humidity_advisory_note"]

        # 4. Station observation ingest + RBAC + validation
        bad_ingest = client.post(
            "/api/v1/climate/observations/ingest",
            headers=h_farmer_a,
            json={
                "field_id": field_id,
                "observed_at": datetime.now(UTC).isoformat(),
                "humidity_pct": 150.0,
            },
        )
        assert bad_ingest.status_code == 422

        assert (
            client.post(
                "/api/v1/climate/observations/ingest",
                headers=h_viewer_a,
                json={
                    "field_id": field_id,
                    "observed_at": datetime.now(UTC).isoformat(),
                    "temp_c": 29.0,
                },
            ).status_code
            == 403
        )

        ok_ingest = client.post(
            "/api/v1/climate/observations/ingest",
            headers=h_farmer_a,
            json={
                "field_id": field_id,
                "observed_at": datetime.now(UTC).isoformat(),
                "temp_c": 29.4,
                "humidity_pct": 64.0,
                "rainfall_mm": 4.2,
                "soil_moisture": 0.24,
                "notes": "Manual rain gauge reading after morning shower.",
            },
        )
        assert ok_ingest.status_code == 201, ok_ingest.text
        assert ok_ingest.json()["data_type"] == "STATION_OBSERVED"

        # 5. Field climate summary combines polygon centroid, crop stage, indicators & station count
        summary = client.get(f"/api/v1/climate/fields/{field_id}/summary", headers=h_farmer_a)
        assert summary.status_code == 200, summary.text
        sb = summary.json()
        assert sb["coordinate_source"] == "field_boundary_centroid"
        assert sb["active_growth_stage"]["stage_code"] == "VEGETATIVE"
        assert sb["station_observations_count"] == 1

        # 6. Provider outage on cold cache -> honest 503 (never fabricated)
        provider.fail = True
        outage_503 = client.get(
            "/api/v1/climate/forecast",
            headers=h_farmer_a,
            params={"lat": 5.5, "lon": 7.0, "days": 3},
        )
        assert outage_503.status_code == 503

        # 7. Provider outage with force_refresh on cached field -> honest stale fallback
        stale = client.get(
            "/api/v1/climate/forecast",
            headers=h_farmer_a,
            params={"field_id": field_id, "force_refresh": True},
        )
        assert stale.status_code == 200
        assert stale.json()["metadata"]["is_stale"] is True
        assert stale.json()["metadata"]["fallback_used"] is True

        # 8. Cross-tenant IDOR: Org B admin receives 404 across all field-scoped climate routes
        assert (
            client.get(
                "/api/v1/climate/forecast", headers=h_admin_b, params={"field_id": field_id}
            ).status_code
            == 404
        )
        assert (
            client.get(
                "/api/v1/climate/history",
                headers=h_admin_b,
                params={
                    "field_id": field_id,
                    "start_date": (today - timedelta(days=5)).isoformat(),
                    "end_date": (today - timedelta(days=1)).isoformat(),
                },
            ).status_code
            == 404
        )
        assert (
            client.get(f"/api/v1/climate/fields/{field_id}/summary", headers=h_admin_b).status_code
            == 404
        )
        assert (
            client.post(
                "/api/v1/climate/observations/ingest",
                headers=h_admin_b,
                json={"field_id": field_id, "observed_at": datetime.now(UTC).isoformat()},
            ).status_code
            == 404
        )

    with Session(migrated_engine) as db:
        actions = set(db.scalars(sa.select(AuditLog.action)).all())
        assert "climate.observations.ingest" in actions
        station_rows = db.scalars(
            sa.select(WeatherObservation).where(WeatherObservation.data_type == "STATION_OBSERVED")
        ).all()
        assert len(station_rows) == 1
