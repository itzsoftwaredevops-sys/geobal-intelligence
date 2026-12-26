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

    synth_cred = "cv-synth-smoke-" + ("m" * 24)
    http_down = HttpInferenceClient(
        "http://127.0.0.1:1",
        timeout_seconds=0.3,
        service_token=synth_cred,
        allow_loopback_http=True,
    ).predict(img_bytes)
    assert http_down.status == "MODEL_UNAVAILABLE"

    # Standalone CropVision microservice contract (isolated load avoids colliding with API app)
    import importlib.util

    cv_main_path = Path(__file__).resolve().parents[2] / "cropvision" / "app" / "main.py"
    spec = importlib.util.spec_from_file_location("geobal_cropvision_main", cv_main_path)
    assert spec is not None and spec.loader is not None
    cv_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cv_module)
    create_cropvision_app = cv_module.create_cropvision_app

    cv_app = create_cropvision_app(
        backend=NotTrainedInferenceBackend(),
        service_token=synth_cred,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(cv_app) as client:
        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json()["model_loaded"] is False
        assert ready.json()["default_status"] == "NOT_TRAINED"
        assert ready.json()["auth_configured"] is True

        res = client.post(
            "/v1/infer",
            headers={"X-CropVision-Service-Token": synth_cred},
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

    synth_cred = "cv-synth-err-" + ("r" * 24)
    out = HttpInferenceClient(
        "https://cv.example.test",
        timeout_seconds=1.5,
        service_token=synth_cred,
    ).predict(_make_textured_jpeg(), crop_code="maize")
    assert out.status == "MODEL_UNAVAILABLE"
    assert out.model_version == "none"
    assert out.message == "CropVision service unreachable."
    assert "INFERENCE_SERVICE_UNREACHABLE" in out.uncertainty_flags

    markers = (
        "internal-cv.corp.local",
        "8443",
        "supersecret_tok_99",
        "leakme123",
        "https://",
        synth_cred,
    )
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
        def __init__(
            self,
            *,
            timeout: float,
            follow_redirects: bool = True,
            trust_env: bool = True,
        ) -> None:
            self.timeout = timeout
            self.follow_redirects = follow_redirects
            self.trust_env = trust_env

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
            headers: dict[str, str] | None = None,
        ) -> httpx.Response:
            captured.append(
                {
                    "url": url,
                    "timeout": self.timeout,
                    "follow_redirects": self.follow_redirects,
                    "trust_env": self.trust_env,
                    "data": data,
                    "files": files,
                    "headers": headers or {},
                }
            )
            return httpx.Response(
                200,
                json={
                    "status": "NOT_TRAINED",
                    "model_version": "none",
                    "uncertainty_flags": ["MODEL_NOT_TRAINED"],
                    "message": "No model promoted.",
                },
            )

    synth_cred = "cv-synth-mime-" + ("n" * 24)
    monkeypatch.setattr(httpx, "Client", _FakeClient)
    client = HttpInferenceClient(
        "https://cv.example.test/",
        timeout_seconds=4.25,
        service_token=synth_cred,
    )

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
        assert call["follow_redirects"] is False
        assert call["trust_env"] is False
        assert call["headers"] == {"X-CropVision-Service-Token": synth_cred}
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


# ---------------------------------------------------------------------------
# Phase 24A.2.2: CropVision Service Authentication & Trust Boundary Tests
# ---------------------------------------------------------------------------


def _synth_cv_cred(label: str) -> str:
    """Explicitly synthetic opaque credential (>= 24 printable ASCII chars)."""
    return f"cv-synth-{label}-" + ("z" * 24)


def _make_asgi_scope(
    *,
    method: str = "POST",
    path: str = "/v1/infer",
    raw_path: bytes | None = None,
    headers: list[tuple[bytes, bytes]] | None = None,
    query_string: bytes = b"",
) -> dict[str, object]:
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": path,
        "raw_path": path.encode("ascii") if raw_path is None else raw_path,
        "query_string": query_string,
        "root_path": "",
        "headers": headers or [],
        "server": ("cropvision.internal.test", 443),
    }


