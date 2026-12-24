"""Phase 22 Track B3: Targeted Pillow security containment & ingestion regression tests."""

from __future__ import annotations

import io
import warnings
from pathlib import Path
from unittest.mock import MagicMock, patch

import pyotp
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.media import sanitize_uploaded_image
from fastapi import HTTPException
from fastapi.testclient import TestClient
from ml.inference.quality import assess_image_quality
from PIL import Image
from services.cropvision.app.main import create_cropvision_app
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[3]


def _make_img_bytes(fmt: str, size: tuple[int, int] = (64, 64), mode: str = "RGB") -> bytes:
    buf = io.BytesIO()
    color: int | tuple[int, int, int] = (40, 120, 60) if mode == "RGB" else 0
    Image.new(mode, size, color=color).save(buf, format=fmt)
    return buf.getvalue()


def test_reject_unsupported_formats_and_malformed_payloads() -> None:
    unsupported = [
        _make_img_bytes("GIF"),
        _make_img_bytes("BMP"),
        _make_img_bytes("TIFF", mode="I"),
        b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>",
        b"not-an-image-at-all",
        # Truncated/malformed JPEG, PNG, and WEBP magic headers
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00truncated",
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRbroken",
        b"RIFF\x20\x00\x00\x00WEBPtruncated",
    ]
    for payload in unsupported:
        with pytest.raises(HTTPException) as exc_info:
            sanitize_uploaded_image(payload, max_bytes=1024 * 1024)
        assert exc_info.value.status_code == 400
        detail = str(exc_info.value.detail)
        assert "/" not in detail and "\\" not in detail and "Traceback" not in detail

        q = assess_image_quality(payload)
        assert q.quality_status == "POOR_QUALITY_RECAPTURE"
        assert set(q.issues) & {"UNSUPPORTED_IMAGE_FORMAT", "UNREADABLE_IMAGE"}


def test_reject_dimension_and_pixel_limit_violations() -> None:
    # Under-dimensioned (< 32px)
    tiny = _make_img_bytes("PNG", size=(16, 16))
    with pytest.raises(HTTPException) as exc_tiny:
        sanitize_uploaded_image(tiny, max_bytes=1024 * 1024)
    assert exc_tiny.value.status_code == 400
    assert "dimensions" in str(exc_tiny.value.detail).lower()

    # Over-dimensioned (> 8192px) mocked cleanly without allocating huge bitmap
    fake_img = MagicMock()
    fake_img.format = "PNG"
    fake_img.size = (9000, 64)
    fake_img.__enter__.return_value = fake_img
    fake_img.__exit__.return_value = False
    with (
        patch("app.services.media.Image.open", return_value=fake_img),
        pytest.raises(HTTPException) as exc_wide,
    ):
        sanitize_uploaded_image(_make_img_bytes("PNG"), max_bytes=1024 * 1024)
    assert exc_wide.value.status_code == 400

    # Excessive pixel count (> 25_000_000) in both API sanitizer and quality assessor
    fake_big = MagicMock()
    fake_big.format = "PNG"
    fake_big.size = (6000, 5000)
    fake_big.__enter__.return_value = fake_big
    fake_big.__exit__.return_value = False
    with (
        patch("app.services.media.Image.open", return_value=fake_big),
        pytest.raises(HTTPException) as exc_px,
    ):
        sanitize_uploaded_image(_make_img_bytes("PNG"), max_bytes=1024 * 1024)
    assert exc_px.value.status_code == 400
    assert "pixel" in str(exc_px.value.detail).lower()

    with patch("ml.inference.quality.Image.open", return_value=fake_big):
        q = assess_image_quality(_make_img_bytes("PNG"))
    assert q.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "IMAGE_TOO_LARGE" in q.issues


