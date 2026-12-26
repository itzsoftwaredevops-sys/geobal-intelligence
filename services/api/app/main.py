"""FastAPI modular monolith application factory."""

from __future__ import annotations

import hmac
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from ml.inference.engine import (
    HttpInferenceClient,
    InferenceBackend,
    NotTrainedInferenceBackend,
)
from sqlalchemy.engine import Engine
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.adapters.advisor_llm import (
    AdvisorExplanationAdapter,
    OpenAICompatibleExplanationAdapter,
    RuleGroundedOnlyAdapter,
)
from app.adapters.cache import CacheBackend, InMemoryCacheAdapter, RedisCacheAdapter
from app.adapters.queue import InMemoryTaskQueue, RedisTaskQueue, TaskQueueBackend
from app.adapters.satellite import (
    CopernicusSentinel2Adapter,
    FaoWaporAdapter,
    SatelliteProvider,
)
from app.adapters.storage import (
    LocalFilesystemStorageAdapter,
    ObjectStorageBackend,
    S3ObjectStorageAdapter,
)
from app.adapters.weather import (
    OpenMeteoWeatherAdapter,
    SecondaryHttpWeatherAdapter,
    WeatherProvider,
)
from app.api.advisor import router as advisor_router
from app.api.alerts import router as alerts_router
from app.api.auth import router as auth_router
from app.api.climate import router as climate_router
from app.api.crop_growth import router as crop_growth_router
from app.api.crop_health import router as crop_health_router
from app.api.crops import router as crops_router
from app.api.diagnoses import router as diagnoses_router
from app.api.farms import router as farms_router
from app.api.fields import router as fields_router
from app.api.geo import router as geo_router
from app.api.health import router as health_router
from app.api.institutions import router as institutions_router
from app.api.meta import router as meta_router
from app.api.ml import router as ml_router
from app.api.organizations import router as organizations_router
from app.api.pest_risk import router as pest_risk_router
from app.api.plant_health import router as plant_health_router
from app.api.reports import router as reports_router
from app.api.users import router as users_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, request_id_ctx
from app.core.observability import MetricsRegistry
from app.core.schemas import ErrorBody, ErrorDetail, ErrorResponse
from app.db.session import create_db_engine
from app.services.upload_admission import UploadProcessingController

logger = logging.getLogger("geobal.api")


