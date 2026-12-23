"""Liveness and readiness health check routes."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response, status

from app import __version__
from app.core.schemas import (
    ComponentHealth,
    ComponentStatus,
    HealthLiveResponse,
    HealthReadyResponse,
)
from app.db.session import check_database_health

logger = logging.getLogger("geobal.health")
router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", response_model=HealthLiveResponse)
def health_live(request: Request) -> HealthLiveResponse:
    """Process liveness probe — succeeds when event loop responds."""
    settings = request.app.state.settings
    return HealthLiveResponse(
        status="ok",
        service=settings.service_name,
        version=__version__,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=HealthReadyResponse)
def health_ready(request: Request, response: Response) -> HealthReadyResponse:
    """Dependency readiness probe — returns 503 if any required dependency is unavailable."""
    settings = request.app.state.settings
    engine = request.app.state.db_engine
    cache = request.app.state.cache
    storage = request.app.state.storage

    db_health: ComponentHealth = check_database_health(engine)
    cache_health: ComponentHealth = cache.health_check()
    storage_health: ComponentHealth = storage.health_check()

    components = {
        "database": db_health,
        "cache": cache_health,
        "storage": storage_health,
    }
    metrics = getattr(request.app.state, "metrics", None)
    for comp_name, comp in components.items():
        if comp.status != ComponentStatus.HEALTHY:
            if metrics is not None:
                metrics.record_dependency_health_failure(comp_name)
            logger.warning(
                "health_dependency_unavailable",
                extra={"extra_fields": {"component": comp_name, "status": comp.status.value}},
            )
    all_healthy = all(comp.status == ComponentStatus.HEALTHY for comp in components.values())
    overall = ComponentStatus.HEALTHY if all_healthy else ComponentStatus.UNAVAILABLE
    if not all_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthReadyResponse(
        status=overall,
        service=settings.service_name,
        environment=settings.geobal_env,
        components=components,
        timestamp=datetime.now(UTC),
    )
