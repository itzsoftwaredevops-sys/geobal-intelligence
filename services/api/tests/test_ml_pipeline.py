"""Tests for anti-leakage splits, metrics, confidence gating, quality checks, and inference."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from ml.datasets.splitting import SampleRecord, build_grouped_splits
from ml.evaluation.metrics import (
    apply_confidence_policy,
    compute_classification_metrics,
    validate_promotion_gate,
)
from ml.inference.engine import (
    HttpInferenceClient,
    NotTrainedInferenceBackend,
    OnnxRuntimeInferenceBackend,
)
from ml.inference.quality import assess_image_quality
from ml.training.train_cropvision import (
    TrainingConfig,
    TrainingDependencyError,
    TrainingGateError,
    train_and_export_onnx,
)
from PIL import Image, ImageDraw


def _make_textured_jpeg(size: tuple[int, int] = (256, 256)) -> bytes:
    img = Image.new("RGB", size, color=(60, 120, 60))
    draw = ImageDraw.Draw(img)
    for x in range(0, size[0], 12):
        draw.line([(x, 0), (x, size[1])], fill=(210, 230, 190), width=2)
    for y in range(0, size[1], 12):
        draw.line([(0, y), (size[0], y)], fill=(25, 55, 25), width=2)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _make_solid_jpeg(rgb: tuple[int, int, int], size: tuple[int, int] = (200, 200)) -> bytes:
    img = Image.new("RGB", size, color=rgb)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def test_grouped_splits_prevent_leakage_and_reject_random_or_simulated() -> None:
    records = [
        SampleRecord(
            sample_id=f"s-{g}-{i}",
            label="healthy" if g % 2 == 0 else "blight",
            group_id=f"farm-{g}",
        )
        for g in range(10)
        for i in range(3)
    ]
    manifest = build_grouped_splits(records, "FARM_GROUPED", seed=7)
    manifest.assert_zero_leakage()
    assert len(manifest.train) + len(manifest.val) + len(manifest.independent_test) == 30
    assert len(manifest.manifest_hash_sha256) == 64

    # Deterministic repeatability
    manifest_2 = build_grouped_splits(records, "FARM_GROUPED", seed=7)
    assert manifest.manifest_hash_sha256 == manifest_2.manifest_hash_sha256

    # Rejects RANDOM
    with pytest.raises(ValueError, match="prohibited"):
        build_grouped_splits(records, "RANDOM")

    # Rejects simulated records
    with pytest.raises(ValueError, match="Simulated"):
        build_grouped_splits(
            records
            + [
                SampleRecord(
                    sample_id="sim-1",
                    label="healthy",
                    group_id="farm-99",
                    is_simulated=True,
                )
            ],
            "FARM_GROUPED",
        )


def test_evaluation_metrics_calibration_and_confidence_policy() -> None:
    labels = ["healthy", "blight"]
    y_true = ["healthy", "healthy", "blight", "blight"]
    y_pred = ["healthy", "blight", "blight", "blight"]
    y_probs = [[0.9, 0.1], [0.4, 0.6], [0.2, 0.8], [0.1, 0.9]]

    report = compute_classification_metrics(y_true, y_pred, labels, y_probs=y_probs)
    assert report.accuracy == 0.75
    assert report.sample_count == 4
    assert report.confusion_matrix == [[1, 1], [0, 2]]
    assert report.per_class["blight"].recall == 1.0
    assert report.ece_calibration is not None and 0.0 <= report.ece_calibration <= 1.0
    assert report.brier_score is not None and 0.0 <= report.brier_score <= 1.0

    confident = apply_confidence_policy([0.92, 0.08], labels)
    assert confident.status == "PREDICTED"
    assert confident.predicted_label == "healthy"
    assert confident.uncertainty_flags == []

    uncertain = apply_confidence_policy([0.52, 0.48], labels)
    assert uncertain.status == "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    assert "LOW_CONFIDENCE" in uncertain.uncertainty_flags
    assert "HIGH_ENTROPY_OOD" in uncertain.uncertainty_flags


def test_promotion_gate_enforces_scientific_evidence() -> None:
    assert validate_promotion_gate(
        "EXPERIMENT",
        "CANDIDATE",
        artifact_uri=None,
        onnx_sha256=None,
        eval_types_present=set(),
        agronomist_signoff=False,
    )
    assert (
        validate_promotion_gate(
            "EXPERIMENT",
            "CANDIDATE",
            artifact_uri="s3://bucket/m.onnx",
            onnx_sha256="a" * 64,
            eval_types_present=set(),
            agronomist_signoff=False,
        )
        == []
    )
    assert validate_promotion_gate(
        "CANDIDATE",
        "STAGING",
        artifact_uri="s3://bucket/m.onnx",
        onnx_sha256="a" * 64,
        eval_types_present=set(),
        agronomist_signoff=False,
    )
    assert validate_promotion_gate(
        "STAGING",
        "PRODUCTION",
        artifact_uri="s3://bucket/m.onnx",
        onnx_sha256="a" * 64,
        eval_types_present={"INDEPENDENT_TEST"},
        agronomist_signoff=False,
    )
    assert (
        validate_promotion_gate(
            "STAGING",
            "PRODUCTION",
            artifact_uri="s3://bucket/m.onnx",
            onnx_sha256="a" * 64,
            eval_types_present={"INDEPENDENT_TEST", "EXTERNAL_OOD"},
            agronomist_signoff=True,
        )
        == []
    )


def test_image_quality_gate_detects_sharp_dark_glare_and_blurry() -> None:
    sharp = assess_image_quality(_make_textured_jpeg())
    assert sharp.quality_status == "PASSED"
    assert sharp.issues == []

    dark = assess_image_quality(_make_solid_jpeg((10, 10, 10)))
    assert dark.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "TOO_DARK" in dark.issues
    assert "BLURRY_MOTION_OR_FOCUS" in dark.issues

    glare = assess_image_quality(_make_solid_jpeg((250, 250, 250)))
    assert glare.quality_status == "POOR_QUALITY_RECAPTURE"
    assert "OVEREXPOSED_GLARE" in glare.issues


def test_inference_backends_and_cropvision_microservice(tmp_path: Path) -> None:
    img_bytes = _make_textured_jpeg()
    nt = NotTrainedInferenceBackend().predict(img_bytes, crop_code="maize")
    assert nt.status == "NOT_TRAINED"
    assert nt.predicted_label is None
    assert nt.quality is not None and nt.quality.quality_status == "PASSED"

    fake_artifact = tmp_path / "model.onnx"
    fake_artifact.write_bytes(b"corrupted-bytes")
    onnx_bad = OnnxRuntimeInferenceBackend(fake_artifact, "0" * 64, "cv-1", ["healthy"]).predict(
        img_bytes
    )
    assert onnx_bad.status == "MODEL_UNAVAILABLE"

    http_down = HttpInferenceClient("http://127.0.0.1:1", timeout_seconds=0.3).predict(img_bytes)
    assert http_down.status == "MODEL_UNAVAILABLE"

    # Standalone CropVision microservice contract (isolated load avoids colliding with API app)
    import importlib.util

    cv_main_path = Path(__file__).resolve().parents[2] / "cropvision" / "app" / "main.py"
    spec = importlib.util.spec_from_file_location("geobal_cropvision_main", cv_main_path)
    assert spec is not None and spec.loader is not None
    cv_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cv_module)
    create_cropvision_app = cv_module.create_cropvision_app

    cv_app = create_cropvision_app(backend=NotTrainedInferenceBackend())
    with TestClient(cv_app) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["model_loaded"] is False
        assert ready.json()["default_status"] == "NOT_TRAINED"

        res = client.post(
            "/v1/infer",
            data={"crop_code": "rice"},
            files={"file": ("leaf.jpg", img_bytes, "image/jpeg")},
        )
        assert res.status_code == 200
        assert res.json()["status"] == "NOT_TRAINED"
        assert res.json()["quality_status"] == "PASSED"


def test_training_preflight_blocks_unverified_license() -> None:
    records = [
        SampleRecord(sample_id=f"s-{g}", label="healthy", group_id=f"g-{g}") for g in range(6)
    ]
    manifest = build_grouped_splits(records, "FARM_GROUPED")
    cfg = TrainingConfig(crop="maize", architecture="mobilenet_v3_small")

    with pytest.raises(TrainingGateError, match="license"):
        train_and_export_onnx(license_verified=False, split_manifest=manifest, config=cfg)

    with pytest.raises(TrainingDependencyError):
        train_and_export_onnx(license_verified=True, split_manifest=manifest, config=cfg)


def test_b8_imbalanced_weighted_f1_and_balanced_accuracy() -> None:
    """Synthetic fixture verifying weighted_f1 and balanced_accuracy expose minority failure."""
    labels = ["healthy", "common_blight", "rare_streak"]
    # 10 total: healthy 8/8 correct, common_blight 1/1 correct, rare_streak 0/1 (missed!)
    y_true = ["healthy"] * 8 + ["common_blight", "rare_streak"]
    y_pred = ["healthy"] * 8 + ["common_blight", "healthy"]

    report = compute_classification_metrics(y_true, y_pred, labels)
    # Accuracy looks high (0.90) while balanced accuracy drops to (1.0 + 1.0 + 0.0) / 3 = 0.6667.
    assert report.accuracy == 0.9
    assert report.per_class["rare_streak"].recall == 0.0
    assert report.per_class["healthy"].f1 == round(2 * (8 / 9) * 1.0 / ((8 / 9) + 1.0), 4)
    assert report.weighted_f1 == round(
        (report.per_class["healthy"].f1 * 8 + 1.0 * 1 + 0.0 * 1) / 10, 4
    )
    assert report.balanced_accuracy == 0.6667
    assert report.macro_f1 < report.weighted_f1


def test_b8_cross_group_exact_duplicate_sha256_leakage_rejected() -> None:
    """Synthetic fixture ensuring duplicate image hashes cannot leak across grouped splits."""
    distinct = [
        SampleRecord(
            sample_id=f"d-{g}",
            label="healthy" if g % 2 == 0 else "blight",
            group_id=f"farm-{g}",
            content_sha256=f"{g:064x}",
        )
        for g in range(6)
    ]
    manifest = build_grouped_splits(distinct, "FARM_GROUPED", seed=11)
    manifest.assert_zero_leakage()

    # Reuse an identical SHA-256 across two distinct group_ids that land in separate splits.
    dup_hash = "a" * 64
    train_id = manifest.train[0].group_id
    test_id = manifest.independent_test[0].group_id
    leaking = [
        SampleRecord(
            sample_id=r.sample_id,
            label=r.label,
            group_id=r.group_id,
            content_sha256=dup_hash if r.group_id in {train_id, test_id} else r.content_sha256,
        )
        for r in distinct
    ]
    with pytest.raises(ValueError, match="Duplicate content hash leakage"):
        build_grouped_splits(leaking, "FARM_GROUPED", seed=11)


def test_http_inference_client_sanitizes_transport_errors_and_logs(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TEST-IMG-06A/06B: transport exceptions and logs never leak URL, host, or creds."""
    import logging

    import httpx

    transport_exc_msg = (
        "Connection refused to "
        "https://user:supersecret_tok_99@internal-cv.corp.local:8443/v1/infer?api_key=leakme123"
    )

    def _boom(*_args: object, **_kwargs: object) -> object:
        raise httpx.ConnectError(transport_exc_msg)

    monkeypatch.setattr(httpx.Client, "post", _boom)
    caplog.set_level(logging.DEBUG, logger="geobal.inference")

    out = HttpInferenceClient("https://cv.example.test", timeout_seconds=1.5).predict(
        _make_textured_jpeg(), crop_code="maize"
    )
    assert out.status == "MODEL_UNAVAILABLE"
    assert out.model_version == "none"
    assert out.message == "CropVision service unreachable."
    assert "INFERENCE_SERVICE_UNREACHABLE" in out.uncertainty_flags

    markers = ("internal-cv.corp.local", "8443", "supersecret_tok_99", "leakme123", "https://")
    for marker in markers:
        assert marker not in out.message
        assert marker not in caplog.text
        for rec in caplog.records:
            assert marker not in rec.getMessage()


