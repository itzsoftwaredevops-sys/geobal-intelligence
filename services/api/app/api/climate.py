"""AgroClimate API routes (/api/v1/climate)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.adapters.weather import DailyWeatherPoint
from app.api.schemas_climate import (
    ClimateIndicatorsResponse,
    DailyWeatherPointResponse,
    FieldClimateSummaryResponse,
    StationWeatherIngestRequest,
    StationWeatherObservationResponse,
    WeatherAwareRecommendationItem,
    WeatherForecastResponse,
    WeatherHistoryResponse,
    WeatherMetadataResponse,
)
from app.api.schemas_plant_health import GrowthStageContextResponse
from app.core.logging import request_id_ctx
from app.core.rbac import AuthContext, get_auth_context, get_db_session, require_farm_access
from app.core.security import enforce_rate_limit
from app.db.models import Crop, CropCycle, EnvironmentalRecord, Farm, Field, WeatherObservation
from app.services.agro_climate import (
    ClimateUnavailableError,
    WeatherFetchEnvelope,
    compute_climate_indicators,
    compute_location_hash,
    extract_field_coordinates,
    fetch_weather_with_fallback,
)
from app.services.audit import record_audit_event
from app.services.plant_health import resolve_growth_stage_context

router = APIRouter(prefix="/api/v1/climate", tags=["AgroClimate"])


def _to_daily_resp(point: DailyWeatherPoint) -> DailyWeatherPointResponse:
    return DailyWeatherPointResponse(
        observed_date=point.observed_date,
        temp_min_c=point.temp_min_c,
        temp_max_c=point.temp_max_c,
        temp_mean_c=point.temp_mean_c,
        humidity_pct=point.humidity_pct,
        rainfall_mm=point.rainfall_mm,
        wind_speed_ms=point.wind_speed_ms,
        soil_moisture=point.soil_moisture,
        quality_flags=point.quality_flags,
    )


def _to_metadata_resp(env: WeatherFetchEnvelope) -> WeatherMetadataResponse:
    return WeatherMetadataResponse(
        provider=env.series.provider_name,
        attribution=env.series.attribution,
        license_note=env.series.license_note,
        retrieved_at=env.series.retrieved_at,
        is_cached=env.is_cached,
        is_stale=env.is_stale,
        stale_reason=env.stale_reason,
        fallback_used=env.fallback_used,
        fallback_reason=env.fallback_reason,
        provenance_class=env.provenance_class,
        soil_moisture_available=env.series.soil_moisture_available,
        location_hash=env.location_hash,
        grid_latitude=env.series.latitude,
        grid_longitude=env.series.longitude,
    )


def _resolve_coordinates(
    db: Session,
    auth: AuthContext,
    *,
    lat: float | None,
    lon: float | None,
    field_id: UUID | None,
) -> tuple[float, float, str, Field | None, Farm | None]:
    if field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        farm = require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        coords = extract_field_coordinates(field, farm)
        if coords is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Field and parent farm have no geographic coordinates configured.",
            )
        return coords[0], coords[1], coords[2], field, farm

    if lat is None or lon is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide either field_id or both lat and lon coordinates.",
        )
    return lat, lon, "query_coordinates", None, None


def _build_indicators_response(
    *,
    hist_env: WeatherFetchEnvelope,
    fc_env: WeatherFetchEnvelope,
    crop_code: str | None,
    stage_code: str | None,
) -> ClimateIndicatorsResponse:
    calc = compute_climate_indicators(
        history_points=hist_env.series.daily,
        forecast_points=fc_env.series.daily,
        crop_code=crop_code,
        stage_code=stage_code,
        soil_moisture_available=(
            hist_env.series.soil_moisture_available or fc_env.series.soil_moisture_available
        ),
    )
    return ClimateIndicatorsResponse(
        crop_code=calc.crop_code,
        heat_threshold_c=calc.heat_threshold_c,
        mean_temp_c=calc.mean_temp_c,
        max_temp_c=calc.max_temp_c,
        heat_stress_days=calc.heat_stress_days,
        heat_risk_level=calc.heat_risk_level,
        heat_risk_summary=calc.heat_risk_summary,
        recent_rainfall_mm=calc.recent_rainfall_mm,
        forecast_rainfall_mm=calc.forecast_rainfall_mm,
        max_daily_rainfall_mm=calc.max_daily_rainfall_mm,
        dry_spell_days=calc.dry_spell_days,
        heavy_rain_days=calc.heavy_rain_days,
        drought_risk_level=calc.drought_risk_level,
        drought_risk_summary=calc.drought_risk_summary,
        mean_humidity_pct=calc.mean_humidity_pct,
        high_humidity_days=calc.high_humidity_days,
        humidity_advisory_note=calc.humidity_advisory_note,
        mean_soil_moisture=calc.mean_soil_moisture,
        soil_moisture_available=calc.soil_moisture_available,
        soil_moisture_note=calc.soil_moisture_note,
        limitations=calc.limitations,
        recommendations=[
            WeatherAwareRecommendationItem(
                code=r.code,
                priority=r.priority,
                title=r.title,
                body=r.body,
                safety_checked=r.safety_checked,
                basis=r.basis,
            )
            for r in calc.recommendations
        ],
        forecast_metadata=_to_metadata_resp(fc_env),
        history_metadata=_to_metadata_resp(hist_env),
        contains_simulated=(hist_env.contains_simulated or fc_env.contains_simulated),
    )


@router.get("/forecast", response_model=WeatherForecastResponse)
def get_weather_forecast(
    request: Request,
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    field_id: UUID | None = Query(default=None),
    days: int = Query(default=7, ge=1, le=14),
    force_refresh: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> WeatherForecastResponse:
    enforce_rate_limit(
        request.app.state.cache, f"climate:{auth.user.id}", max_attempts=60, window_seconds=300
    )
    resolved_lat, resolved_lon, _src, _field, _farm = _resolve_coordinates(
        db, auth, lat=lat, lon=lon, field_id=field_id
    )
    cfg = request.app.state.settings
    try:
        env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="FORECAST",
            days=days,
            fresh_ttl_seconds=cfg.weather_forecast_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
            force_refresh=force_refresh,
        )
    except ClimateUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return WeatherForecastResponse(
        metadata=_to_metadata_resp(env),
        days_requested=days,
        daily=[_to_daily_resp(p) for p in env.series.daily],
        contains_simulated=env.contains_simulated,
    )


@router.get("/history", response_model=WeatherHistoryResponse)
def get_weather_history(
    request: Request,
    start_date: date = Query(...),
    end_date: date = Query(...),
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    field_id: UUID | None = Query(default=None),
    force_refresh: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> WeatherHistoryResponse:
    if start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be less than or equal to end_date.",
        )
    if (end_date - start_date).days > 90:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Historical weather window cannot exceed 90 days per request.",
        )
    if end_date > datetime.now(UTC).date():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date cannot be in the future for historical weather queries.",
        )

    enforce_rate_limit(
        request.app.state.cache, f"climate:{auth.user.id}", max_attempts=60, window_seconds=300
    )
    resolved_lat, resolved_lon, _src, _field, _farm = _resolve_coordinates(
        db, auth, lat=lat, lon=lon, field_id=field_id
    )
    cfg = request.app.state.settings
    try:
        env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="HISTORICAL",
            start_date=start_date,
            end_date=end_date,
            fresh_ttl_seconds=cfg.weather_history_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
            force_refresh=force_refresh,
        )
    except ClimateUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return WeatherHistoryResponse(
        metadata=_to_metadata_resp(env),
        start_date=start_date,
        end_date=end_date,
        daily=[_to_daily_resp(p) for p in env.series.daily],
        contains_simulated=env.contains_simulated,
    )


@router.get("/indicators", response_model=ClimateIndicatorsResponse)
def get_climate_indicators(
    request: Request,
    lat: float | None = Query(default=None, ge=-90.0, le=90.0),
    lon: float | None = Query(default=None, ge=-180.0, le=180.0),
    field_id: UUID | None = Query(default=None),
    crop_code: str | None = Query(default=None, max_length=32),
    history_days: int = Query(default=14, ge=3, le=30),
    forecast_days: int = Query(default=7, ge=1, le=14),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ClimateIndicatorsResponse:
    enforce_rate_limit(
        request.app.state.cache, f"climate:{auth.user.id}", max_attempts=60, window_seconds=300
    )
    resolved_lat, resolved_lon, _src, _field, _farm = _resolve_coordinates(
        db, auth, lat=lat, lon=lon, field_id=field_id
    )
    cfg = request.app.state.settings
    today = datetime.now(UTC).date()
    end_hist = today - timedelta(days=1)
    start_hist = end_hist - timedelta(days=history_days - 1)

    try:
        hist_env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="HISTORICAL",
            start_date=start_hist,
            end_date=end_hist,
            fresh_ttl_seconds=cfg.weather_history_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
        )
        fc_env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="FORECAST",
            days=forecast_days,
            fresh_ttl_seconds=cfg.weather_forecast_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
        )
    except ClimateUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    return _build_indicators_response(
        hist_env=hist_env, fc_env=fc_env, crop_code=crop_code, stage_code=None
    )


@router.get("/fields/{field_id}/summary", response_model=FieldClimateSummaryResponse)
def get_field_climate_summary(
    field_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldClimateSummaryResponse:
    enforce_rate_limit(
        request.app.state.cache, f"climate:{auth.user.id}", max_attempts=60, window_seconds=300
    )
    resolved_lat, resolved_lon, coord_src, field, farm = _resolve_coordinates(
        db, auth, lat=None, lon=None, field_id=field_id
    )
    assert field is not None and farm is not None

    active_cycle = db.scalar(
        sa.select(CropCycle)
        .where(CropCycle.field_id == field.id, CropCycle.status == "ACTIVE")
        .order_by(CropCycle.planting_date.desc())
        .limit(1)
    )
    stage_resp: GrowthStageContextResponse | None = None
    crop_code: str | None = None
    stage_code: str | None = None
    if active_cycle is not None:
        crop = db.get(Crop, active_cycle.crop_id)
        if crop is not None:
            crop_code = crop.code
            ctx = resolve_growth_stage_context(
                db, crop, farm.country_code, active_cycle, datetime.now(UTC).date()
            )
            stage_code = ctx.stage_code
            stage_resp = GrowthStageContextResponse(
                crop_code=ctx.crop_code,
                crop_name=ctx.crop_name,
                crop_cycle_id=ctx.crop_cycle_id,
                planting_date=ctx.planting_date,
                days_after_planting=ctx.days_after_planting,
                stage_code=ctx.stage_code,
                stage_name=ctx.stage_name,
                calendar_attribution=ctx.calendar_attribution,
                context_note=ctx.context_note,
            )

    cfg = request.app.state.settings
    today = datetime.now(UTC).date()
    end_hist = today - timedelta(days=1)
    start_hist = end_hist - timedelta(days=13)

    try:
        hist_env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="HISTORICAL",
            start_date=start_hist,
            end_date=end_hist,
            fresh_ttl_seconds=cfg.weather_history_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
        )
        fc_env = fetch_weather_with_fallback(
            providers=request.app.state.weather_providers,
            cache=request.app.state.cache,
            db=db,
            lat=resolved_lat,
            lon=resolved_lon,
            data_type="FORECAST",
            days=7,
            fresh_ttl_seconds=cfg.weather_forecast_cache_ttl_seconds,
            stale_max_age_seconds=cfg.weather_stale_max_age_seconds,
        )
    except ClimateUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    loc_hash = compute_location_hash(resolved_lat, resolved_lon)
    station_count = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(WeatherObservation)
            .where(
                WeatherObservation.location_hash == loc_hash,
                WeatherObservation.data_type == "STATION_OBSERVED",
            )
        )
        or 0
    )

    indicators = _build_indicators_response(
        hist_env=hist_env, fc_env=fc_env, crop_code=crop_code, stage_code=stage_code
    )
    return FieldClimateSummaryResponse(
        field_id=field.id,
        farm_id=farm.id,
        organization_id=farm.organization_id,
        field_name=field.name,
        coordinate_source=coord_src,
        active_growth_stage=stage_resp,
        indicators=indicators,
        forecast_preview=[_to_daily_resp(p) for p in fc_env.series.daily[:7]],
        station_observations_count=station_count,
        contains_simulated=(field.is_simulated or indicators.contains_simulated),
    )


@router.post(
    "/observations/ingest",
    response_model=StationWeatherObservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_station_weather_observation(
    payload: StationWeatherIngestRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> StationWeatherObservationResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "observations:write", write=True)
    coords = extract_field_coordinates(field, farm)
    if coords is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Field and parent farm have no geographic coordinates configured.",
        )

    grid_lat, grid_lon = round(coords[0], 2), round(coords[1], 2)
    loc_hash = compute_location_hash(grid_lat, grid_lon)
    obs_dt = (
        payload.observed_at.replace(tzinfo=UTC)
        if payload.observed_at.tzinfo is None
        else payload.observed_at.astimezone(UTC)
    )
    row = WeatherObservation(
        location_hash=loc_hash,
        location=f"SRID=4326;POINT({grid_lon:.2f} {grid_lat:.2f})",
        provider_name=payload.provider_name.strip(),
        data_type="STATION_OBSERVED",
        observed_at=obs_dt,
        temp_c=payload.temp_c,
        humidity_pct=payload.humidity_pct,
        rainfall_mm=payload.rainfall_mm,
        wind_speed_ms=payload.wind_speed_ms,
        soil_moisture=payload.soil_moisture,
        quality_flags={"source": "station_ingest"},
    )
    db.add(row)
    db.flush()

    if payload.notes:
        db.add(
            EnvironmentalRecord(
                organization_id=farm.organization_id,
                field_id=field.id,
                record_type="STATION_WEATHER_NOTE",
                source_name=row.provider_name,
                payload={"notes": payload.notes.strip(), "weather_observation_id": str(row.id)},
                recorded_at=obs_dt,
            )
        )

    record_audit_event(
        db,
        action="climate.observations.ingest",
        resource_type="weather_observation",
        resource_id=row.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"field_id": str(field.id), "provider_name": row.provider_name},
    )
    db.commit()
    db.refresh(row)
    return StationWeatherObservationResponse(
        id=row.id,
        location_hash=row.location_hash,
        provider_name=row.provider_name,
        data_type=row.data_type,
        observed_at=row.observed_at,
        temp_c=row.temp_c,
        humidity_pct=row.humidity_pct,
        rainfall_mm=row.rainfall_mm,
        wind_speed_ms=row.wind_speed_ms,
        soil_moisture=row.soil_moisture,
        retrieved_at=row.retrieved_at,
        is_simulated=row.is_simulated,
    )
