"""Replaceable, versioned CropVision inference backends enforcing honest NOT_TRAINED states."""

from __future__ import annotations

import hashlib
import hmac
import logging
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from ml.inference.quality import (
    ImageQualityResult,
    assess_image_quality,
    detect_allowed_image_format,
)

logger = logging.getLogger("geobal.inference")

CROPVISION_AUTH_HEADER = "X-CropVision-Service-Token"
CROPVISION_MIN_TOKEN_LEN = 24
CROPVISION_MAX_TOKEN_LEN = 512
_LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})

_MULTIPART_IMAGE_METADATA: dict[str, tuple[str, str]] = {
    "JPEG": ("image.jpg", "image/jpeg"),
    "PNG": ("image.png", "image/png"),
    "WEBP": ("image.webp", "image/webp"),
}
_REJECTED_QUALITY_ISSUES = frozenset(
    {"UNSUPPORTED_IMAGE_FORMAT", "IMAGE_TOO_LARGE", "UNREADABLE_IMAGE"}
)
_ALLOWED_503_ERROR_CODES = frozenset(
    {"INFERENCE_OVERLOADED", "INFERENCE_SHUTTING_DOWN", "INFERENCE_NOT_CONFIGURED"}
)


def validate_cropvision_service_token(token: str) -> bytes:
    """Validate an opaque CropVision service credential without echoing its value."""
    if not isinstance(token, str):
        raise ValueError("CROPVISION_SERVICE_TOKEN must be a string.")
    if len(token) < CROPVISION_MIN_TOKEN_LEN or len(token) > CROPVISION_MAX_TOKEN_LEN:
        raise ValueError(
            "CROPVISION_SERVICE_TOKEN length must be between "
            f"{CROPVISION_MIN_TOKEN_LEN} and {CROPVISION_MAX_TOKEN_LEN} characters."
        )
    for ch in token:
        code = ord(ch)
        if code < 0x21 or code > 0x7E or ch == ",":
            raise ValueError(
                "CROPVISION_SERVICE_TOKEN must contain only printable ASCII characters "
                "without whitespace, control characters, or commas."
            )
    return token.encode("ascii")


