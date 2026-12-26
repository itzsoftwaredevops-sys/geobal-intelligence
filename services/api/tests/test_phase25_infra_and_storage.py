"""Phase 25A/25B/25G tests: config contracts, secret redaction, bounded streamed storage."""

from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pyotp
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import (
    LocalFilesystemStorageAdapter,
    S3ObjectStorageAdapter,
    validate_object_key,
)
from app.core.config import Settings
from app.db.models import CropImage
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from ml.inference.engine import InferenceOutput, NotTrainedInferenceBackend
from PIL import Image
from pydantic import SecretStr, ValidationError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

API_DIR = Path(__file__).resolve().parents[1]


def _make_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(30, 140, 60)).save(buf, format="PNG")
    return buf.getvalue()


def _prod_base(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "geobal_env": "production",
        "secret_key": "s" * 48,
        "database_url": "postgresql+psycopg://app_user:strong_synth_pw@db.internal:5432/geobal",
        "redis_url": "rediss://redis.internal:6379/0",
        "storage_backend": "s3",
        "s3_endpoint_url": "https://s3.internal.example.test",
        "s3_bucket": "geobal-synth-bucket",
        "s3_access_key_id": "synth_ak_1234567890",
        "s3_secret_access_key": "synth_sk_1234567890_secret",
        "inference_rate_limit_user_max": 5,
        "inference_rate_limit_user_window_seconds": 60,
        "inference_rate_limit_tenant_max": 20,
        "inference_rate_limit_tenant_window_seconds": 60,
    }
    data.update(overrides)
    return data


def test_cfg01_to_cfg12_infra_and_secret_contracts() -> None:
    # CFG-01..CFG-04
    dev = Settings(geobal_env="development", storage_backend="local", redis_url="memory://dev")
    assert dev.upload_max_in_flight is None
    demo = Settings(**_prod_base(geobal_env="demo", storage_backend="local"))
    assert demo.geobal_env == "demo"
    stg = Settings(**_prod_base(geobal_env="staging"))
    assert stg.is_production_like is True
    prod = Settings(**_prod_base())
    assert prod.storage_backend == "s3"

    # CFG-05/06 & SEC-25-01/02: missing/partial S3 creds, placeholder rejection
    with pytest.raises(ValidationError, match="both be set"):
        Settings(geobal_env="development", storage_backend="s3", s3_access_key_id="only_one")
    with pytest.raises(ValidationError, match="S3 credentials must be provided"):
        Settings(**_prod_base(s3_access_key_id="", s3_secret_access_key=""))
    with pytest.raises(ValidationError, match="placeholder"):
        Settings(**_prod_base(s3_access_key_id="minio_dev_only"))
    with pytest.raises(ValidationError, match="placeholder"):
        Settings(**_prod_base(database_url="postgresql+psycopg://u:dev_only_change_me@db/g"))

    # CFG-07..CFG-10: invalid bucket, endpoint, timeouts, upload concurrency
    for kw in (
        {"s3_bucket": "BAD..BUCKET"},
        {"s3_endpoint_url": "ftp://s3.example.test"},
        {"s3_endpoint_url": "http://insecure.example.test"},
        {"s3_verify_tls": False},
        {"s3_timeout_seconds": float("nan")},
        {"s3_timeout_seconds": 0.05},
        {"redis_socket_timeout_seconds": float("inf")},
        {"redis_socket_timeout_seconds": 31.0},
        {"upload_max_in_flight": 0},
        {"upload_max_in_flight": 65},
        {"upload_max_in_flight": True},
        {"inference_admission_backend": "memory"},
    ):
        with pytest.raises(ValidationError):
            Settings(**_prod_base(**kw))

    # CFG-11 & SEC-25-03: Secret redaction in repr(settings)
    canary = "SUPER_SECRET_CANARY_TOKEN_98765"
    secret_cfg = Settings(
        **_prod_base(
            secret_key=canary + ("x" * 20),
            s3_secret_access_key=canary,
            metrics_token=canary,
            cropvision_service_url="https://cv.internal.example.test",
            cropvision_service_token=SecretStr(canary),
        )
    )
    rendered = repr(secret_cfg)
    assert canary not in rendered
    assert "strong_synth_pw" not in rendered


