"""API v1 metadata and honest CropVision NOT_TRAINED baseline status routes."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.schemas import (
    ApiMetaResponse,
    CropModelStatusItem,
    CropVisionBaselineStatusResponse,
    CropVisionStatus,
)

router = APIRouter(prefix="/api/v1", tags=["Metadata"])


@router.get("/meta", response_model=ApiMetaResponse)
def api_meta(request: Request) -> ApiMetaResponse:
    settings = request.app.state.settings
    return ApiMetaResponse(environment=settings.geobal_env)


@router.get("/ml/status", response_model=CropVisionBaselineStatusResponse)
def ml_baseline_status() -> CropVisionBaselineStatusResponse:
    """Return honest baseline ML state — zero fake predictions or metrics."""
    return CropVisionBaselineStatusResponse(
        default_status=CropVisionStatus.NOT_TRAINED,
        models=[
            CropModelStatusItem(
                crop_code="maize",
                note="No validated CropVision model trained or registered yet (Phase 5).",
            ),
            CropModelStatusItem(
                crop_code="rice",
                note="No validated CropVision model trained or registered yet (Phase 5).",
            ),
            CropModelStatusItem(
                crop_code="sorghum",
                note="No validated CropVision model trained or registered yet (Phase 5).",
            ),
        ],
    )
