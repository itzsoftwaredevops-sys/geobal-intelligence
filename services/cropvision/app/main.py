"""FastAPI microservice exposing the replaceable CropVision inference boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from ml.inference.engine import InferenceBackend, NotTrainedInferenceBackend
from pydantic import BaseModel, Field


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


def create_cropvision_app(backend: InferenceBackend | None = None) -> FastAPI:
    active_backend: InferenceBackend = backend or NotTrainedInferenceBackend()

    app = FastAPI(
        title="GEOBAL CropVision Inference Service",
        version="0.4.0a1",
    )
    app.state.inference_backend = active_backend

    @app.get("/health/live")
    def health_live() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "geobal-cropvision",
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }

    @app.get("/health/ready")
    def health_ready() -> dict[str, Any]:
        is_not_trained = isinstance(app.state.inference_backend, NotTrainedInferenceBackend)
        return {
            "status": "healthy",
            "service": "geobal-cropvision",
            "model_loaded": not is_not_trained,
            "default_status": "NOT_TRAINED" if is_not_trained else "READY",
            "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }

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
