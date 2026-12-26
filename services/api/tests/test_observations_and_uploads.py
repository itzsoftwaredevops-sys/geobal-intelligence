"""Tests for observations, Idempotency-Key replay, EXIF strip, upload attacks, and NOT_TRAINED."""

from __future__ import annotations

import io
from pathlib import Path

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.models import CropImage, InferenceRecord
from app.db.seed import seed_reference_data
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_jpeg_with_exif() -> bytes:
    img = Image.new("RGB", (64, 64), color=(34, 139, 34))
    exif = Image.Exif()
    exif[271] = "TestCameraMaker"  # Make
    exif[272] = "SensitiveDeviceModel"  # Model
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _make_png() -> bytes:
    img = Image.new("RGB", (64, 64), color=(69, 165, 107))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _setup_org_and_field(client: TestClient, email: str, slug: str) -> tuple[dict[str, str], str]:
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": "Scout"},
    )
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
    ver = client.post(
        "/api/v1/auth/mfa/verify",
        headers=headers,
        json={"totp_code": pyotp.TOTP(secret).now()},
    )
    headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    org_id = client.post(
        "/api/v1/organizations/",
        headers=headers,
        json={"name": slug, "slug": slug, "country_code": "NG"},
    ).json()["id"]
    farm_id = client.post(
        "/api/v1/farms/",
        headers=headers,
        json={
            "organization_id": org_id,
            "name": f"Farm {slug}",
            "country_code": "NG",
            "admin_region": "Kano",
        },
    ).json()["id"]
    field_id = client.post(
        "/api/v1/fields/",
        headers=headers,
        json={"farm_id": farm_id, "name": "Plot 1"},
    ).json()["id"]
    return headers, field_id


def test_observations_idempotency_secure_upload_exif_strip_and_not_trained(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    storage = LocalFilesystemStorageAdapter(tmp_path / "media")
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
        inference_admission_backend="memory",
        inference_rate_limit_user_max=10,
        inference_rate_limit_user_window_seconds=60,
        inference_rate_limit_tenant_max=20,
        inference_rate_limit_tenant_window_seconds=60,
        max_upload_bytes=16384,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
    )

    with TestClient(app) as client:
        ha, field_id = _setup_org_and_field(client, "obs-a@example.com", "obs-coop-a")
        hb, _field_b = _setup_org_and_field(client, "obs-b@example.com", "obs-coop-b")

        # Offline queue Idempotency-Key deduplication
        idem_headers = {**ha, "Idempotency-Key": "offline-key-abc-001"}
        o1 = client.post(
            "/api/v1/crop-health/observations",
            headers=idem_headers,
            json={
                "field_id": field_id,
                "notes": "Yellowing lower leaf",
                "sync_source": "OFFLINE_QUEUE",
            },
        )
        assert o1.status_code == 201, o1.text
        obs_id = o1.json()["id"]

        o2 = client.post(
            "/api/v1/crop-health/observations",
            headers=idem_headers,
            json={
                "field_id": field_id,
                "notes": "Yellowing lower leaf",
                "sync_source": "OFFLINE_QUEUE",
            },
        )
        assert o2.status_code == 200
        assert o2.json()["id"] == obs_id

        # Same Idempotency-Key with different payload MUST return 409 Conflict
        o_conflict = client.post(
            "/api/v1/crop-health/observations",
            headers=idem_headers,
            json={"field_id": field_id, "notes": "Conflicting payload"},
        )
        assert o_conflict.status_code == 409

        # Upload JPEG containing EXIF metadata -> verify stored bytes have ZERO EXIF
        raw_jpeg = _make_jpeg_with_exif()
        with Image.open(io.BytesIO(raw_jpeg)) as before_img:
            assert len(before_img.getexif()) >= 2

        up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("leaf.jpg", raw_jpeg, "image/jpeg")},
        )
        assert up.status_code == 201, up.text
        img_id = up.json()["id"]
        assert up.json()["mime_type"] == "image/jpeg"

        stored_row = db_session.scalar(sa.select(CropImage).where(CropImage.id == img_id))
        assert stored_row is not None
        assert "leaf.jpg" not in stored_row.object_key  # random UUID key used
        sanitized_bytes = storage.get_bytes(stored_row.object_key)
        with Image.open(io.BytesIO(sanitized_bytes)) as after_img:
            assert len(after_img.getexif()) == 0
        assert b"SensitiveDeviceModel" not in sanitized_bytes

        # Valid PNG also accepted
        up_png = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up_png.status_code == 201

        # Spoofed SVG disguised as JPEG rejected (400)
        svg_attack = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("evil.jpg", b"<svg onload=alert(1)></svg>", "image/jpeg")},
        )
        assert svg_attack.status_code == 400

        # Empty upload rejected (400)
        empty_up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("empty.jpg", b"", "image/jpeg")},
        )
        assert empty_up.status_code == 400

        # Oversized upload rejected (413)
        big_up = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers=ha,
            files={"file": ("big.jpg", b"\xff\xd8\xff" + b"0" * 20000, "image/jpeg")},
        )
        assert big_up.status_code == 413

        # Presigned URL works for owner, returns 404 for cross-tenant Org B
        url_ok = client.get(
            f"/api/v1/crop-health/observations/{obs_id}/images/{img_id}/url", headers=ha
        )
        assert url_ok.status_code == 200
        assert url_ok.json()["expires_in_seconds"] <= 900
        assert (
            client.get(
                f"/api/v1/crop-health/observations/{obs_id}/images/{img_id}/url", headers=hb
            ).status_code
            == 404
        )
        assert (
            client.get(f"/api/v1/crop-health/observations/{obs_id}", headers=hb).status_code
            == 404
        )

        # Analyze returns honest NOT_TRAINED and persists InferenceRecord
        an = client.post(f"/api/v1/crop-health/observations/{obs_id}/analyze", headers=ha)
        assert an.status_code == 200
        an_body = an.json()
        assert an_body["status"] == "NOT_TRAINED"
        assert an_body["confidence"] is None
        assert an_body["predicted_label"] is None
        rec = db_session.scalar(
            sa.select(InferenceRecord).where(InferenceRecord.id == an_body["inference_record_id"])
        )
        assert rec is not None
        assert rec.status == "NOT_TRAINED"


