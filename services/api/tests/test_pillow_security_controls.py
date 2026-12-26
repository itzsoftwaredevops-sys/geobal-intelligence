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
    synth_auth = "cv-synth-413-" + "a" * 24
    cv_app = create_cropvision_app(
        service_token=synth_auth,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    oversized = b"\xff\xd8\xff" + b"0" * (10 * 1024 * 1024 + 16)
    with TestClient(cv_app) as client:
        res = client.post(
            "/v1/infer",
            headers={"X-CropVision-Service-Token": synth_auth},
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


def test_quality_max_dimension_boundaries_and_pixel_limit() -> None:
    """TEST-IMG-01A/01B/02/03/07: MAX_DIM_PX=8192 and 25MP caps before convert()."""
    valid_png = _make_img_bytes("PNG")
    tiny_gray = Image.new("L", (64, 64), color=120)

    def _mock_meta(fmt: str | None, size: tuple[int, int]) -> MagicMock:
        mock = MagicMock()
        mock.format = fmt
        mock.size = size
        mock.convert.return_value = tiny_gray
        mock.__enter__.return_value = mock
        mock.__exit__.return_value = False
        return mock

    # TEST-IMG-01A: width exactly 8192, total pixels <= 25M
    meta_w_ok = _mock_meta("PNG", (8192, 3000))
    with patch("ml.inference.quality.Image.open", return_value=meta_w_ok):
        res_w_ok = assess_image_quality(valid_png)
    assert "IMAGE_TOO_LARGE" not in res_w_ok.issues
    meta_w_ok.convert.assert_called_once_with("L")

    # TEST-IMG-01B: height exactly 8192, total pixels <= 25M
    meta_h_ok = _mock_meta("PNG", (3000, 8192))
    with patch("ml.inference.quality.Image.open", return_value=meta_h_ok):
        res_h_ok = assess_image_quality(valid_png)
    assert "IMAGE_TOO_LARGE" not in res_h_ok.issues
    meta_h_ok.convert.assert_called_once_with("L")

    # TEST-IMG-02: width > 8192 rejected before convert()
    meta_w_bad = _mock_meta("PNG", (8193, 64))
    with patch("ml.inference.quality.Image.open", return_value=meta_w_bad):
        res_w_bad = assess_image_quality(valid_png)
    assert res_w_bad.quality_status == "POOR_QUALITY_RECAPTURE"
    assert res_w_bad.issues == ["IMAGE_TOO_LARGE"]
    meta_w_bad.convert.assert_not_called()

    # TEST-IMG-03: height > 8192 rejected before convert()
    meta_h_bad = _mock_meta("PNG", (64, 8193))
    with patch("ml.inference.quality.Image.open", return_value=meta_h_bad):
        res_h_bad = assess_image_quality(valid_png)
    assert res_h_bad.quality_status == "POOR_QUALITY_RECAPTURE"
    assert res_h_bad.issues == ["IMAGE_TOO_LARGE"]
    meta_h_bad.convert.assert_not_called()

    # TEST-IMG-07: both dims <= 8192, total pixels > 25M rejected before convert()
    meta_px_bad = _mock_meta("PNG", (5001, 5000))
    with patch("ml.inference.quality.Image.open", return_value=meta_px_bad):
        res_px_bad = assess_image_quality(valid_png)
    assert res_px_bad.quality_status == "POOR_QUALITY_RECAPTURE"
    assert res_px_bad.issues == ["IMAGE_TOO_LARGE"]
    meta_px_bad.convert.assert_not_called()


def test_quality_magic_byte_and_decoded_format_consistency_and_empty_input() -> None:
    """TEST-IMG-04A/04B/05A/05B/05C: format equality and pre-Pillow rejection."""
    valid_png = _make_img_bytes("PNG")

    def _mock_meta(fmt: str | None) -> MagicMock:
        mock = MagicMock()
        mock.format = fmt
        mock.size = (200, 200)
        mock.__enter__.return_value = mock
        mock.__exit__.return_value = False
        return mock

    # TEST-IMG-04A: allowed magic bytes (PNG) mismatch allowed decoded format (JPEG)
    mismatch = _mock_meta("JPEG")
    with patch("ml.inference.quality.Image.open", return_value=mismatch):
        res_mm = assess_image_quality(valid_png)
    assert res_mm.quality_status == "POOR_QUALITY_RECAPTURE"
    assert res_mm.issues == ["UNSUPPORTED_IMAGE_FORMAT"]
    mismatch.convert.assert_not_called()

    # TEST-IMG-04B: allowed magic bytes with missing or unsupported decoded format
    for bad_fmt in (None, "TIFF"):
        bad_meta = _mock_meta(bad_fmt)
        with patch("ml.inference.quality.Image.open", return_value=bad_meta):
            res_bad = assess_image_quality(valid_png)
        assert res_bad.quality_status == "POOR_QUALITY_RECAPTURE"
        assert res_bad.issues == ["UNSUPPORTED_IMAGE_FORMAT"]
        bad_meta.convert.assert_not_called()

    # TEST-IMG-05A & 05B: empty input and unsupported magic never call Image.open
    with patch("ml.inference.quality.Image.open") as open_spy:
        for payload in (
            b"",
            b"II*\x00\x08\x00\x00\x00",
            b"GIF89a\x01\x00\x01\x00",
            b"<svg></svg>",
            b"RIFF\x20\x00\x00\x00WAVEfmt ",
        ):
            res_pre = assess_image_quality(payload)
            assert res_pre.quality_status == "POOR_QUALITY_RECAPTURE"
            assert res_pre.issues == ["UNSUPPORTED_IMAGE_FORMAT"]
        open_spy.assert_not_called()

    # TEST-IMG-05C: truncated allowed headers rejected safely without unhandled exception
    for truncated in (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00cut",
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRcut",
        b"RIFF\x18\x00\x00\x00WEBPcut",
    ):
        res_trunc = assess_image_quality(truncated)
        assert res_trunc.quality_status == "POOR_QUALITY_RECAPTURE"
        assert res_trunc.issues == ["UNREADABLE_IMAGE"]


def test_quality_valid_formats_low_res_and_animated_compatibility() -> None:
    """TEST-IMG-08/09/11: valid JPEG/PNG/WebP, LOW_RESOLUTION, and animated compat."""
    from PIL import ImageDraw

    def _textured(size: tuple[int, int], rgb: tuple[int, int, int]) -> Image.Image:
        img = Image.new("RGB", size, color=rgb)
        draw = ImageDraw.Draw(img)
        for step in range(0, size[0], 10):
            draw.line([(step, 0), (step, size[1])], fill=(210, 230, 185), width=2)
        return img

    # TEST-IMG-08: valid synthetic textured JPEG, PNG, and WebP pass with expected shape
    for fmt in ("JPEG", "PNG", "WEBP"):
        buf = io.BytesIO()
        _textured((200, 200), (50, 110, 50)).save(buf, format=fmt)
        res = assess_image_quality(buf.getvalue())
        assert res.quality_status == "PASSED"
        assert res.issues == []
        assert 0.65 <= res.quality_score <= 1.0

    # TEST-IMG-09: small valid PNG preserves LOW_RESOLUTION semantics
    small = assess_image_quality(_make_img_bytes("PNG", size=(64, 64)))
    assert small.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "LOW_RESOLUTION" in small.issues

    # TEST-IMG-11: animated PNG (APNG) and animated WebP keep existing frame-0 behavior
    for fmt in ("PNG", "WEBP"):
        anim_buf = io.BytesIO()
        f1 = _textured((200, 200), (45, 115, 55))
        f2 = _textured((200, 200), (70, 130, 60))
        f1.save(anim_buf, format=fmt, save_all=True, append_images=[f2], duration=100, loop=0)
        res_anim = assess_image_quality(anim_buf.getvalue())
        assert "UNSUPPORTED_IMAGE_FORMAT" not in res_anim.issues
        assert "IMAGE_TOO_LARGE" not in res_anim.issues
        assert res_anim.quality_status == "PASSED"
