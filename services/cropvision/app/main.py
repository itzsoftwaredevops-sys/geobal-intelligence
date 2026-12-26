"""FastAPI microservice exposing the replaceable CropVision inference boundary."""

from __future__ import annotations

import hmac
import logging
import os
from datetime import UTC, datetime
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from ml.inference.engine import (
    CROPVISION_AUTH_HEADER,
    InferenceBackend,
    NotTrainedInferenceBackend,
    compare_service_tokens,
    validate_cropvision_service_token,
)
from pydantic import BaseModel, Field
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("geobal.cropvision")

_AUTH_HEADER_BYTES = CROPVISION_AUTH_HEADER.lower().encode("ascii")
_PUBLIC_GET_PATHS = frozenset({"/health/live", "/health/ready"})


class _CropVisionAuthConfig:
    """Immutable, secret-safe CropVision service authentication configuration."""

    __slots__ = ("active_bytes", "previous_bytes", "configured", "config_error")

    def __init__(
        self,
        *,
        active_bytes: bytes | None,
        previous_bytes: bytes | None,
        configured: bool,
        config_error: str | None = None,
    ) -> None:
        self.active_bytes = active_bytes
        self.previous_bytes = previous_bytes
        self.configured = configured
        self.config_error = config_error

    def __repr__(self) -> str:
        return (
            f"_CropVisionAuthConfig(configured={self.configured}, "
            f"has_previous={self.previous_bytes is not None}, "
            f"config_error={self.config_error!r})"
        )


def _resolve_auth_config(
    service_token: str | None,
    previous_service_token: str | None,
) -> _CropVisionAuthConfig:
    active_raw = (
        os.environ.get("CROPVISION_SERVICE_TOKEN") if service_token is None else service_token
    )
    previous_raw = (
        os.environ.get("CROPVISION_SERVICE_PREVIOUS_TOKEN")
        if previous_service_token is None
        else previous_service_token
    )

    if not active_raw:
        return _CropVisionAuthConfig(
            active_bytes=None,
            previous_bytes=None,
            configured=False,
            config_error="active_credential_missing",
        )

    try:
        active_bytes = validate_cropvision_service_token(active_raw)
    except ValueError:
        return _CropVisionAuthConfig(
            active_bytes=None,
            previous_bytes=None,
            configured=False,
            config_error="active_credential_invalid",
        )

    previous_bytes: bytes | None = None
    if previous_raw is not None and previous_raw != "":
        try:
            previous_bytes = validate_cropvision_service_token(previous_raw)
        except ValueError:
            return _CropVisionAuthConfig(
                active_bytes=None,
                previous_bytes=None,
                configured=False,
                config_error="previous_credential_invalid",
            )
        if hmac.compare_digest(active_bytes, previous_bytes):
            return _CropVisionAuthConfig(
                active_bytes=None,
                previous_bytes=None,
                configured=False,
                config_error="duplicate_rotation_credential",
            )

    return _CropVisionAuthConfig(
        active_bytes=active_bytes,
        previous_bytes=previous_bytes,
        configured=True,
        config_error=None,
    )


async def _send_json_error(send: Send, status_code: int, detail: str) -> None:
    body = JSONResponse(
        status_code=status_code,
        content={"detail": detail},
        headers={"Cache-Control": "no-store"},
    )
    start_message: Message = {
        "type": "http.response.start",
        "status": status_code,
        "headers": body.raw_headers,
    }
    await send(start_message)
    await send({"type": "http.response.body", "body": body.body})