def _build_error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[ErrorDetail | dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorBody(
            code=code,
            message=message,
            details=details or [],
            request_id=request_id_ctx.get(),
            timestamp=datetime.now(UTC),
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=body.model_dump(mode="json"),
        headers=headers,
    )


def create_app(
    settings: Settings | None = None,
    db_engine: Engine | None = None,
    cache: CacheBackend | None = None,
    storage: ObjectStorageBackend | None = None,
    queue: TaskQueueBackend | None = None,
    inference_backend: InferenceBackend | None = None,
    weather_providers: list[WeatherProvider] | None = None,
    satellite_providers: list[SatelliteProvider] | None = None,
    advisor_explanation_adapter: AdvisorExplanationAdapter | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(level=cfg.log_level, service_name=cfg.service_name)

    owns_engine = db_engine is None
    engine = db_engine or create_db_engine(cfg.database_url, echo=cfg.db_echo)

    cache_backend: CacheBackend
    if cache is not None:
        cache_backend = cache
    elif (
        cfg.geobal_env in {"demo", "staging", "production"}
        or cfg.effective_inference_admission_backend == "redis"
    ):
        cache_backend = RedisCacheAdapter(
            cfg.redis_url, socket_timeout_seconds=cfg.redis_socket_timeout_seconds
        )
    else:
        cache_backend = InMemoryCacheAdapter()

    storage_backend: ObjectStorageBackend
    if storage is not None:
        storage_backend = storage
    elif cfg.storage_backend == "s3":
        storage_backend = S3ObjectStorageAdapter(
            endpoint_url=cfg.s3_endpoint_url,
            region=cfg.s3_region,
            bucket=cfg.s3_bucket,
            access_key_id=cfg.s3_access_key_id,
            secret_access_key=cfg.s3_secret_access_key,
            timeout_seconds=cfg.s3_timeout_seconds,
            addressing_style=cfg.s3_addressing_style,
            verify_tls=cfg.s3_verify_tls,
            max_object_bytes=cfg.max_upload_bytes,
        )
    else:
        storage_backend = LocalFilesystemStorageAdapter(
            cfg.local_storage_dir, max_object_bytes=cfg.max_upload_bytes
        )

    queue_backend: TaskQueueBackend
    if queue is not None:
        queue_backend = queue
    elif cfg.redis_url.startswith("redis"):
        queue_backend = RedisTaskQueue(cfg.redis_url)
    else:
        queue_backend = InMemoryTaskQueue()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info("GEOBAL API starting", extra={"extra_fields": {"env": cfg.geobal_env}})
        yield
        upload_controller.shutdown()
        cache_backend.close()
        if owns_engine:
            engine.dispose()
        logger.info("GEOBAL API stopped")

    app = FastAPI(
        title="GEOBAL INTELLIGENCE API",
        description="Global AI Crop Disease, Agricultural Intelligence & Food Security API",
        version=__version__,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        lifespan=lifespan,
    )

    active_inference: InferenceBackend
    if inference_backend is not None:
        active_inference = inference_backend
    elif cfg.cropvision_service_url:
        active_inference = HttpInferenceClient(
            cfg.cropvision_service_url,
            timeout_seconds=cfg.cropvision_timeout_seconds,
            service_token=cfg.cropvision_service_token.get_secret_value(),
            allow_loopback_http=(cfg.geobal_env == "development"),
        )
    else:
        active_inference = NotTrainedInferenceBackend()

    active_weather_providers: list[WeatherProvider]
    if weather_providers is not None:
        active_weather_providers = list(weather_providers)
    else:
        active_weather_providers = [
            OpenMeteoWeatherAdapter(
                forecast_url=cfg.open_meteo_forecast_url,
                archive_url=cfg.open_meteo_archive_url,
                timeout_seconds=cfg.weather_timeout_seconds,
                max_retries=cfg.weather_max_retries,
                retry_backoff_seconds=cfg.weather_retry_backoff_seconds,
            )
        ]
        if cfg.weather_secondary_api_url:
            active_weather_providers.append(
                SecondaryHttpWeatherAdapter(
                    base_url=cfg.weather_secondary_api_url,
                    api_key=cfg.weather_secondary_api_key,
                    timeout_seconds=cfg.weather_timeout_seconds,
                    max_retries=min(cfg.weather_max_retries, 1),
                    retry_backoff_seconds=cfg.weather_retry_backoff_seconds,
                )
            )

    active_satellite_providers: list[SatelliteProvider]
    if satellite_providers is not None:
        active_satellite_providers = list(satellite_providers)
    else:
        active_satellite_providers = [
            CopernicusSentinel2Adapter(
                stac_url=cfg.sentinel_stac_url,
                client_id=cfg.sentinel_client_id,
                client_secret=cfg.sentinel_client_secret,
                timeout_seconds=cfg.geo_timeout_seconds,
                max_retries=cfg.geo_max_retries,
                retry_backoff_seconds=cfg.geo_retry_backoff_seconds,
            )
        ]
        if cfg.wapor_api_url:
            active_satellite_providers.append(
                FaoWaporAdapter(
                    api_url=cfg.wapor_api_url,
                    timeout_seconds=cfg.geo_timeout_seconds,
                    max_retries=min(cfg.geo_max_retries, 1),
                    retry_backoff_seconds=cfg.geo_retry_backoff_seconds,
                )
            )

    active_advisor_adapter: AdvisorExplanationAdapter
    if advisor_explanation_adapter is not None:
        active_advisor_adapter = advisor_explanation_adapter
    elif cfg.advisor_llm_api_url:
        active_advisor_adapter = OpenAICompatibleExplanationAdapter(
            api_url=cfg.advisor_llm_api_url,
            api_key=cfg.advisor_llm_api_key,
            model=cfg.advisor_llm_model,
            timeout_seconds=cfg.advisor_llm_timeout_seconds,
        )
    else:
        active_advisor_adapter = RuleGroundedOnlyAdapter()

    upload_max_in_flight = (
        cfg.upload_max_in_flight
        if cfg.upload_max_in_flight is not None
        else (4 if cfg.geobal_env == "development" else None)
    )
    upload_controller = UploadProcessingController(upload_max_in_flight)

    app.state.settings = cfg
    app.state.db_engine = engine
    app.state.cache = cache_backend
    app.state.storage = storage_backend
    app.state.queue = queue_backend
    app.state.upload_controller = upload_controller
    app.state.inference_backend = active_inference
    app.state.weather_providers = active_weather_providers
    app.state.satellite_providers = active_satellite_providers
    app.state.advisor_explanation_adapter = active_advisor_adapter
    app.state.metrics = MetricsRegistry()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context_and_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
            if not request.url.path.startswith(("/api/v1/docs", "/api/v1/redoc")):
                response.headers["Content-Security-Policy"] = (
                    "default-src 'none'; frame-ancestors 'none'"
                )
            if request.url.path.startswith("/api/v1/auth/"):
                response.headers["Cache-Control"] = "no-store"
            if cfg.is_production_like:
                response.headers["Strict-Transport-Security"] = (
                    "max-age=31536000; includeSubDomains"
                )
            elapsed_s = time.perf_counter() - start
            elapsed_ms = round(elapsed_s * 1000, 2)
            app.state.metrics.record_request(
                request.method, request.url.path, response.status_code, elapsed_s
            )
            logger.info(
                "http_request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "latency_ms": elapsed_ms,
                    }
                },
            )
            return response
        finally:
            request_id_ctx.reset(token)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "RESOURCE_NOT_FOUND",
            409: "CONFLICT",
            413: "PAYLOAD_TOO_LARGE",
            429: "RATE_LIMITED",
            503: "SERVICE_UNAVAILABLE",
        }
        explicit_code = getattr(exc, "error_code", None)
        resolved_code = (
            explicit_code
            if isinstance(explicit_code, str) and explicit_code
            else code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        )
        return _build_error_response(
            status_code=exc.status_code,
            code=resolved_code,
            message=str(exc.detail),
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details: list[ErrorDetail | dict[str, Any]] = [
            {"field": ".".join(str(p) for p in err.get("loc", ())), "issue": err.get("msg", "")}
            for err in exc.errors()
        ]
        return _build_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=details,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception")
        return _build_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred.",
        )

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics(request: Request) -> Response:
        if not cfg.metrics_enabled:
            return _build_error_response(
                status_code=status.HTTP_404_NOT_FOUND,
                code="RESOURCE_NOT_FOUND",
                message="Metrics endpoint is disabled.",
            )
        if cfg.metrics_token:
            supplied = request.headers.get("X-Metrics-Token", "")
            if not hmac.compare_digest(supplied, cfg.metrics_token):
                return _build_error_response(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    code="UNAUTHORIZED",
                    message="Valid X-Metrics-Token header required.",
                )
        queue_obj = getattr(app.state, "queue", None)
        if queue_obj is not None:
            try:
                app.state.metrics.update_worker_queue_gauges(
                    queue_depth=queue_obj.queue_depth(),
                    active_processing=queue_obj.processing_depth(),
                    dlq_depth=queue_obj.dlq_count(),
                    oldest_age_seconds=queue_obj.oldest_queued_age_seconds(),
                )
            except Exception:  # noqa: BLE001
                logger.debug("metrics_queue_gauge_refresh_skipped")
        return Response(
            content=app.state.metrics.render_prometheus_text(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    app.include_router(health_router)
    app.include_router(meta_router)
    app.include_router(ml_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(organizations_router)
    app.include_router(farms_router)
    app.include_router(fields_router)
    app.include_router(crops_router)
    app.include_router(crop_health_router)
    app.include_router(diagnoses_router)
    app.include_router(plant_health_router)
    app.include_router(climate_router)
    app.include_router(geo_router)
    app.include_router(pest_risk_router)
    app.include_router(alerts_router)
    app.include_router(crop_growth_router)
    app.include_router(advisor_router)
    app.include_router(institutions_router)
    app.include_router(reports_router)
    return app


def _create_default_app() -> FastAPI:
    return create_app()


app = _create_default_app()