def test_cfg13_to_cfg16_subprocess_env_and_standalone_alembic() -> None:
    script = (
        "import os, sys\n"
        "from importlib.abc import MetaPathFinder\n"
        "att = []\n"
        "class _BlockMl(MetaPathFinder):\n"
        "    def find_spec(self, fullname, path, target=None):\n"
        "        if fullname == 'ml' or fullname.startswith('ml.'):\n"
        "            att.append(fullname); raise ImportError(fullname)\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockMl())\n"
        "os.environ.update({\n"
        "    'GEOBAL_ENV': 'development', 'STORAGE_BACKEND': 'local',\n"
        "    'REDIS_URL': 'memory://env', 'UPLOAD_MAX_IN_FLIGHT': '3',\n"
        "    'S3_TIMEOUT_SECONDS': '4.5', 'REDIS_SOCKET_TIMEOUT_SECONDS': '2.5',\n"
        "})\n"
        "from app.core.config import Settings\n"
        "s = Settings(_env_file=None)\n"
        "assert s.upload_max_in_flight == 3\n"
        "assert s.s3_timeout_seconds == 4.5\n"
        "from alembic.config import Config\n"
        "from alembic.script import ScriptDirectory\n"
        "sd = ScriptDirectory.from_config(Config('alembic.ini'))\n"
        "assert sd.get_heads()\n"
        "assert att == []\n"
        "print('P25_CFG_STANDALONE_OK')\n"
    )
    env = {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP"}}
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script],
        cwd=str(API_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "P25_CFG_STANDALONE_OK" in proc.stdout


class _TrackingByteStream(httpx.SyncByteStream):
    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks
        self.closed = False
        self.chunks_yielded = 0

    def __iter__(self) -> Iterator[bytes]:
        for c in self._chunks:
            self.chunks_yielded += 1
            yield c

    def close(self) -> None:
        self.closed = True


def test_st01_to_st20_bounded_streamed_s3_and_local_retrieval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # ST-04: unsafe keys rejected
    for bad_key in ("../escape", "/leading", "a//b", "a\\b", "bad\x00key"):
        with pytest.raises(ValueError):
            validate_object_key(bad_key)

    # Local storage bounded & digest verification
    local = LocalFilesystemStorageAdapter(tmp_path / "local", max_object_bytes=1024)
    payload = b"valid-leaf-bytes"
    sha = hashlib.sha256(payload).hexdigest()
    local.put_bytes("orgs/a/img.png", payload, "image/png")
    assert local.get_bytes("orgs/a/img.png", expected_sha256=sha) == payload
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        local.get_bytes("orgs/a/img.png", expected_sha256="0" * 64)
    with pytest.raises(ValueError, match="maximum allowed size"):
        local.get_bytes("orgs/a/img.png", max_bytes=4)

    # S3 streaming scenarios via MockTransport
    s3 = S3ObjectStorageAdapter(
        endpoint_url="https://s3.example.test",
        region="auto",
        bucket="geobal-test-bucket",
        access_key_id="AK_TEST_CANARY",
        secret_access_key="SK_TEST_CANARY_SECRET",  # noqa: S106
        max_object_bytes=100_000,
    )
    real_client = httpx.Client

    def _mock_stream(stream_obj: _TrackingByteStream, headers: dict[str, str], status: int = 200):
        transport = httpx.MockTransport(
            lambda _req: httpx.Response(status, headers=headers, stream=stream_obj)
        )
        monkeypatch.setattr(
            "app.adapters.storage.httpx.Client",
            lambda *a, t=transport, **kw: real_client(*a, transport=t, **kw),
        )

    # ST-06: Declared oversized Content-Length rejected BEFORE iterating chunks & closed
    st_decl = _TrackingByteStream([b"x" * 65536, b"y" * 65536])
    _mock_stream(st_decl, {"content-length": "500000"})
    with pytest.raises(ValueError, match="maximum allowed size"):
        s3.get_bytes("orgs/a/big.png")
    assert st_decl.chunks_yielded == 0 and st_decl.closed is True

    # ST-07: Streamed oversized without Content-Length aborted mid-stream & closed
    st_over = _TrackingByteStream([b"a" * 65536, b"b" * 65536, b"c" * 65536])
    _mock_stream(st_over, {})
    with pytest.raises(ValueError, match="maximum allowed size"):
        s3.get_bytes("orgs/a/stream_big.png")
    assert st_over.chunks_yielded == 2 and st_over.closed is True

    # ST-08: Truncated body vs declared Content-Length rejected
    st_trunc = _TrackingByteStream([b"short"])
    _mock_stream(st_trunc, {"content-length": "500"})
    with pytest.raises(ValueError, match="truncated"):
        s3.get_bytes("orgs/a/trunc.png")
    assert st_trunc.closed is True

    # ST-09 / ST-10: Digest match and mismatch
    good_data = b"exact-bytes-ok"
    st_ok = _TrackingByteStream([good_data])
    _mock_stream(st_ok, {"content-length": str(len(good_data))})
    assert (
        s3.get_bytes("orgs/a/ok.png", expected_sha256=hashlib.sha256(good_data).hexdigest())
        == good_data
    )
    st_bad = _TrackingByteStream([good_data])
    _mock_stream(st_bad, {"content-length": str(len(good_data))})
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        s3.get_bytes("orgs/a/ok.png", expected_sha256="f" * 64)

    # ST-12/13/19: Timeout fails sanitized without leaking credentials
    def _timeout(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout SK_TEST_CANARY_SECRET")

    monkeypatch.setattr(
        "app.adapters.storage.httpx.Client",
        lambda *a, **kw: real_client(*a, transport=httpx.MockTransport(_timeout), **kw),
    )
    with pytest.raises(OSError) as exc_info:
        s3.get_bytes("orgs/a/timeout.png")
    assert "SK_TEST_CANARY_SECRET" not in str(exc_info.value)


def test_st11_st21_no_inference_after_storage_integrity_or_outage(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)

    class _SpyBackend(NotTrainedInferenceBackend):
        def __init__(self) -> None:
            self.calls = 0

        def predict(
            self, image_bytes: bytes | None, *, crop_code: str | None = None
        ) -> InferenceOutput:
            self.calls += 1
            return super().predict(image_bytes, crop_code=crop_code)

    storage = LocalFilesystemStorageAdapter(tmp_path / "media")
    spy_backend = _SpyBackend()
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://st",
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
        inference_backend=spy_backend,
    )
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "st@example.com", "password": "SafePass1234", "full_name": "ST"},
        )
        tok = client.post(
            "/api/v1/auth/login", json={"email": "st@example.com", "password": "SafePass1234"}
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
            json={"name": "st-org", "slug": "st-org", "country_code": "NG"},
        ).json()["id"]
        farm_id = client.post(
            "/api/v1/farms/",
            headers=h,
            json={
                "organization_id": org_id,
                "name": "ST Farm",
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
        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=h,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up.status_code == 201
        img_id = up.json()["id"]

        # Corrupt stored blob behind API's back -> MUST return 503 STORAGE_INTEGRITY_ERROR
        from uuid import UUID

        img_row = db_session.get(CropImage, UUID(img_id))
        assert img_row is not None
        storage.put_bytes(img_row.object_key, b"corrupted-tampered-bytes", "image/png")
        r_bad = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=h)
        assert r_bad.status_code == 503
        assert r_bad.json()["error"]["code"] == "STORAGE_INTEGRITY_ERROR"
        assert spy_backend.calls == 0

        # Delete stored blob -> MUST return 503 STORAGE_UNAVAILABLE without calling inference
        storage.delete(img_row.object_key)
        r_miss = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=h)
        assert r_miss.status_code == 503
        assert r_miss.json()["error"]["code"] == "STORAGE_UNAVAILABLE"
        assert spy_backend.calls == 0

        # Verify bounded metrics recorded
        m = client.get("/metrics").text
        assert (
            'geobal_storage_requests_total{operation="get_bytes",outcome="integrity_rejected"}'
            in m
        )
        assert 'geobal_storage_requests_total{operation="get_bytes",outcome="error"}' in m