def test_tiff_uploads_blocked_before_pillow_in_api_and_cropvision() -> None:
    import pytest
    from app.services.media import sanitize_uploaded_image
    from fastapi import HTTPException
    from ml.inference.quality import assess_image_quality

    buf_tiff = io.BytesIO()
    Image.new("I", (64, 64), color=-2147483648).save(buf_tiff, format="TIFF")
    real_tiff = buf_tiff.getvalue()
    le_tiff_magic = b"II*\x00\x08\x00\x00\x00" + b"\x00" * 64
    be_tiff_magic = b"MM\x00*\x00\x00\x00\x08" + b"\x00" * 64

    for payload in (real_tiff, le_tiff_magic, be_tiff_magic):
        with pytest.raises(HTTPException) as exc_info:
            sanitize_uploaded_image(payload, max_bytes=1024 * 1024)
        assert exc_info.value.status_code == 400

        quality = assess_image_quality(payload)
        assert quality.quality_status == "POOR_QUALITY_RECAPTURE"
        assert "UNSUPPORTED_IMAGE_FORMAT" in quality.issues

    # Ensure valid JPEG, PNG, and WEBP still pass both API sanitizer and quality assessor.
    for fmt, mime in (("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")):
        buf = io.BytesIO()
        Image.new("RGB", (200, 200), color=(45, 140, 80)).save(buf, format=fmt)
        sanitized = sanitize_uploaded_image(buf.getvalue(), max_bytes=1024 * 1024)
        assert sanitized.mime_type == mime
        quality = assess_image_quality(sanitized.content)
        assert "UNSUPPORTED_IMAGE_FORMAT" not in quality.issues


def test_no_pil_imagemath_usage_in_repository() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    offenders: list[str] = []
    for base in ("services", "ml"):
        for py_file in (repo_root / base).rglob("*.py"):
            if any(part in {".venv", "__pycache__", "tests"} for part in py_file.parts):
                continue
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            if "ImageMath" in text:
                offenders.append(str(py_file.relative_to(repo_root)))
    assert offenders == [], f"Prohibited PIL.ImageMath usage detected: {offenders}"