class _CropVisionAuthMiddleware:
    """Pure ASGI pre-body authentication boundary protecting CropVision by default."""

    def __init__(self, app: ASGIApp, auth_config: _CropVisionAuthConfig) -> None:
        self.app = app
        self.auth_config = auth_config

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "")
        path = scope.get("path", "")
        root_path = scope.get("root_path", "")
        raw_path = scope.get("raw_path")

        if (
            method == "GET"
            and root_path == ""
            and path in _PUBLIC_GET_PATHS
            and (raw_path is None or raw_path == path.encode("ascii"))
        ):
            await self.app(scope, receive, send)
            return

        if not self.auth_config.configured or self.auth_config.active_bytes is None:
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "auth_not_configured", "status_code": 503}},
            )
            await _send_json_error(
                send,
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "Service authentication is not configured.",
            )
            return

        matched_headers = [
            value
            for name, value in scope.get("headers", ())
            if name.lower() == _AUTH_HEADER_BYTES
        ]
        if len(matched_headers) == 0:
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "missing_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return
        if len(matched_headers) > 1:
            logger.warning(
                "cropvision_auth_rejected",
                extra={
                    "extra_fields": {
                        "reason": "duplicate_credential_header",
                        "status_code": 401,
                    }
                },
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        try:
            supplied_str = matched_headers[0].decode("ascii")
            supplied_bytes = validate_cropvision_service_token(supplied_str)
        except (UnicodeDecodeError, ValueError):
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "malformed_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        if not compare_service_tokens(
            supplied_bytes,
            self.auth_config.active_bytes,
            self.auth_config.previous_bytes,
        ):
            logger.warning(
                "cropvision_auth_rejected",
                extra={"extra_fields": {"reason": "invalid_credential", "status_code": 401}},
            )
            await _send_json_error(send, status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
            return

        await self.app(scope, receive, send)


class CropVisionInferResponse(BaseModel):
    status: str
    model_version: str
    predicted_label: str | None = None
    confidence: float | None = None
    calibrated_probabilities: dict[str, float] = Field(default_factory=dict)
    uncertainty_flags: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    quality_score: float | None = None
    quality_status: str | None = None
    quality_issues: list[str] = Field(default_factory=list)
    message: str


def create_cropvision_app(
    backend: InferenceBackend | None = None,
    *,
    service_token: str | None = None,
    previous_service_token: str | None = None,
) -> FastAPI:
    active_backend: InferenceBackend = backend or NotTrainedInferenceBackend()
    auth_config = _resolve_auth_config(service_token, previous_service_token)

    app = FastAPI(
        title="GEOBAL CropVision Inference Service",
        version="0.4.0a1",
        redirect_slashes=False,
    )
    app.state.inference_backend = active_backend
    app.state.auth_config = auth_config
    app.add_middleware(_CropVisionAuthMiddleware, auth_config=auth_config)

    @app.get("/health/live")
    def health_live() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "geobal-cropvision",
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }

    @app.get("/health/ready")
    def health_ready() -> JSONResponse:
        is_not_trained = isinstance(app.state.inference_backend, NotTrainedInferenceBackend)
        timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        if not app.state.auth_config.configured:
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={
                    "status": "unhealthy",
                    "service": "geobal-cropvision",
                    "auth_configured": False,
                    "model_loaded": False,
                    "default_status": "NOT_TRAINED",
                    "timestamp": timestamp,
                },
                headers={"Cache-Control": "no-store"},
            )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "healthy",
                "service": "geobal-cropvision",
                "auth_configured": True,
                "model_loaded": not is_not_trained,
                "default_status": "NOT_TRAINED" if is_not_trained else "READY",
                "timestamp": timestamp,
            },
        )

    @app.post("/v1/infer", response_model=CropVisionInferResponse)
    async def infer(
        crop_code: Annotated[str | None, Form()] = None,
        file: Annotated[UploadFile | None, File()] = None,
    ) -> CropVisionInferResponse:
        max_upload_bytes = 10 * 1024 * 1024
        raw = await file.read(max_upload_bytes + 1) if file is not None else None
        if raw is not None and len(raw) > max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Image exceeds maximum allowed size ({max_upload_bytes} bytes).",
            )
        out = app.state.inference_backend.predict(raw, crop_code=crop_code)
        return CropVisionInferResponse(
            status=out.status,
            model_version=out.model_version,
            predicted_label=out.predicted_label,
            confidence=out.confidence,
            calibrated_probabilities=out.calibrated_probabilities,
            uncertainty_flags=out.uncertainty_flags,
            latency_ms=out.latency_ms,
            quality_score=out.quality.quality_score if out.quality else None,
            quality_status=out.quality.quality_status if out.quality else None,
            quality_issues=out.quality.issues if out.quality else [],
            message=out.message,
        )

    return app


app = create_cropvision_app()
