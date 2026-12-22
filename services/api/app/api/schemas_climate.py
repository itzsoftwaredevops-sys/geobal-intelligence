"""Pydantic v2 schemas for /api/v1/climate endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.api.schemas_plant_health import GrowthStageContextResponse
from app.core.schemas import ClimateRiskLevel, ProvenanceClass


class DailyWeatherPointResponse(BaseModel):
    observed_date: date
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    temp_mean_c: float | None = None
    humidity_pct: float | None = None
    rainfall_mm: float | None = None
    wind_speed_ms: float | None = None
    soil_moisture: float | None = None
    quality_flags: dict[str, Any] = Field(default_factory=dict)


class WeatherMetadataResponse(BaseModel):
    provider: str
    attribution: str
    license_note: str
    retrieved_at: datetime
    is_cached: bool
    is_stale: bool
    stale_reason: str | None = None
    fallback_used: bool
    fallback_reason: str | None = None
    provenance_class: ProvenanceClass
    soil_moisture_available: bool
    location_hash: str
    grid_latitude: float
    grid_longitude: float


class WeatherForecastResponse(BaseModel):
    metadata: WeatherMetadataResponse
    days_requested: int
    daily: list[DailyWeatherPointResponse]
    contains_simulated: bool = False


class WeatherHistoryResponse(BaseModel):
    metadata: WeatherMetadataResponse
    start_date: date
    end_date: date
    daily: list[DailyWeatherPointResponse]
    contains_simulated: bool = False


class WeatherAwareRecommendationItem(BaseModel):
    code: str
    priority: Literal["LOW", "MODERATE", "HIGH"]
    title: str
    body: str
    safety_checked: bool
    basis: str


class ClimateIndicatorsResponse(BaseModel):
    crop_code: str | None = None
    heat_threshold_c: float
    mean_temp_c: float | None = None
    max_temp_c: float | None = None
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
    mean_humidity_pct: float | None = None
    high_humidity_days: int
    humidity_advisory_note: str
    mean_soil_moisture: float | None = None
    soil_moisture_available: bool
    soil_moisture_note: str
    limitations: str
    recommendations: list[WeatherAwareRecommendationItem]
    forecast_metadata: WeatherMetadataResponse
    history_metadata: WeatherMetadataResponse
    contains_simulated: bool = False


class FieldClimateSummaryResponse(BaseModel):
    field_id: UUID
    farm_id: UUID
    organization_id: UUID
    field_name: str
    coordinate_source: str
    active_growth_stage: GrowthStageContextResponse | None = None
    indicators: ClimateIndicatorsResponse
    forecast_preview: list[DailyWeatherPointResponse]
    station_observations_count: int
    contains_simulated: bool = False


class StationWeatherIngestRequest(BaseModel):
    field_id: UUID
    observed_at: datetime
    provider_name: str = Field(default="LOCAL_STATION", min_length=2, max_length=80)
    temp_c: float | None = Field(default=None, ge=-65.0, le=65.0)
    humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    rainfall_mm: float | None = Field(default=None, ge=0.0, le=1000.0)
    wind_speed_ms: float | None = Field(default=None, ge=0.0, le=120.0)
    soil_moisture: float | None = Field(default=None, ge=0.0, le=1.0)
    notes: str | None = Field(default=None, max_length=1000)


class StationWeatherObservationResponse(BaseModel):
    id: UUID
    location_hash: str
    provider_name: str
    data_type: str
    observed_at: datetime
    temp_c: float | None = None
    humidity_pct: float | None = None
    rainfall_mm: float | None = None
    wind_speed_ms: float | None = None
    soil_moisture: float | None = None
    retrieved_at: datetime
    is_simulated: bool = False
