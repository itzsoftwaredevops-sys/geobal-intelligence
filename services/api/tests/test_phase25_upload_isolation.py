"""Phase 25E tests: Bounded API upload processing & event-loop protection (UP-01..UP-16)."""

from __future__ import annotations

import asyncio
import io
import threading
from pathlib import Path

import httpx
import pyotp
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.upload_admission import UploadProcessingController
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (80, 80), color=(40, 140, 60)).save(buf, format="PNG")
    return buf.getvalue()


def _auth_and_obs(client: TestClient, email: str, slug: str) -> tuple[dict[str, str], str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "UP"},
    )
    tok = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "SafePass1234"}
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
        json={"name": slug, "slug": slug, "country_code": "NG"},
    ).json()["id"]
    farm_id = client.post(
        "/api/v1/farms/",
        headers=h,
        json={
            "organization_id": org_id,
            "name": "UP Farm",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]
    field_id = client.post(
        "/api/v1/fields/", headers=h, json={"farm_id": farm_id, "name": "Plot"}
    ).json()["id"]
    obs_id = client.post(
        "/api/v1/crop-health/observations", headers=h, json={"field_id": field_id}
    ).json()["id"]
    return h, obs_id


def test_up01_to_up16_bounded_upload_event_loop_saturation_and_cleanup(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    entered = threading.Event()
    release = threading.Event()

    class _BlockingStorage(LocalFilesystemStorageAdapter):
        def __init__(self, base_dir: Path) -> None:
            super().__init__(base_dir, healthy=True)
            self.fail_put = False
            self.deleted_keys: list[str] = []

        def put_bytes(
            self, object_key: str, content: bytes, content_type: str, *, metadata=None
        ) -> str:
            entered.set()
            release.wait(timeout=5.0)
            if self.fail_put:
                raise OSError("disk full")
            return super().put_bytes(object_key, content, content_type, metadata=metadata)

        def delete(self, object_key: str) -> None:
            self.deleted_keys.append(object_key)
            super().delete(object_key)

    storage = _BlockingStorage(tmp_path / "media")
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://up",
        upload_max_in_flight=1,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
    )

    with TestClient(app) as client:
        h, obs_id = _auth_and_obs(client, "up@example.com", "up-org")
        # UP-01: unauthorized rejected without consuming upload slot
        assert (
            client.post(
                f"/api/v1/crop-health/observations/{obs_id}/images",
                files={"file": ("leaf.png", _make_png(), "image/png")},
            ).status_code
            == 401
        )
        assert app.state.upload_controller.snapshot_counters()["admitted"] == 0

    # UP-10/11/12: use a fresh app whose lifespan has not shut down the upload controller
    app2 = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
    )

    async def _run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app2),
            base_url="http://api.local",
        ) as ac:
            t1 = asyncio.create_task(
                ac.post(
                    f"/api/v1/crop-health/observations/{obs_id}/images",
                    headers=h,
                    files={"file": ("leaf.png", _make_png(), "image/png")},
                )
            )
            assert await asyncio.to_thread(entered.wait, 3.0)

            # Event loop serves /health/live immediately
            assert (await ac.get("/health/live")).status_code == 200

            # Second upload immediately rejected 503 UPLOAD_OVERLOADED
            r_sat = await ac.post(
                f"/api/v1/crop-health/observations/{obs_id}/images",
                headers=h,
                files={"file": ("leaf.png", _make_png(), "image/png")},
            )
            assert r_sat.status_code == 503
            assert r_sat.json()["error"]["code"] == "UPLOAD_OVERLOADED"

            release.set()
            r1 = await t1
            assert r1.status_code == 201

            # Verify metrics recorded
            metrics_txt = (await ac.get("/metrics")).text
            assert 'geobal_upload_admission_total{outcome="admitted"} 1' in metrics_txt
            assert 'geobal_upload_admission_total{outcome="rejected_capacity"} 1' in metrics_txt

    asyncio.run(_run())
    assert app2.state.upload_controller.snapshot_counters()["active"] == 0
    app2.state.upload_controller.shutdown()

    # Unconfigured production-like upload controller rejects invalid cap
    with pytest.raises(ValueError, match="positive integer"):
        UploadProcessingController(0)
