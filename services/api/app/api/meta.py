"""API v1 metadata route."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.schemas import ApiMetaResponse

router = APIRouter(prefix="/api/v1", tags=["Metadata"])


@router.get("/meta", response_model=ApiMetaResponse)
def api_meta(request: Request) -> ApiMetaResponse:
    settings = request.app.state.settings
    return ApiMetaResponse(environment=settings.geobal_env)