def validate_cropvision_service_url(raw_url: str, *, allow_loopback_http: bool = False) -> str:
    """Validate CropVision base URL strictly; forbid userinfo, query, fragment, and unsafe HTTP."""
    if not isinstance(raw_url, str) or not raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must be a non-empty URL.")
    for ch in raw_url:
        code = ord(ch)
        if code <= 0x20 or code == 0x7F:
            raise ValueError(
                "CROPVISION_SERVICE_URL must not contain whitespace or control characters."
            )
    if "\\" in raw_url or "%" in raw_url or ";" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL contains disallowed or ambiguous characters.")
    if "@" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must not contain embedded credentials.")
    if "?" in raw_url or "#" in raw_url:
        raise ValueError("CROPVISION_SERVICE_URL must not contain query strings or fragments.")
    if not (raw_url.startswith("https://") or raw_url.startswith("http://")):
        raise ValueError("CROPVISION_SERVICE_URL must use lowercase https:// or http:// scheme.")

    try:
        parsed = urlsplit(raw_url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("CROPVISION_SERVICE_URL is malformed or has an invalid port.") from exc

    if parsed.scheme not in {"https", "http"}:
        raise ValueError("CROPVISION_SERVICE_URL scheme must be https or http.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("CROPVISION_SERVICE_URL must not contain embedded credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("CROPVISION_SERVICE_URL must not contain query strings or fragments.")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("CROPVISION_SERVICE_URL must include a valid hostname.")
    if port is not None and not (1 <= port <= 65535):
        raise ValueError("CROPVISION_SERVICE_URL port must be between 1 and 65535.")

    path = parsed.path
    if "//" in path or "/./" in path or path.endswith("/.") or ".." in path.split("/"):
        raise ValueError("CROPVISION_SERVICE_URL path contains disallowed traversal segments.")

    if parsed.scheme == "http" and (
        not allow_loopback_http or hostname.lower() not in _LOOPBACK_HOSTS
    ):
        raise ValueError(
            "CROPVISION_SERVICE_URL must use https:// outside isolated loopback development."
        )

    return raw_url.rstrip("/")


def compare_service_tokens(
    supplied_bytes: bytes,
    active_bytes: bytes,
    previous_bytes: bytes | None = None,
) -> bool:
    """Constant-time comparison against active and optional previous service credentials."""
    active_match = hmac.compare_digest(supplied_bytes, active_bytes)
    previous_match = False
    if previous_bytes is not None:
        previous_match = hmac.compare_digest(supplied_bytes, previous_bytes)
    return active_match or previous_match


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
        *,
        max_artifact_bytes: int = 50 * 1024 * 1024,
    ) -> None:
        self.artifact_path = Path(artifact_path)
        self.expected_sha256 = expected_sha256.lower().strip()
        self.model_version = model_version
        self.labels = labels
        self.max_artifact_bytes = max_artifact_bytes

    def verify_artifact_integrity(self) -> tuple[bool, str]:
        if not self.artifact_path.exists() or not self.artifact_path.is_file():
            return False, "ONNX artifact file not found."
        if len(self.expected_sha256) != 64:
            return False, "Expected ONNX SHA-256 reference is invalid."
        h = hashlib.sha256()
        total = 0
        with self.artifact_path.open("rb") as fh:
            while True:
                chunk = fh.read(65_536)
                if not chunk:
                    break
                total += len(chunk)
                if total > self.max_artifact_bytes:
                    return False, "ONNX artifact exceeds maximum allowed byte size."
                h.update(chunk)
        digest = h.hexdigest().lower()
        if not hmac.compare_digest(digest, self.expected_sha256):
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

    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 5.0,
        *,
        service_token: str = "",
        allow_loopback_http: bool = False,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.base_url = ""
        self._service_token = ""
        self._config_valid = False
        self._config_error: str | None = None

        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            self._config_error = "invalid_timeout"
            return

        try:
            validated_url = validate_cropvision_service_url(
                base_url, allow_loopback_http=allow_loopback_http
            )
            validate_cropvision_service_token(service_token)
        except ValueError:
            self._config_error = "invalid_client_configuration"
            return

        self.base_url = validated_url
        self._service_token = service_token
        self._config_valid = True

    def __repr__(self) -> str:
        return (
            f"HttpInferenceClient(config_valid={self._config_valid}, "
            f"timeout_seconds={self.timeout_seconds}, "
            f"service_token='***')"
        )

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

        if not self._config_valid or not self._service_token:
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            logger.warning(
                "cropvision_config_invalid",
                extra={"extra_fields": {"reason": self._config_error or "missing_credential"}},
            )
            return InferenceOutput(
                status="MODEL_UNAVAILABLE",
                model_version="none",
                uncertainty_flags=["INFERENCE_CONFIG_INVALID"],
                latency_ms=elapsed,
                quality=quality,
                message="CropVision service client configuration is invalid.",
            )

        try:
            with httpx.Client(
                timeout=self.timeout_seconds,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                data = {"crop_code": crop_code} if crop_code else {}
                response = client.post(
                    f"{self.base_url}/v1/infer",
                    data=data,
                    files=files,
                    headers={CROPVISION_AUTH_HEADER: self._service_token},
                )
            elapsed = round((time.perf_counter() - start) * 1000, 2)
            if response.status_code != 200:
                if response.status_code == 429:
                    flags = ["INFERENCE_OVERLOADED", "INFERENCE_HTTP_ERROR"]
                elif response.status_code == 503:
                    upstream_code: str | None = None
                    try:
                        err_payload = response.json()
                    except ValueError:
                        err_payload = None
                    if isinstance(err_payload, dict):
                        candidate = err_payload.get("error_code")
                        if isinstance(candidate, str) and candidate in _ALLOWED_503_ERROR_CODES:
                            upstream_code = candidate
                    flags = [
                        upstream_code or "INFERENCE_SERVICE_UNAVAILABLE",
                        "INFERENCE_HTTP_ERROR",
                    ]
                else:
                    flags = ["INFERENCE_HTTP_ERROR"]
                return InferenceOutput(
                    status="MODEL_UNAVAILABLE",
                    model_version="none",
                    uncertainty_flags=flags,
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