def test_http_inference_client_multipart_mime_bytes_rejection_and_compat(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TEST-MIME-01..05 & TEST-COMPAT-01/03: accurate MIME, exact bytes, no send on reject."""
    from unittest.mock import MagicMock, patch

    import httpx

    captured: list[dict[str, object]] = []

    class _FakeClient:
        def __init__(self, *, timeout: float) -> None:
            self.timeout = timeout

        def __enter__(self) -> _FakeClient:
            return self

        def __exit__(self, *_exc: object) -> bool:
            return False

        def post(
            self,
            url: str,
            *,
            data: dict[str, str],
            files: dict[str, tuple[str, bytes, str]] | None,
        ) -> httpx.Response:
            captured.append({"url": url, "timeout": self.timeout, "data": data, "files": files})
            return httpx.Response(
                200,
                json={
                    "status": "NOT_TRAINED",
                    "model_version": "none",
                    "uncertainty_flags": ["MODEL_NOT_TRAINED"],
                    "message": "No model promoted.",
                },
            )

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    client = HttpInferenceClient("https://cv.example.test/", timeout_seconds=4.25)

    def _make_textured_bytes(fmt: str) -> bytes:
        img = Image.new("RGB", (200, 200), color=(55, 115, 55))
        draw = ImageDraw.Draw(img)
        for x in range(0, 200, 10):
            draw.line([(x, 0), (x, 200)], fill=(210, 230, 185), width=2)
        buf = io.BytesIO()
        img.save(buf, format=fmt)
        return buf.getvalue()

    expected_meta = (
        ("JPEG", "image.jpg", "image/jpeg"),
        ("PNG", "image.png", "image/png"),
        ("WEBP", "image.webp", "image/webp"),
    )
    for fmt, exp_name, exp_mime in expected_meta:
        raw = _make_textured_bytes(fmt)
        out = client.predict(raw, crop_code="maize")
        assert out.status == "NOT_TRAINED"
        assert out.model_version == "none"
        call = captured[-1]
        assert call["url"] == "https://cv.example.test/v1/infer"
        assert call["timeout"] == 4.25
        assert call["data"] == {"crop_code": "maize"}
        files = call["files"]
        assert isinstance(files, dict)
        sent_name, sent_bytes, sent_mime = files["file"]
        assert sent_name == exp_name
        assert sent_mime == exp_mime
        assert sent_bytes == raw

    # TEST-MIME-05: rejected inputs never invoke outbound HTTP client
    sent_before = len(captured)
    tiff_buf = io.BytesIO()
    Image.new("I", (64, 64), color=0).save(tiff_buf, format="TIFF")
    for bad in (b"", tiff_buf.getvalue(), b"\xff\xd8\xff\xe0truncated"):
        rejected = client.predict(bad, crop_code="maize")
        assert rejected.status == "MODEL_UNAVAILABLE"
        assert rejected.quality is not None
        assert rejected.quality.quality_status == "POOR_QUALITY_RECAPTURE"
        assert "IMAGE_VALIDATION_REJECTED" in rejected.uncertainty_flags

    oversized_meta = MagicMock()
    oversized_meta.format = "PNG"
    oversized_meta.size = (9000, 64)
    oversized_meta.__enter__.return_value = oversized_meta
    oversized_meta.__exit__.return_value = False
    with patch("ml.inference.quality.Image.open", return_value=oversized_meta):
        rej_big = client.predict(_make_textured_bytes("PNG"), crop_code="maize")
    assert rej_big.status == "MODEL_UNAVAILABLE"
    assert rej_big.quality is not None
    assert rej_big.quality.issues == ["IMAGE_TOO_LARGE"]
    assert len(captured) == sent_before
