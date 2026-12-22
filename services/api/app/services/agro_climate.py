"""AgroClimate orchestration: caching, fallback, risk indicators & safe recommendations."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.adapters.cache import CacheBackend
from app.adapters.weather import (
    DailyWeatherPoint,
    DataTypeKind,
    WeatherProvider,
    WeatherProviderError,
    WeatherSeriesResult,
)
from app.core.schemas import ClimateRiskLevel, ProvenanceClass
from app.db.models import Farm, Field, WeatherObservation
from app.services.geospatial import ewkt_to_geojson
from app.services.plant_health import validate_recommendation_safety

CROP_HEAT_THRESHOLDS_C: dict[str, float] = {
    "maize": 35.0,
    "rice": 35.0,
    "sorghum": 38.0,
}

CLIMATE_LIMITATIONS_NOTE = (
    "Gridded meteorological data (~1-10 km resolution) carries forecast uncertainty and may "
    "differ from plot-level microclimates. Pair indicators with field scouting before major action."
)

HUMIDITY_NON_DIAGNOSTIC_NOTE = (
    "Sustained high humidity (≥80%) indicates environmental conditions that can favor fungal "
    "or bacterial pathogens; it does NOT independently confirm crop disease."
)


class ClimateUnavailableError(RuntimeError):
    """Raised when live providers, cache, and persisted DB all lack usable weather data."""


@dataclass(frozen=True)
class WeatherFetchEnvelope:
    series: WeatherSeriesResult
    location_hash: str
    is_cached: bool
    is_stale: bool
    stale_reason: str | None
    fallback_used: bool
    fallback_reason: str | None
    provenance_class: ProvenanceClass
    contains_simulated: bool


@dataclass(frozen=True)
class WeatherRecommendationDraft:
    code: str
    priority: Literal["LOW", "MODERATE", "HIGH"]
    title: str
    body: str
    safety_checked: bool
    basis: str


@dataclass(frozen=True)
class ClimateIndicatorsResult:
    crop_code: str | None
    heat_threshold_c: float
    mean_temp_c: float | None
    max_temp_c: float | None
    heat_stress_days: int
    heat_risk_level: ClimateRiskLevel
    heat_risk_summary: str
    recent_rainfall_mm: float
    forecast_rainfall_mm: float
    max_daily_rainfall_mm: float
    dry_spell_days: int
    heavy_rain_days: int
    drought_risk_level: ClimateRiskLevel
    drought_risk_summary: str
    mean_humidity_pct: float | None
    high_humidity_days: int
    humidity_advisory_note: str
    mean_soil_moisture: float | None
    soil_moisture_available: bool
    soil_moisture_note: str
    limitations: str
    recommendations: list[WeatherRecommendationDraft]


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def compute_location_hash(lat: float, lon: float) -> str:
    """Privacy-preserving ~1.1 km grid cell SHA-256 hash using rounded EPSG:4326 coordinates."""
    key = f"{round(lat, 2):.2f},{round(lon, 2):.2f}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def extract_field_coordinates(field: Field, farm: Farm) -> tuple[float, float, str] | None:
    """Return (lat, lon, source_label) from field point, polygon mean, or farm centroid."""
    pt = ewkt_to_geojson(field.location_point)
    if pt and pt.get("type") == "Point":
        lon, lat = pt["coordinates"][0], pt["coordinates"][1]
        return float(lat), float(lon), "field_location_point"

    poly = ewkt_to_geojson(field.boundary)
    if poly and poly.get("type") == "Polygon":
        ring = poly.get("coordinates", [[]])[0]
        unique = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
        if unique:
            mean_lon = sum(float(c[0]) for c in unique) / len(unique)
            mean_lat = sum(float(c[1]) for c in unique) / len(unique)
            return mean_lat, mean_lon, "field_boundary_centroid"

    centroid = ewkt_to_geojson(farm.centroid)
    if centroid and centroid.get("type") == "Point":
        lon, lat = centroid["coordinates"][0], centroid["coordinates"][1]
        return float(lat), float(lon), "farm_centroid"

    return None


def _serialize_series(
    series: WeatherSeriesResult,
    *,
    fresh_ttl_seconds: int,
    stale_max_age_seconds: int,
    cached_at: datetime,
) -> str:
    retrieved = _ensure_utc(series.retrieved_at)
    anchor = _ensure_utc(cached_at)
    envelope = {
        "retrieved_at": retrieved.isoformat(),
        "expires_at": (anchor + timedelta(seconds=fresh_ttl_seconds)).isoformat(),
        "stale_until": (anchor + timedelta(seconds=stale_max_age_seconds)).isoformat(),
        "provider_name": series.provider_name,
        "attribution": series.attribution,
        "license_note": series.license_note,
        "data_type": series.data_type,
        "latitude": series.latitude,
        "longitude": series.longitude,
        "soil_moisture_available": series.soil_moisture_available,
        "daily": [
            {
                "observed_date": p.observed_date.isoformat(),
                "temp_min_c": p.temp_min_c,
                "temp_max_c": p.temp_max_c,
                "temp_mean_c": p.temp_mean_c,
                "humidity_pct": p.humidity_pct,
                "rainfall_mm": p.rainfall_mm,
                "wind_speed_ms": p.wind_speed_ms,
                "soil_moisture": p.soil_moisture,
                "quality_flags": p.quality_flags,
            }
            for p in series.daily
        ],
    }
    return json.dumps(envelope)


def _deserialize_cache_envelope(
    raw: str,
) -> tuple[WeatherSeriesResult, datetime, datetime] | None:
    try:
        data = json.loads(raw)
        expires_at = _ensure_utc(datetime.fromisoformat(str(data["expires_at"])))
        stale_until = _ensure_utc(datetime.fromisoformat(str(data["stale_until"])))
        retrieved_at = _ensure_utc(datetime.fromisoformat(str(data["retrieved_at"])))
        points = [
            DailyWeatherPoint(
                observed_date=date.fromisoformat(str(item["observed_date"])),
                temp_min_c=item.get("temp_min_c"),
                temp_max_c=item.get("temp_max_c"),
                temp_mean_c=item.get("temp_mean_c"),
                humidity_pct=item.get("humidity_pct"),
                rainfall_mm=item.get("rainfall_mm"),
                wind_speed_ms=item.get("wind_speed_ms"),
                soil_moisture=item.get("soil_moisture"),
                quality_flags=dict(item.get("quality_flags") or {}),
            )
            for item in data["daily"]
        ]
        series = WeatherSeriesResult(
            provider_name=str(data["provider_name"]),
            attribution=str(data["attribution"]),
            license_note=str(data.get("license_note", "")),
            data_type=data["data_type"],
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
            retrieved_at=retrieved_at,
            daily=points,
            soil_moisture_available=bool(data.get("soil_moisture_available", False)),
        )
        return series, expires_at, stale_until
    except (ValueError, KeyError, TypeError):
        return None


def _persist_weather_series(
    db: Session,
    series: WeatherSeriesResult,
    location_hash: str,
) -> None:
    point_ewkt = f"SRID=4326;POINT({series.longitude:.2f} {series.latitude:.2f})"
    for item in series.daily:
        obs_dt = datetime(
            item.observed_date.year,
            item.observed_date.month,
            item.observed_date.day,
            tzinfo=UTC,
        )
        stored_flags: dict[str, Any] = dict(item.quality_flags)
        stored_flags["temp_min_c"] = item.temp_min_c
        stored_flags["temp_max_c"] = item.temp_max_c
        stored_flags["attribution"] = series.attribution
        stored_flags["license_note"] = series.license_note
        temp_val = item.temp_mean_c if item.temp_mean_c is not None else item.temp_max_c

        existing = db.scalar(
            sa.select(WeatherObservation).where(
                WeatherObservation.location_hash == location_hash,
                WeatherObservation.data_type == series.data_type,
                WeatherObservation.provider_name == series.provider_name,
                WeatherObservation.observed_at == obs_dt,
            )
        )
        if existing is None:
            db.add(
                WeatherObservation(
                    location_hash=location_hash,
                    location=point_ewkt,
                    provider_name=series.provider_name,
                    data_type=series.data_type,
                    observed_at=obs_dt,
                    temp_c=temp_val,
                    humidity_pct=item.humidity_pct,
                    rainfall_mm=item.rainfall_mm,
                    wind_speed_ms=item.wind_speed_ms,
                    soil_moisture=item.soil_moisture,
                    quality_flags=stored_flags,
                    retrieved_at=_ensure_utc(series.retrieved_at),
                )
            )
        else:
            existing.temp_c = temp_val
            existing.humidity_pct = item.humidity_pct
            existing.rainfall_mm = item.rainfall_mm
            existing.wind_speed_ms = item.wind_speed_ms
            existing.soil_moisture = item.soil_moisture
            existing.quality_flags = stored_flags
            existing.retrieved_at = _ensure_utc(series.retrieved_at)
    db.commit()


def _load_db_fallback(
    db: Session,
    *,
    location_hash: str,
    data_type: DataTypeKind,
    grid_lat: float,
    grid_lon: float,
    start_date: date | None,
    end_date: date | None,
) -> tuple[WeatherSeriesResult, bool] | None:
    stmt = sa.select(WeatherObservation).where(
        WeatherObservation.location_hash == location_hash,
        WeatherObservation.data_type == data_type,
    )
    if start_date is not None:
        stmt = stmt.where(
            WeatherObservation.observed_at
            >= datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
        )
    if end_date is not None:
        stmt = stmt.where(
            WeatherObservation.observed_at
            <= datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=UTC)
        )
    rows = db.scalars(stmt.order_by(WeatherObservation.observed_at.asc())).all()
    if not rows:
        return None

    points: list[DailyWeatherPoint] = []
    soil_seen = False
    has_sim = False
    for row in rows:
        flags = dict(row.quality_flags or {})
        if row.is_simulated:
            has_sim = True
        if row.soil_moisture is not None:
            soil_seen = True
        t_min = flags.get("temp_min_c")
        t_max = flags.get("temp_max_c")
        points.append(
            DailyWeatherPoint(
                observed_date=_ensure_utc(row.observed_at).date(),
                temp_min_c=float(t_min) if isinstance(t_min, (int, float)) else None,
                temp_max_c=float(t_max) if isinstance(t_max, (int, float)) else row.temp_c,
                temp_mean_c=row.temp_c,
                humidity_pct=row.humidity_pct,
                rainfall_mm=row.rainfall_mm,
                wind_speed_ms=row.wind_speed_ms,
                soil_moisture=row.soil_moisture,
                quality_flags={
                    k: v
                    for k, v in flags.items()
                    if k not in {"temp_min_c", "temp_max_c", "attribution", "license_note"}
                },
            )
        )

    latest = max(rows, key=lambda r: _ensure_utc(r.retrieved_at))
    latest_flags = dict(latest.quality_flags or {})
    series = WeatherSeriesResult(
        provider_name=latest.provider_name,
        attribution=str(latest_flags.get("attribution") or latest.provider_name),
        license_note=str(latest_flags.get("license_note") or ""),
        data_type=data_type,
        latitude=grid_lat,
        longitude=grid_lon,
        retrieved_at=_ensure_utc(latest.retrieved_at),
        daily=points,
        soil_moisture_available=soil_seen,
    )
    return series, has_sim


def fetch_weather_with_fallback(
    *,
    providers: list[WeatherProvider],
    cache: CacheBackend,
    db: Session,
    lat: float,
    lon: float,
    data_type: DataTypeKind,
    days: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    fresh_ttl_seconds: int = 1800,
    stale_max_age_seconds: int = 86400,
    force_refresh: bool = False,
    now: datetime | None = None,
) -> WeatherFetchEnvelope:
    """Resolve weather from fresh cache -> live providers -> stale cache -> persisted DB."""
    current_time = _ensure_utc(now or datetime.now(UTC))
    grid_lat, grid_lon = round(lat, 2), round(lon, 2)
    loc_hash = compute_location_hash(grid_lat, grid_lon)
    range_key = (
        f"d{days}"
        if data_type == "FORECAST"
        else f"{start_date.isoformat() if start_date else ''}_"
        f"{end_date.isoformat() if end_date else ''}"
    )
    cache_key = f"climate:{data_type}:{loc_hash}:{range_key}"
    provenance = (
        ProvenanceClass.FORECAST if data_type == "FORECAST" else ProvenanceClass.OBSERVED
    )

    cached_raw = cache.get(cache_key)
    cached_parsed = _deserialize_cache_envelope(cached_raw) if cached_raw else None

    if not force_refresh and cached_parsed is not None:
        c_series, expires_at, _stale_until = cached_parsed
        if current_time <= expires_at:
            return WeatherFetchEnvelope(
                series=c_series,
                location_hash=loc_hash,
                is_cached=True,
                is_stale=False,
                stale_reason=None,
                fallback_used=False,
                fallback_reason=None,
                provenance_class=provenance,
                contains_simulated=False,
            )

    errors: list[str] = []
    for idx, provider in enumerate(providers):
        try:
            if data_type == "FORECAST":
                live_series = provider.fetch_forecast(grid_lat, grid_lon, days or 7)
            else:
                if start_date is None or end_date is None:
                    raise ValueError("start_date and end_date are required for HISTORICAL fetches")
                live_series = provider.fetch_history(grid_lat, grid_lon, start_date, end_date)
        except WeatherProviderError as exc:
            errors.append(str(exc))
            continue

        cache.set(
            cache_key,
            _serialize_series(
                live_series,
                fresh_ttl_seconds=fresh_ttl_seconds,
                stale_max_age_seconds=stale_max_age_seconds,
                cached_at=current_time,
            ),
            ttl_seconds=max(fresh_ttl_seconds, stale_max_age_seconds),
        )
        _persist_weather_series(db, live_series, loc_hash)
        return WeatherFetchEnvelope(
            series=live_series,
            location_hash=loc_hash,
            is_cached=False,
            is_stale=False,
            stale_reason=None,
            fallback_used=(idx > 0),
            fallback_reason="; ".join(errors) if idx > 0 else None,
            provenance_class=provenance,
            contains_simulated=False,
        )

    if cached_parsed is not None:
        c_series, _expires_at, stale_until = cached_parsed
        if current_time <= stale_until:
            return WeatherFetchEnvelope(
                series=c_series,
                location_hash=loc_hash,
                is_cached=True,
                is_stale=True,
                stale_reason=(
                    "Live weather providers unavailable; serving cached snapshot "
                    f"(retrieved {c_series.retrieved_at.isoformat()})."
                ),
                fallback_used=True,
                fallback_reason="; ".join(errors) if errors else "No live providers configured.",
                provenance_class=provenance,
                contains_simulated=False,
            )

    db_fallback = _load_db_fallback(
        db,
        location_hash=loc_hash,
        data_type=data_type,
        grid_lat=grid_lat,
        grid_lon=grid_lon,
        start_date=start_date,
        end_date=end_date,
    )
    if db_fallback is not None:
        fb_series, has_sim = db_fallback
        return WeatherFetchEnvelope(
            series=fb_series,
            location_hash=loc_hash,
            is_cached=True,
            is_stale=True,
            stale_reason=(
                "Live weather providers unavailable; serving persisted historical snapshot."
            ),
            fallback_used=True,
            fallback_reason="; ".join(errors) if errors else "No live providers configured.",
            provenance_class=ProvenanceClass.SIMULATED if has_sim else provenance,
            contains_simulated=has_sim,
        )

    detail = "; ".join(errors) if errors else "No weather providers configured."
    raise ClimateUnavailableError(
        f"Weather data is temporarily unavailable and no cached snapshot exists. ({detail})"
    )


def _longest_dry_spell(points: list[DailyWeatherPoint]) -> int:
    best = 0
    current = 0
    for pt in points:
        if pt.rainfall_mm is None:
            continue
        if pt.rainfall_mm < 1.0:
            current += 1
            if current > best:
                best = current
        else:
            current = 0
    return best


def generate_weather_recommendations(
    *,
    crop_code: str | None,
    stage_code: str | None,
    heat_risk_level: ClimateRiskLevel,
    drought_risk_level: ClimateRiskLevel,
    heavy_rain_days: int,
    high_humidity_days: int,
    max_wind_ms: float | None,
    dry_spell_days: int,
) -> list[WeatherRecommendationDraft]:
    """Generate safety-checked non-chemical weather-aware operational guidance."""
    drafts: list[tuple[str, Literal["LOW", "MODERATE", "HIGH"], str, str, str]] = []
    crop_label = crop_code.capitalize() if crop_code else "Crop"
    stage_note = f" during {stage_code}" if stage_code else ""

    if heat_risk_level in {ClimateRiskLevel.HIGH, ClimateRiskLevel.CRITICAL}:
        drafts.append(
            (
                "HEAT_STRESS_MITIGATION",
                "HIGH",
                f"Heat Stress Watch — {crop_label}",
                (
                    f"Elevated heat risk detected{stage_note}. Prioritize early-morning "
                    "scouting, avoid midday soil disturbance, and schedule supplemental "
                    "irrigation early or late in the day where available."
                ),
                f"heat_risk_level={heat_risk_level.value}",
            )
        )

    if drought_risk_level in {ClimateRiskLevel.HIGH, ClimateRiskLevel.CRITICAL}:
        drafts.append(
            (
                "DRY_SPELL_MOISTURE_CONSERVATION",
                "HIGH",
                f"Dry-Spell Soil Moisture Plan — {crop_label}",
                (
                    f"A {dry_spell_days}-day low-rainfall streak is indicated{stage_note}. "
                    "Retain surface mulch/residue, check soil moisture at root depth, and "
                    "coordinate with local extension before delaying fertilizer top-dressing."
                ),
                f"drought_risk_level={drought_risk_level.value};dry_spell_days={dry_spell_days}",
            )
        )

    if heavy_rain_days >= 1:
        drafts.append(
            (
                "HEAVY_RAIN_DRAINAGE_CHECK",
                "MODERATE",
                f"Heavy Rainfall & Drainage Advisory — {crop_label}",
                (
                    f"{heavy_rain_days} day(s) of heavy rain (≥25 mm) recorded or forecast. "
                    "Clear field drainage channels, monitor low-lying spots for waterlogging, "
                    "and inspect for nutrient leaching after storms."
                ),
                f"heavy_rain_days={heavy_rain_days}",
            )
        )

    if high_humidity_days >= 3:
        drafts.append(
            (
                "HIGH_HUMIDITY_SCOUTING",
                "MODERATE",
                f"High Humidity Scouting Prompt — {crop_label}",
                (
                    f"{high_humidity_days} day(s) with humidity ≥80% create conditions "
                    "favorable to foliar diseases. Increase visual scouting frequency; "
                    "do not apply treatments without confirmed diagnosis."
                ),
                f"high_humidity_days={high_humidity_days}",
            )
        )

    if max_wind_ms is not None and max_wind_ms >= 8.0:
        drafts.append(
            (
                "HIGH_WIND_FIELD_CAUTION",
                "LOW",
                "Windy Conditions Caution",
                (
                    f"Peak wind speeds reaching {max_wind_ms:.1f} m/s are expected. "
                    "Avoid foliar applications to prevent drift and inspect mature stalks "
                    "for lodging risk."
                ),
                f"max_wind_ms={max_wind_ms:.1f}",
            )
        )

    if not drafts:
        drafts.append(
            (
                "ROUTINE_MONITORING",
                "LOW",
                f"Routine Weather Monitoring — {crop_label}",
                (
                    "No acute heat, drought, or heavy-rainfall thresholds triggered. "
                    "Continue routine weekly field scouting and track updated forecasts."
                ),
                "within_normal_thresholds",
            )
        )

    results: list[WeatherRecommendationDraft] = []
    for code, priority, title, body, basis in drafts:
        check = validate_recommendation_safety(title, body, source_type="RULE_ENGINE")
        if not check.passed:  # pragma: no cover - defensive invariant
            raise ValueError(f"Weather recommendation failed safety check: {check.violations}")
        results.append(
            WeatherRecommendationDraft(
                code=code,
                priority=priority,
                title=title,
                body=body,
                safety_checked=True,
                basis=basis,
            )
        )
    return results


def compute_climate_indicators(
    *,
    history_points: list[DailyWeatherPoint],
    forecast_points: list[DailyWeatherPoint],
    crop_code: str | None = None,
    stage_code: str | None = None,
    soil_moisture_available: bool = False,
) -> ClimateIndicatorsResult:
    """Compute rainfall, heat, humidity, drought, and soil-moisture indicators."""
    norm_crop = crop_code.strip().lower() if crop_code else None
    threshold = CROP_HEAT_THRESHOLDS_C.get(norm_crop or "", 35.0)
    combined = sorted(
        history_points + forecast_points,
        key=lambda p: p.observed_date,
    )

    temps_mean: list[float] = []
    for p in combined:
        if p.temp_mean_c is not None:
            temps_mean.append(p.temp_mean_c)
        elif p.temp_max_c is not None:
            temps_mean.append(p.temp_max_c)
    temps_max = [p.temp_max_c for p in combined if p.temp_max_c is not None]
    humidities = [p.humidity_pct for p in combined if p.humidity_pct is not None]
    winds = [p.wind_speed_ms for p in combined if p.wind_speed_ms is not None]
    soils = [p.soil_moisture for p in combined if p.soil_moisture is not None]

    mean_temp = round(sum(temps_mean) / len(temps_mean), 2) if temps_mean else None
    max_temp = round(max(temps_max), 2) if temps_max else None
    heat_stress_days = sum(1 for t in temps_max if t >= threshold)

    if heat_stress_days >= 5 or (max_temp is not None and max_temp >= threshold + 4.0):
        heat_level = ClimateRiskLevel.CRITICAL
        heat_summary = (
            f"Critical heat stress: {heat_stress_days} day(s) ≥ {threshold:.1f}°C "
            f"(peak {max_temp:.1f}°C)."
        )
    elif heat_stress_days >= 3:
        heat_level = ClimateRiskLevel.HIGH
        heat_summary = f"High heat risk: {heat_stress_days} day(s) ≥ {threshold:.1f}°C."
    elif heat_stress_days >= 1:
        heat_level = ClimateRiskLevel.MODERATE
        heat_summary = f"Moderate heat risk: {heat_stress_days} day(s) ≥ {threshold:.1f}°C."
    else:
        heat_level = ClimateRiskLevel.LOW
        heat_summary = f"Low heat risk: peak temperatures remain below {threshold:.1f}°C."

    recent_rain = round(sum(p.rainfall_mm or 0.0 for p in history_points), 2)
    forecast_rain = round(sum(p.rainfall_mm or 0.0 for p in forecast_points), 2)
    all_rains = [p.rainfall_mm for p in combined if p.rainfall_mm is not None]
    max_daily_rain = round(max(all_rains), 2) if all_rains else 0.0
    heavy_rain_days = sum(1 for r in all_rains if r >= 25.0)
    dry_spell = _longest_dry_spell(combined)

    mean_soil = round(sum(soils) / len(soils), 3) if soils else None
    soil_flag = soil_moisture_available or (mean_soil is not None)
    soil_note = (
        f"Mean volumetric soil moisture: {mean_soil:.3f} m³/m³."
        if soil_flag and mean_soil is not None
        else "Soil moisture telemetry unavailable from active weather provider."
    )

    total_rain = recent_rain + forecast_rain
    if dry_spell >= 14 or (dry_spell >= 10 and total_rain < 5.0):
        drought_level = ClimateRiskLevel.CRITICAL
        drought_summary = (
            f"Critical drought indicator: {dry_spell}-day dry spell, total rainfall "
            f"{total_rain:.1f} mm."
        )
    elif dry_spell >= 10 or (mean_soil is not None and mean_soil < 0.12 and dry_spell >= 6):
        drought_level = ClimateRiskLevel.HIGH
        drought_summary = (
            f"High drought indicator: {dry_spell}-day dry spell with low cumulative rainfall."
        )
    elif dry_spell >= 6:
        drought_level = ClimateRiskLevel.MODERATE
        drought_summary = f"Moderate dry spell: {dry_spell} consecutive days under 1 mm rain."
    else:
        drought_level = ClimateRiskLevel.LOW
        drought_summary = f"Low drought risk: longest dry spell is {dry_spell} day(s)."

    mean_hum = round(sum(humidities) / len(humidities), 1) if humidities else None
    high_hum_days = sum(1 for h in humidities if h >= 80.0)
    max_wind = max(winds) if winds else None

    recs = generate_weather_recommendations(
        crop_code=norm_crop,
        stage_code=stage_code,
        heat_risk_level=heat_level,
        drought_risk_level=drought_level,
        heavy_rain_days=heavy_rain_days,
        high_humidity_days=high_hum_days,
        max_wind_ms=max_wind,
        dry_spell_days=dry_spell,
    )

    return ClimateIndicatorsResult(
        crop_code=norm_crop,
        heat_threshold_c=threshold,
        mean_temp_c=mean_temp,
        max_temp_c=max_temp,
        heat_stress_days=heat_stress_days,
        heat_risk_level=heat_level,
        heat_risk_summary=heat_summary,
        recent_rainfall_mm=recent_rain,
        forecast_rainfall_mm=forecast_rain,
        max_daily_rainfall_mm=max_daily_rain,
        dry_spell_days=dry_spell,
        heavy_rain_days=heavy_rain_days,
        drought_risk_level=drought_level,
        drought_risk_summary=drought_summary,
        mean_humidity_pct=mean_hum,
        high_humidity_days=high_hum_days,
        humidity_advisory_note=HUMIDITY_NON_DIAGNOSTIC_NOTE,
        mean_soil_moisture=mean_soil,
        soil_moisture_available=soil_flag,
        soil_moisture_note=soil_note,
        limitations=CLIMATE_LIMITATIONS_NOTE,
        recommendations=recs,
    )
