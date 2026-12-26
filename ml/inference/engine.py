"""Replaceable, versioned CropVision inference backends enforcing honest NOT_TRAINED states."""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import httpx

from ml.inference.quality import (
    ImageQualityResult,
    assess_image_quality,
    detect_allowed_image_format,
)

logger = logging.getLogger("geobal.inference")

_MULTIPART_IMAGE_METADATA: dict[str, tuple[str, str]] = {
    "JPEG": ("image.jpg", "image/jpeg"),
    "PNG": ("image.png", "image/png"),
    "WEBP": ("image.webp", "image/webp"),
}
_REJECTED_QUALITY_ISSUES = frozenset(
    {"UNSUPPORTED_IMAGE_FORMAT", "IMAGE_TOO_LARGE", "UNREADABLE_IMAGE"}
)


@dataclass(frozen=True)
class InferenceOutput:
    status: str  # PREDICTED | UNCERTAIN_HUMAN_REVIEW_REQUIRED | NOT_TRAINED | MODEL_UNAVAILABLE
    model_version: str
    predicted_label: str | None = None
    confidence: float | None = None
    calibrated_probabilities: dict[str, float] = field(default_factory=dict)
    uncertainty_flags: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    quality: ImageQualityResult | None = None
    message: str = ""


class InferenceBackend(Protocol):
    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput: ...


class NotTrainedInferenceBackend:
    """Honest default backend used until a validated model artifact is promoted."""

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        start = time.perf_counter()
        quality = assess_image_quality(image_bytes) if image_bytes else None
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        crop_label = crop_code or "unspecified crop"
        return InferenceOutput(
            status="NOT_TRAINED",
            model_version="none",
            predicted_label=None,
            confidence=None,
            calibrated_probabilities={},
            uncertainty_flags=["MODEL_NOT_TRAINED"],
            latency_ms=elapsed,
            quality=quality,
            message=(
                f"No validated CropVision model is trained for {crop_label} yet. "
                "Refer this observation to a qualified agronomist."
            ),
        )


class OnnxRuntimeInferenceBackend:
    """CPU-compatible ONNX Runtime wrapper with mandatory SHA-256 integrity verification."""

    def __init__(
        self,
        artifact_path: str | Path,
        expected_sha256: str,
        model_version: str,
        labels: list[str],
    ) -> None:
        self.artifact_path = Path(artifact_path)
        self.expected_sha256 = expected_sha256.lower().strip()
        self.model_version = model_version
        self.labels = labels

    def verify_artifact_integrity(self) -> tuple[bool, str]:
        if not self.artifact_path.exists():
            return False, "ONNX artifact file not found."
        digest = hashlib.sha256(self.artifact_path.read_bytes()).hexdigest().lower()
        if digest != self.expected_sha256:
            return False, "ONNX artifact SHA-256 integrity check failed."
        return True, "ok"

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        _ = crop_code
        start = time.perf_counter()
        quality = assess_image_quality(image_bytes) if image_bytes else None
        ok, reason = self.verify_artifact_integrity()
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        if not ok:
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version=self.model_version,
                uncertainty_flags=["ARTIFACT_UNAVAILABLE_OR_CORRUPT"],
                latency_ms=elapsed,
                quality=quality,
                message=reason,
            )

        try:
            import onnxruntime  # type: ignore[import-not-found]
        except ImportError:
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version=self.model_version,
                uncertainty_flags=["ONNXRUNTIME_NOT_INSTALLED"],
                latency_ms=elapsed,
                quality=quality,
                message="ONNX Runtime is not installed in this environment.",
            )

        _ = onnxruntime
        return InferenceOutput(
            status="MODEL_UNAVAILABLE",
            model_version=self.model_version,
            uncertainty_flags=["PREPROCESSING_PROFILE_PENDING"],
            latency_ms=elapsed,
            quality=quality,
            message=(
                "Model artifact verified; preprocessing tensor profile activates "
                "with first trained model."
            ),
        )


class HttpInferenceClient:
    """HTTP adapter calling the standalone services/cropvision inference worker."""

    def __init__(self, base_url: str, timeout_seconds: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def predict(
        self, image_bytes: bytes | None, *, crop_code: str | None = None
    ) -> InferenceOutput:
        start = time.perf_counter()
        quality: ImageQualityResult | None = None
        files: dict[str, tuple[str, bytes, str]] | None = None
        if image_bytes is not None:
            quality = assess_image_quality(image_bytes)
            detected_format = detect_allowed_image_format(image_bytes)
            if (
                detected_format is None
                or detected_format not in _MULTIPART_IMAGE_METADATA
                or bool(set(quality.issues) & _REJECTED_QUALITY_ISSUES)
            ):
                elapsed = round((time.perf_counter() - start) * 1000, 2)
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["IMAGE_VALIDATION_REJECTED", *quality.issues],
                    latency_ms=elapsed,
                    quality=quality,
                    message="Image failed validation checks and was not sent for inference.",
                )
            filename, content_type = _MULTIPART_IMAGE_METADATA[detected_format]
            files = {"file": (filename, image_bytes, content_type)}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                data = {"crop_code": crop_code} if crop_code else {}
                response = client.post(f"{self.base_url}/v1/infer", data=data, files=files)
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            if response.status_code != 200:
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=["INFERENCE_HTTP_ERROR"],
                    latency_ms=elapsed,
                    quality=quality,
                    message=f"CropVision service returned HTTP {response.status_code}.",
                )
            payload = response.json()
            return InferenceOutput(
                status=str(payload.get("status", "MODEL_UNAVAILABLE")),
                model_version=str(payload.get("model_version", "none")),
                predicted_label=payload.get("predicted_label"),
                confidence=payload.get("confidence"),
                calibrated_probabilities=dict(payload.get("calibrated_probabilities") or {}),
                uncertainty_flags=list(payload.get("uncertainty_flags") or []),
                latency_ms=elapsed,
                quality=quality,
                message=str(payload.get("message", "")),
            )
        except httpx.HTTPError as exc:
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            logger.warning(
                "cropvision_transport_error",
                extra={"extra_fields": {"error_type": type(exc).__name__}},
            )
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version="none",
                uncertainty_flags=["INFERENCE_SERVICE_UNREACHABLE"],
                latency_ms=elapsed,
                quality=quality,
                message="CropVision service unreachable.",
            )