def test_reject_decompression_bomb_warning_and_error_and_format_mismatch() -> None:
    valid_png = _make_img_bytes("PNG")

    def _warn_open(_buf: object) -> object:
        warnings.warn("simulated bomb warning", Image.DecompressionBombWarning, stacklevel=1)
        return None

    with (
        patch("app.services.media.Image.open", side_effect=_warn_open),
        pytest.raises(HTTPException) as exc_warn,
    ):
        sanitize_uploaded_image(valid_png, max_bytes=1024 * 1024)
    assert exc_warn.value.status_code == 400
    assert str(exc_warn.value.detail) == "Image could not be safely decoded."

    with patch("ml.inference.quality.Image.open", side_effect=_warn_open):
        q_warn = assess_image_quality(valid_png)
    assert q_warn.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "UNREADABLE_IMAGE" in q_warn.issues

    with (
        patch("app.services.media.Image.open", side_effect=Image.DecompressionBombError("bomb")),
        pytest.raises(HTTPException) as exc_err,
    ):
        sanitize_uploaded_image(valid_png, max_bytes=1024 * 1024)
    assert exc_err.value.status_code == 400

    with patch("ml.inference.quality.Image.open", side_effect=Image.DecompressionBombError("bomb")):
        q_err = assess_image_quality(valid_png)
    assert q_err.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "UNREADABLE_IMAGE" in q_err.issues

    # Decoded format mismatch vs detected magic bytes
    fake_jpeg = MagicMock()
    fake_jpeg.format = "JPEG"
    fake_jpeg.size = (64, 64)
    fake_jpeg.__enter__.return_value = fake_jpeg
    fake_jpeg.__exit__.return_value = False
    with (
        patch("app.services.media.Image.open", return_value=fake_jpeg),
        pytest.raises(HTTPException) as exc_mismatch,
    ):
        sanitize_uploaded_image(valid_png, max_bytes=1024 * 1024)
    assert exc_mismatch.value.status_code == 400
    assert "header does not match" in str(exc_mismatch.value.detail).lower()


def test_cropvision_rejects_oversized_upload_with_413() -> None:
    cv_app = create_cropvision_app()
    oversized = b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 16)
    with TestClient(cv_app) as client:
        res = client.post(
            "/v1/infer",
            files={"file": ("huge.jpg", oversized, "image/jpeg")},
        )
    assert res.status_code == 413
    assert "maximum allowed size" in res.json()["detail"].lower()


def test_validation_rejects_before_storage_write_and_error_hides_secrets(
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
        max_upload_bytes=65536,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=InMemoryTaskQueue(),
    )
    with TestClient(app) as client:
        client.post(
            "/api/v1/auth/register",
            json={"email": "b3@example.com", "password": "SafePass1234", "full_name": "B3"},
        )
        tok = client.post(
            "/api/v1/auth/login", json={"email": "b3@example.com", "password": "SafePass1234"}
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        mfa_tok = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {mfa_tok}"}
        org_id = client.post(
            "/api/v1/organizations/",
            headers=headers,
            json={"name": "B3 Coop", "slug": "b3-coop", "country_code": "NG"},
        ).json()["id"]
        farm_id = client.post(
            "/api/v1/farms/",
            headers=headers,
            json={
                "organization_id": org_id,
                "name": "B3 Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_id = client.post(
            "/api/v1/fields/",
            headers=headers,
            json={"farm_id": farm_id, "name": "B3 Field"},
        ).json()["id"]
        obs_id = client.post(
            "/api/v1/crop-health/observations",
            headers=headers,
            json={"field_id": field_id, "notes": "check"},
        ).json()["id"]

        tiff_bytes = _make_img_bytes("TIFF", mode="I")
        with patch.object(storage, "put_bytes", wraps=storage.put_bytes) as put_spy:
            res = client.post(
                f"/api/v1/crop-health/observations/{obs_id}/images",
                headers=headers,
                files={"file": ("sneaky.jpg", tiff_bytes, "image/jpeg")},
            )
            assert res.status_code == 400
            put_spy.assert_not_called()
            body_text = res.text
            assert str(tmp_path) not in body_text
            assert "sneaky.jpg" not in body_text


def test_security_audit_detects_prohibited_imagemath_pattern(tmp_path: Path) -> None:
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import security_audit

    sample_dir = tmp_path / "services" / "fake"
    sample_dir.mkdir(parents=True)
    bad_file = sample_dir / "bad_math.py"
    sample_expr = f"from {'P' + 'IL'} import {'Image' + 'Math'}\n"
    bad_file.write_text(sample_expr, encoding="utf-8")

    _scanned, findings = security_audit.scan_repository(tmp_path)
    assert any("PY_PIL_IMAGEMATH" in f for f in findings)