def _invoke_asgi_sync(
    app: object,
    scope: dict[str, object],
    *,
    body_bytes: bytes = b"",
    fail_on_receive: bool = True,
) -> tuple[int, dict[str, str], bytes, int]:
    """Invoke ASGI app directly via asyncio.run without allocating huge bodies."""
    import asyncio
    from collections.abc import Awaitable, Callable
    from typing import Any, cast

    asgi_app = cast(Callable[[Any, Any, Any], Awaitable[None]], app)
    receive_calls = 0
    status_code = 0
    resp_headers: dict[str, str] = {}
    body_parts: list[bytes] = []

    async def _receive() -> dict[str, object]:
        nonlocal receive_calls
        receive_calls += 1
        if fail_on_receive:
            raise AssertionError("ASGI receive() must not be called on unauthorized request")
        return {"type": "http.request", "body": body_bytes, "more_body": False}

    async def _send(message: dict[str, object]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(str(message["status"]))
            raw_headers = cast(list[tuple[bytes, bytes]], message.get("headers", []))
            for k, v in raw_headers:
                resp_headers[k.decode("latin-1").lower()] = v.decode("latin-1")
        elif message["type"] == "http.response.body":
            chunk = message.get("body", b"")
            assert isinstance(chunk, (bytes, bytearray))
            body_parts.append(bytes(chunk))

    asyncio.run(asgi_app(scope, _receive, _send))
    return status_code, resp_headers, b"".join(body_parts), receive_calls


def test_cv_auth_t01_to_t13_header_and_channel_enforcement() -> None:
    """CV-AUTH-T01..T13: canonical header only; reject missing/bad/dup/alt channels."""
    from services.cropvision.app.main import create_cropvision_app

    hdr = "X-CropVision-Service-Token"
    active = _synth_cv_cred("active01")
    cv_app = create_cropvision_app(
        backend=NotTrainedInferenceBackend(),
        service_token=active,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    img = _make_textured_jpeg()

    with TestClient(cv_app) as client:
        # T01: missing header
        r01 = client.post("/v1/infer", files={"file": ("leaf.jpg", img, "image/jpeg")})
        assert r01.status_code == 401
        assert r01.headers["cache-control"] == "no-store"

        # T02: empty credential
        assert client.post("/v1/infer", headers={hdr: ""}).status_code == 401

        # T03: incorrect credential
        wrong = _synth_cv_cred("wrong01")
        assert client.post("/v1/infer", headers={hdr: wrong}).status_code == 401

        # T04: valid active credential accepted
        r04 = client.post(
            "/v1/infer",
            headers={hdr: active},
            data={"crop_code": "maize"},
            files={"file": ("leaf.jpg", img, "image/jpeg")},
        )
        assert r04.status_code == 200
        assert r04.json()["status"] == "NOT_TRAINED"

        # T05: malformed (comma / too short / padded)
        for bad in ("short", f" {active}", f"{active} ", f"{active},other"):
            assert client.post("/v1/infer", headers={hdr: bad}).status_code == 401

        # T06: whitespace-only
        assert client.post("/v1/infer", headers={hdr: " " * 30}).status_code == 401

        # T10: query-string credential rejected
        assert client.post(f"/v1/infer?token={active}&crop_code=maize").status_code == 401

        # T11: cookie credential rejected
        assert client.post("/v1/infer", headers={"Cookie": f"{hdr}={active}"}).status_code == 401

        # T12: multipart field credential rejected
        assert client.post("/v1/infer", data={"service_token": active}).status_code == 401

        # T13: unrelated Authorization Bearer or X-Metrics-Token rejected
        assert (
            client.post("/v1/infer", headers={"Authorization": f"Bearer {active}"}).status_code
            == 401
        )
        assert client.post("/v1/infer", headers={"X-Metrics-Token": active}).status_code == 401

    # T07: non-ASCII / unsupported encoding rejected safely via direct ASGI
    status_t07, _, _, rc_t07 = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(headers=[(b"x-cropvision-service-token", b"\xff\xfe" + b"a" * 28)]),
    )
    assert status_t07 == 401 and rc_t07 == 0

    # T08 & T09: duplicate and ambiguous credential headers rejected
    status_t08, _, _, rc_t08 = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(
            headers=[
                (b"x-cropvision-service-token", active.encode("ascii")),
                (b"x-cropvision-service-token", active.encode("ascii")),
            ]
        ),
    )
    assert status_t08 == 401 and rc_t08 == 0

    status_t09, _, _, rc_t09 = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(
            headers=[
                (b"x-cropvision-service-token", active.encode("ascii")),
                (b"x-cropvision-service-token", _synth_cv_cred("ambig").encode("ascii")),
            ]
        ),
    )
    assert status_t09 == 401 and rc_t09 == 0


