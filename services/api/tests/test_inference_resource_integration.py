"""Integrated end-to-end API <-> CropVision security & resource-protection tests (Phase 24)."""

from __future__ import annotations

import asyncio
import io
import logging
import threading
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pyotp
import pytest
import redis.exceptions
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter, RedisCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.models import InferenceRecord, Membership, Prediction, Role
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from ml.inference.engine import HttpInferenceClient, InferenceOutput, NotTrainedInferenceBackend
from PIL import Image
from services.cropvision.app.main import create_cropvision_app
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

_CV_URL = "https://cropvision.internal.example.test"
_CV_TOKEN = "cv-synth-integ-token-" + ("k" * 24)
_CV_BODY_LIMIT = 10 * 1024 * 1024 + 65536


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (80, 80), color=(40, 140, 70)).save(buf, format="PNG")
    return buf.getvalue()


class _AsgiBridgeTransport(httpx.BaseTransport):
    """Route sync httpx.Client calls directly into an in-process ASGI CropVision app."""

    def __init__(self, asgi_app: Any) -> None:
        self._asgi_app = asgi_app
        self.calls = 0

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.calls += 1

        async def _send() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self._asgi_app),
                base_url=_CV_URL,
            ) as async_client:
                async_resp = await async_client.request(
                    request.method,
                    str(request.url),
                    headers=request.headers,
                    content=request.read(),
                )
                return httpx.Response(
                    status_code=async_resp.status_code,
                    headers=dict(async_resp.headers),
                    content=async_resp.content,
                )

        return asyncio.run(_send())


class _SpyStorage(LocalFilesystemStorageAdapter):
    def __init__(self, base_dir: Path) -> None:
        super().__init__(base_dir, healthy=True)
        self.get_bytes_calls = 0

    def get_bytes(self, object_key: str, *, expected_sha256: str | None = None) -> bytes:
        self.get_bytes_calls += 1
        return super().get_bytes(object_key, expected_sha256=expected_sha256)


class _BlockingBackend(NotTrainedInferenceBackend):
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        self.entered.set()
        self.release.wait(timeout=5.0)
        return super().predict(image_bytes, crop_code=crop_code)


def _setup_tenant_obs(
    client: TestClient, email: str, slug: str
) -> tuple[dict[str, str], str, str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "Scout"},
    )
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    h = {"Authorization": f"Bearer {login.json()['access_token']}"}
    secret = client.post("/api/v1/auth/mfa/setup", headers=h).json()["secret"]
    ver = client.post(
        "/api/v1/auth/mfa/verify",
        headers=h,
        json={"totp_code": pyotp.TOTP(secret).now()},
    )
    h = {"Authorization": f"Bearer {ver.json()['access_token']}"}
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
            "name": f"Farm {slug}",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]
    field_id = client.post(
        "/api/v1/fields/",
        headers=h,
        json={"farm_id": farm_id, "name": "Plot 1"},
    ).json()["id"]
    obs_id = client.post(
        "/api/v1/crop-health/observations",
        headers=h,
        json={"field_id": field_id},
    ).json()["id"]
    up = client.post(
        f"/api/v1/crop-health/observations/{obs_id}/images",
        headers=h,
        files={"file": ("leaf.png", _make_png(), "image/png")},
    )
    assert up.status_code == 201
    return h, org_id, obs_id


def _add_member(
    client: TestClient, db_session: Session, org_id: str, email: str
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "Member"},
    )
    role_row = db_session.scalar(sa.select(Role).where(Role.name == "EXTENSION_OFFICER"))
    assert role_row is not None
    db_session.add(
        Membership(
            user_id=UUID(reg.json()["id"]),
            organization_id=UUID(org_id),
            role_id=role_row.id,
            status="ACTIVE",
        )
    )
    db_session.commit()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _patch_httpx_transport(
    monkeypatch: pytest.MonkeyPatch, bridge: _AsgiBridgeTransport
) -> None:
    real_client = httpx.Client

    def _patched_client(*args: Any, **kwargs: Any) -> httpx.Client:
        kwargs["transport"] = bridge
        return real_client(*args, **kwargs)

    monkeypatch.setattr("ml.inference.engine.httpx.Client", _patched_client)


