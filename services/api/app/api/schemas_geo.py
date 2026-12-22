"""Pydantic v2 schemas for /api/v1/geo endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import VegetationIndexType


class BandSamplesInput(BaseModel):
    b02: list[float] = Field(min_length=1, max_length=50000)
    b04: list[float] = Field(min_length=1, max_length=50000)
    b08: list[float] = Field(min_length=1, max_length=50000)
    b11: list[float] = Field(min_length=1, max_length=50000)
    scl: list[int] = Field(min_length=1, max_length=50000)


class SatelliteSceneIngestRequest(BaseModel):
    provider_name: str = Field(min_length=2, max_length=80)
    scene_id: str = Field(min_length=2, max_length=160)
    sensor: str = Field(default="Sentinel-2 L2A", min_length=2, max_length=64)
    acquired_at: datetime
    cloud_cover_pct: float = Field(ge=0.0, le=100.0)
    attribution: str = Field(min_length=2, max_length=500)
    band_samples: BandSamplesInput | None = None
    raster_object_key: str | None = Field(default=None, max_length=512)
    is_simulated: bool = False


class SatelliteObservationResponse(BaseModel):
    id: UUID
    field_id: UUID
    provider_name: str
    scene_id: str
    sensor: str
    acquired_at: datetime
    cloud_cover_pct: float
    scl_quality_passed: bool
    raster_object_key: str | None = None
    bbox: dict[str, Any] | None = None
    attribution: str
    is_simulated: bool = False


class VegetationIndexResponse(BaseModel):
    id: UUID
    satellite_observation_id: UUID
    field_id: UUID
    index_type: VegetationIndexType
    formula: str
    mean_val: float | None = None
    median_val: float | None = None
    min_val: float | None = None
    max_val: float | None = None
    valid_pixel_pct: float
    cloud_cover_pct: float
    sensor: str
    acquired_at: datetime
    attribution: str
    anomaly_flag: bool
    disclaimer_code: str
    disclaimer_text: str
    computed_at: datetime
    is_simulated: bool = False


class VegetationTrendSummary(BaseModel):
    index_type: VegetationIndexType
    formula: str
    valid_observation_count: int
    latest_value: float | None = None
    baseline_mean: float | None = None
    delta_from_baseline: float | None = None
    z_score: float | None = None
    baseline_status: str
    anomaly_detected: bool
    disclaimer_code: str
    disclaimer_text: str


class FieldVegetationTrendsResponse(BaseModel):
    field_id: UUID
    index_type: VegetationIndexType
    summary: VegetationTrendSummary
    points: list[VegetationIndexResponse]
    contains_simulated: bool = False


class GeoSyncRequest(BaseModel):
    start_date: date
    end_date: date
    max_cloud_cover_pct: float = Field(default=40.0, ge=0.0, le=100.0)


class GeoSyncResponse(BaseModel):
    field_id: UUID
    provider_name: str
    scenes_fetched: int
    scenes_passed_scl: int
    indices_created: int
    attribution: str
    disclaimer_code: str
    disclaimer_text: str
    observations: list[SatelliteObservationResponse]


class SatelliteSceneIngestResponse(BaseModel):
    observation: SatelliteObservationResponse
    indices_created: int
    indices: list[VegetationIndexResponse]
    rejection_reason: str | None = None
    disclaimer_code: str
    disclaimer_text: str


class FieldComparisonItem(BaseModel):
    field_id: UUID
    farm_id: UUID
    field_name: str
    computed_area_ha: float | None = None
    latest_acquired_at: datetime | None = None
    cloud_cover_pct: float | None = None
    valid_pixel_pct: float | None = None
    ndvi_mean: float | None = None
    evi_mean: float | None = None
    ndwi_mean: float | None = None
    anomaly_flag: bool = False
    attribution: str | None = None
    is_simulated: bool = False


class FieldComparisonResponse(BaseModel):
    disclaimer_code: str
    disclaimer_text: str
    fields: list[FieldComparisonItem]
    contains_simulated: bool = False


class NdviLayerFeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[dict[str, Any]]
    metadata: dict[str, Any]