def test_cv_auth_t14_to_t22_config_fail_closed_compare_routes_and_lifespan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CV-AUTH-T14..T22."""
    import hmac

    from services.cropvision.app.main import create_cropvision_app

    hdr = "X-CropVision-Service-Token"
    # T14: missing config fails closed (503)
    monkeypatch.delenv("CROPVISION_SERVICE_TOKEN", raising=False)
    monkeypatch.delenv("CROPVISION_SERVICE_PREVIOUS_TOKEN", raising=False)
    app_missing = create_cropvision_app(backend=NotTrainedInferenceBackend())
    with TestClient(app_missing) as c_miss:
        assert c_miss.post("/v1/infer").status_code == 503

    # T15: explicit blank config fails closed even if env var is set
    active = _synth_cv_cred("envset")
    monkeypatch.setenv("CROPVISION_SERVICE_TOKEN", active)
    app_blank = create_cropvision_app(backend=NotTrainedInferenceBackend(), service_token="")
    with TestClient(app_blank) as c_blank:
        assert c_blank.post("/v1/infer", headers={hdr: active}).status_code == 503

    # T16: invalid config (too short / whitespace / ctrl) fails closed (503)
    for bad_cfg in ("too-short", " " * 32, f"bad\n{active}"):
        app_bad = create_cropvision_app(backend=NotTrainedInferenceBackend(), service_token=bad_cfg)
        with TestClient(app_bad) as c_bad:
            assert c_bad.post("/v1/infer").status_code == 503

    # T17: verify hmac.compare_digest primitive is invoked for comparison
    compare_calls = 0
    real_compare = hmac.compare_digest

    def _spy_compare(a: bytes | str, b: bytes | str) -> bool:
        nonlocal compare_calls
        compare_calls += 1
        return real_compare(a, b)

    monkeypatch.setattr(hmac, "compare_digest", _spy_compare)
    cv_app = create_cropvision_app(
        backend=NotTrainedInferenceBackend(),
        service_token=active,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(cv_app) as client:
        assert client.post("/v1/infer", headers={hdr: active}).status_code == 200
        assert compare_calls >= 1

        # T18, T19, T20: route aliases, trailing slashes, docs, alternate methods require auth
        for method, path in (
            ("POST", "/v1/infer/"),
            ("GET", "/v1/infer"),
            ("PUT", "/v1/infer"),
            ("GET", "/docs"),
            ("GET", "/redoc"),
            ("GET", "/openapi.json"),
            ("POST", "/health/live"),
            ("POST", "/health/ready"),
        ):
            resp = client.request(method, path, follow_redirects=False)
            assert resp.status_code == 401, (method, path)

        # T22: repeated invalid attempts do not alter auth state or grant access
        wrong = _synth_cv_cred("repeatwrong")
        for _ in range(5):
            assert client.post("/v1/infer", headers={hdr: wrong}).status_code == 401
        assert client.post("/v1/infer", headers={hdr: wrong}).status_code == 401

    # T19 raw_path traversal check on allowlisted health path
    st_trav, _, _, rc_trav = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(method="GET", path="/health/live", raw_path=b"/health/../health/live"),
    )
    assert st_trav == 401 and rc_trav == 0

    # T21: lifespan startup/shutdown works seamlessly
    assert cv_app.state.auth_config.configured is True


def test_cv_body_t01_to_t10_pre_body_asgi_boundary(monkeypatch: pytest.MonkeyPatch) -> None:
    """CV-BODY-T01..T10: unauthorized requests never call receive(), decoder, or backend."""
    from unittest.mock import MagicMock

    import ml.inference.quality as q_mod
    from services.cropvision.app.main import create_cropvision_app

    hdr = "X-CropVision-Service-Token"
    active = _synth_cv_cred("prebody")
    backend_spy = MagicMock(wraps=NotTrainedInferenceBackend())
    decoder_spy = MagicMock(side_effect=AssertionError("Image decoder must not execute"))
    monkeypatch.setattr(q_mod, "assess_image_quality", decoder_spy)

    cv_app = create_cropvision_app(backend=backend_spy, service_token=active)
    multipart_headers = [
        (b"content-type", b"multipart/form-data; boundary=----synthboundary"),
        (b"content-length", b"999999999"),
    ]

    # T01 & T05 & T06: missing credential + malformed multipart + huge Content-Length
    st1, _, _, rc1 = _invoke_asgi_sync(cv_app, _make_asgi_scope(headers=multipart_headers))
    assert st1 == 401 and rc1 == 0

    # T02: invalid credential
    bad_bytes = _synth_cv_cred("bad").encode("ascii")
    st2, _, _, rc2 = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(headers=[*multipart_headers, (b"x-cropvision-service-token", bad_bytes)]),
    )
    assert st2 == 401 and rc2 == 0

    # T03: duplicate credential header
    st3, _, _, rc3 = _invoke_asgi_sync(
        cv_app,
        _make_asgi_scope(
            headers=[
                *multipart_headers,
                (b"x-cropvision-service-token", active.encode("ascii")),
                (b"x-cropvision-service-token", active.encode("ascii")),
            ]
        ),
    )
    assert st3 == 401 and rc3 == 0

    # T04: invalid auth configuration
    unconf_app = create_cropvision_app(backend=backend_spy, service_token="")
    st4, _, _, rc4 = _invoke_asgi_sync(unconf_app, _make_asgi_scope(headers=multipart_headers))
    assert st4 == 503 and rc4 == 0

    # T07 & T08: zero decoder and backend calls across all unauthorized attempts
    decoder_spy.assert_not_called()
    backend_spy.predict.assert_not_called()

    # T09 & T10: valid credential delegates to normal parsing and existing validation
    monkeypatch.undo()
    real_cv_app = create_cropvision_app(
        backend=NotTrainedInferenceBackend(),
        service_token=active,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(real_cv_app) as client:
        ok_resp = client.post(
            "/v1/infer",
            headers={hdr: active},
            data={"crop_code": "maize"},
            files={"file": ("leaf.jpg", _make_textured_jpeg(), "image/jpeg")},
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["status"] == "NOT_TRAINED"

        bad_img_resp = client.post(
            "/v1/infer",
            headers={hdr: active},
            files={"file": ("bad.jpg", b"\xff\xd8\xfftruncated", "image/jpeg")},
        )
        assert bad_img_resp.status_code == 200
        assert bad_img_resp.json()["quality_status"] == "POOR_QUALITY_RECAPTURE"
        assert "UNREADABLE_IMAGE" in bad_img_resp.json()["quality_issues"]


def test_cv_client_redirects_errors_isolation_and_no_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CV-CLIENT-T01..T22 (complementing MIME/bytes/rejection tests above)."""
    import httpx
    from app.core.config import Settings
    from app.main import create_app

    cred = _synth_cv_cred("client01")
    img = _make_textured_jpeg()

    # T04, T05, T06: invalid client config blocks outbound HTTP entirely
    def _must_not_send(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("httpx.Client must not be constructed on invalid config")

    monkeypatch.setattr(httpx, "Client", _must_not_send)
    short_val = "s" * 5
    for bad_client in (
        HttpInferenceClient("https://cv.example.test", service_token=""),
        HttpInferenceClient("https://cv.example.test", service_token=short_val),
        HttpInferenceClient("http://cv.internal.local", service_token=cred),
    ):
        out_bad = bad_client.predict(img, crop_code="maize")
        assert out_bad.status == "MODEL_UNAVAILABLE"
        assert "INFERENCE_CONFIG_INVALID" in out_bad.uncertainty_flags

    # T07: remote disabled preserves NotTrainedInferenceBackend
    monkeypatch.undo()
    disabled_app = create_app(
        settings=Settings(
            geobal_env="development",
            database_url="sqlite:///:memory:",
            redis_url="memory://test",
            storage_backend="local",
            cropvision_service_url="",
        )
    )
    assert isinstance(disabled_app.state.inference_backend, NotTrainedInferenceBackend)

    # T14, T15, T16..T19: redirects (301/302/307/308) and 401/503 never forward/leak credential
    seen_urls: list[str] = []
    real_client_cls = httpx.Client

    for code in (301, 302, 307, 308, 401, 503):
        seen_urls.clear()

        def _handler(request: httpx.Request, _code: int = code) -> httpx.Response:
            seen_urls.append(str(request.url))
            assert request.headers["X-CropVision-Service-Token"] == cred
            assert cred not in str(request.url)
            assert cred.encode("ascii") not in request.content
            headers = {"Location": "https://evil.example.test/steal"} if _code < 400 else {}
            return httpx.Response(_code, headers=headers, json={"detail": f"err-{cred}"})

        transport = httpx.MockTransport(_handler)

        def _make_client(
            *_args: object, _t: httpx.MockTransport = transport, **kwargs: object
        ) -> httpx.Client:
            assert kwargs.get("follow_redirects") is False
            assert kwargs.get("trust_env") is False
            return real_client_cls(transport=_t, follow_redirects=False, trust_env=False)

        monkeypatch.setattr(httpx, "Client", _make_client)
        out = HttpInferenceClient("https://cv.example.test", service_token=cred).predict(
            img, crop_code="maize"
        )
        assert len(seen_urls) == 1
        assert seen_urls[0] == "https://cv.example.test/v1/infer"
        assert out.status == "MODEL_UNAVAILABLE"
        assert "INFERENCE_HTTP_ERROR" in out.uncertainty_flags
        assert cred not in out.message

    # T20: credential is not set as a global header on unrelated HTTP clients
    monkeypatch.undo()
    unrelated_seen: list[str] = []
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda req: (
                unrelated_seen.append(str(req.headers)),
                httpx.Response(200, text="ok"),
            )[1]
        )
    ) as other_client:
        other_client.get("https://other.example.test/ping")
    assert "x-cropvision-service-token" not in unrelated_seen[0].lower()

    # T22: no fallback to unauthenticated remote inference on 401
    attempts = 0

    def _always_401(req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert "X-CropVision-Service-Token" in req.headers
        return httpx.Response(401, json={"detail": "Unauthorized."})

    def _make_401_client(*_args: object, **_kwargs: object) -> httpx.Client:
        return real_client_cls(
            transport=httpx.MockTransport(_always_401), follow_redirects=False, trust_env=False
        )

    monkeypatch.setattr(httpx, "Client", _make_401_client)
    out_401 = HttpInferenceClient("https://cv.example.test", service_token=cred).predict(img)
    assert attempts == 1
    assert out_401.status == "MODEL_UNAVAILABLE"


def test_cv_rot_t01_to_t13_controlled_credential_rotation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CV-ROT-T01..T13: initial A -> overlap B+A -> final B -> invalid/dup fail closed."""
    import logging

    from services.cropvision.app.main import create_cropvision_app

    hdr = "X-CropVision-Service-Token"
    tok_a = _synth_cv_cred("rotA")
    tok_b = _synth_cv_cred("rotB")
    tok_unknown = _synth_cv_cred("rotU")
    caplog.set_level(logging.DEBUG, logger="geobal.cropvision")

    # Initial state: active=A, previous=absent
    app_init = create_cropvision_app(
        service_token=tok_a,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(app_init) as c1:
        assert c1.post("/v1/infer", headers={hdr: tok_a}).status_code == 200
        assert c1.post("/v1/infer", headers={hdr: tok_b}).status_code == 401

    # Overlap state: active=B, previous=A
    app_overlap = create_cropvision_app(
        service_token=tok_b,
        previous_service_token=tok_a,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(app_overlap) as c2:
        assert c2.post("/v1/infer", headers={hdr: tok_b}).status_code == 200
        assert c2.post("/v1/infer", headers={hdr: tok_a}).status_code == 200
        assert c2.post("/v1/infer", headers={hdr: tok_unknown}).status_code == 401

    # Final state (restart-based reload): active=B, previous=absent
    app_final = create_cropvision_app(
        service_token=tok_b,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    with TestClient(app_final) as c3:
        assert c3.post("/v1/infer", headers={hdr: tok_a}).status_code == 401
        assert c3.post("/v1/infer", headers={hdr: tok_b}).status_code == 200

    # T08: previous without valid active fails closed
    app_prev_only = create_cropvision_app(service_token="", previous_service_token=tok_a)
    with TestClient(app_prev_only) as c4:
        assert c4.post("/v1/infer", headers={hdr: tok_a}).status_code == 503

    # T09: invalid previous credential fails closed
    bad_prev_val = "b" * 8
    app_bad_prev = create_cropvision_app(
        service_token=tok_b, previous_service_token=bad_prev_val
    )
    with TestClient(app_bad_prev) as c5:
        assert c5.post("/v1/infer", headers={hdr: tok_b}).status_code == 503

    # T10: duplicate active == previous fails closed
    app_dup = create_cropvision_app(service_token=tok_a, previous_service_token=tok_a)
    with TestClient(app_dup) as c6:
        assert c6.post("/v1/infer", headers={hdr: tok_a}).status_code == 503

    # T11: zero credential disclosure in logs during rotation
    for secret in (tok_a, tok_b, tok_unknown):
        assert secret not in caplog.text


def test_cv_health_and_secret_disclosure_matrices(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CV-HEALTH-T01..T07 & CV-SECRET-T01..T12."""
    import logging

    from services.cropvision.app.main import create_cropvision_app

    hdr = "X-CropVision-Service-Token"
    active = _synth_cv_cred("CANARY_ACT_11")
    previous = _synth_cv_cred("CANARY_PRV_22")
    invalid = _synth_cv_cred("CANARY_INV_33")
    caplog.set_level(logging.DEBUG, logger="geobal.cropvision")

    # Unconfigured service: live=200, ready=503 (never falsely healthy)
    app_unconf = create_cropvision_app(service_token="")
    with TestClient(app_unconf) as c_un:
        live = c_un.get("/health/live")
        ready = c_un.get("/health/ready")
        assert live.status_code == 200
        assert ready.status_code == 503
        assert ready.json()["auth_configured"] is False
        assert ready.json()["model_loaded"] is False
        assert ready.json()["default_status"] == "NOT_TRAINED"

    # Configured service: live=200, ready=200 with NOT_TRAINED preserved, zero leaks
    app_conf = create_cropvision_app(
        service_token=active,
        previous_service_token=previous,
        max_in_flight=2,
        max_request_body_bytes=10 * 1024 * 1024 + 65536,
    )
    assert active not in repr(app_conf.state.auth_config)
    assert previous not in repr(app_conf.state.auth_config)
    with TestClient(app_conf) as c_ok:
        live_ok = c_ok.get("/health/live")
        ready_ok = c_ok.get("/health/ready")
        assert live_ok.status_code == 200
        assert ready_ok.status_code == 200
        assert ready_ok.json()["auth_configured"] is True
        assert ready_ok.json()["model_loaded"] is False
        assert ready_ok.json()["default_status"] == "NOT_TRAINED"

        err_resp = c_ok.post("/v1/infer", headers={hdr: invalid})
        assert err_resp.status_code == 401

        ok_resp = c_ok.post(
            "/v1/infer",
            headers={hdr: active},
            data={"crop_code": "maize"},
            files={"file": ("leaf.jpg", _make_textured_jpeg(), "image/jpeg")},
        )
        assert ok_resp.status_code == 200

        # Non-GET health/readiness cannot invoke protected inference
        assert c_ok.post("/health/live").status_code == 401
        assert c_ok.post("/health/ready").status_code == 401

        for canary in (active, previous, invalid):
            assert canary not in live_ok.text
            assert canary not in ready_ok.text
            assert canary not in err_resp.text
            assert canary not in ok_resp.text
            assert canary not in caplog.text