def test_integrated_api_to_cropvision_happy_quota_and_overload_boundaries(
    tmp_path: Path,
    migrated_engine: Engine,
    temp_db_url: str,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    seed_reference_data(db_session)
    cv_backend = NotTrainedInferenceBackend()
    cv_app = create_cropvision_app(
        backend=cv_backend,
        service_token=_CV_TOKEN,
        max_in_flight=1,
        max_request_body_bytes=_CV_BODY_LIMIT,
    )
    bridge = _AsgiBridgeTransport(cv_app)
    _patch_httpx_transport(monkeypatch, bridge)

    storage = _SpyStorage(tmp_path / "storage")
    cache = InMemoryCacheAdapter(healthy=True)
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="memory://integ",
        inference_admission_backend="memory",
        inference_rate_limit_user_max=1,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=2,
        inference_rate_limit_tenant_window_seconds=60,
    )
    api_app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=cache,
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=HttpInferenceClient(_CV_URL, service_token=_CV_TOKEN),
    )

    caplog.set_level(logging.INFO)
    with TestClient(api_app) as client:
        h_a1, org_a, obs_a = _setup_tenant_obs(client, "int-a1@example.com", "int-org-a")
        h_a2 = _add_member(client, db_session, org_a, "int-a2@example.com")
        h_b, _org_b, _obs_b = _setup_tenant_obs(client, "int-b1@example.com", "int-org-b")

        # Unauthorized & cross-tenant rejected without touching storage or CropVision
        assert client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze").status_code == 401
        cross = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_b)
        assert cross.status_code == 404
        assert storage.get_bytes_calls == 0
        assert bridge.calls == 0

        # Admitted end-to-end API -> CropVision -> NOT_TRAINED persisted
        ok = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a1)
        assert ok.status_code == 200
        body = ok.json()
        assert body["status"] == "NOT_TRAINED"
        assert body["model_version"] == "none"
        assert storage.get_bytes_calls == 1
        assert bridge.calls == 1
        assert db_session.get(InferenceRecord, UUID(body["inference_record_id"])) is not None
        assert db_session.get(Prediction, UUID(body["prediction_id"])) is not None

        # User quota exhausted -> 429; storage & CropVision NOT called
        r_user_429 = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a1)
        assert r_user_429.status_code == 429
        assert r_user_429.json()["error"]["code"] == "RATE_LIMITED"
        assert int(r_user_429.headers["Retry-After"]) >= 1
        assert storage.get_bytes_calls == 1
        assert bridge.calls == 1

        # CropVision saturated via permit -> API returns honest MODEL_UNAVAILABLE + flag
        held_permit, _reason = cv_app.state.admission.try_acquire()
        assert held_permit is not None
        try:
            r_sat = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a2)
            assert r_sat.status_code == 200
            sat_body = r_sat.json()
            assert sat_body["status"] == "MODEL_UNAVAILABLE"
            assert "INFERENCE_OVERLOADED" in sat_body["uncertainty_flags"]
        finally:
            held_permit.release()

        # Tenant quota now exhausted for A2 (2 admitted across A1+A2)
        r_tenant_429 = client.post(
            f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a2
        )
        assert r_tenant_429.status_code == 429

        # Metrics remain low-cardinality and secrets never leak
        metrics = client.get("/metrics").text
        assert "geobal_inference_admission_total" in metrics
        assert org_a not in metrics
        assert obs_a not in metrics
        assert _CV_TOKEN not in metrics
        assert _CV_TOKEN not in caplog.text


def test_integrated_redis_outage_and_bad_service_auth_fail_closed(
    tmp_path: Path,
    migrated_engine: Engine,
    temp_db_url: str,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seed_reference_data(db_session)
    cv_app = create_cropvision_app(
        service_token=_CV_TOKEN,
        max_in_flight=1,
        max_request_body_bytes=_CV_BODY_LIMIT,
    )
    bridge = _AsgiBridgeTransport(cv_app)
    _patch_httpx_transport(monkeypatch, bridge)

    canary = "CANARY_INTEG_SECRET_555"

    class _FailOnQuotaRedis:
        def eval(self, _script: str, numkeys: int, *_args: Any) -> Any:
            if numkeys == 1:
                return 1
            raise redis.exceptions.ConnectionError(f"down {canary}")

        def close(self) -> None:
            return None

    adapter = RedisCacheAdapter.__new__(RedisCacheAdapter)
    adapter._client = _FailOnQuotaRedis()  # type: ignore[assignment]
    storage = _SpyStorage(tmp_path / "storage")
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        redis_url="redis://127.0.0.1:6379/0",
        inference_admission_backend="redis",
        inference_rate_limit_user_max=5,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=10,
        inference_rate_limit_tenant_window_seconds=60,
    )
    api_app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=adapter,
        storage=storage,
        queue=InMemoryTaskQueue(),
        inference_backend=HttpInferenceClient(
            _CV_URL, service_token="wrong-valid-length-" + ("w" * 24)
        ),
    )
    with TestClient(api_app) as client:
        h_a, _org_a, obs_a = _setup_tenant_obs(client, "int-r1@example.com", "int-org-r")
        r_out = client.post(f"/api/v1/crop-health/observations/{obs_a}/analyze", headers=h_a)
        assert r_out.status_code == 503
        assert r_out.json()["error"]["code"] == "ADMISSION_UNAVAILABLE"
        assert canary not in r_out.text
        assert storage.get_bytes_calls == 0
        assert bridge.calls == 0

    # Direct HttpInferenceClient with invalid token fails cleanly without leaking token
    bad_tok = "wrong-valid-length-" + ("w" * 24)
    bad_client = HttpInferenceClient(_CV_URL, service_token=bad_tok)
    out = bad_client.predict(_make_png(), crop_code="maize")
    assert out.status == "MODEL_UNAVAILABLE"
    assert "INFERENCE_HTTP_ERROR" in out.uncertainty_flags
    assert bad_tok not in out.message

    # Invalid image rejected before network send
    img_out = bad_client.predict(b"<svg></svg>", crop_code="maize")
    assert img_out.status == "MODEL_UNAVAILABLE"
    assert "IMAGE_VALIDATION_REJECTED" in img_out.uncertainty_flags
