"""Pydantic v2 schemas for farms, fields, crops, cycles, activities, observations, and images."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import CropVisionStatus

FarmAccessLevel = Literal["OWNER", "MANAGER", "VIEWER"]
SyncSource = Literal["ONLINE", "OFFLINE_QUEUE"]
ActivityType = Literal[
    "PLANTING", "WEEDING", "IRRIGATION", "FERTILIZATION", "SCOUTING", "HARVEST", "OTHER"
]


class GeometryValidateRequest(BaseModel):
    geometry: dict[str, Any]


class GeometryValidateResponse(BaseModel):
    valid: bool
    geometry_type: str | None
    vertex_count: int
    computed_area_ha: float | None
    area_review_required: bool
    errors: list[str]


class FarmCreateRequest(BaseModel):
    organization_id: UUID
    name: str = Field(min_length=2, max_length=200)
    country_code: str = Field(min_length=2, max_length=2, pattern=r"^[A-Z]{2}$")
    admin_region: str = Field(min_length=1, max_length=120)
    centroid: dict[str, Any] | None = None
    total_area_ha: float | None = Field(default=None, gt=0)


class FarmUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    admin_region: str | None = Field(default=None, min_length=1, max_length=120)
    centroid: dict[str, Any] | None = None
    total_area_ha: float | None = Field(default=None, gt=0)


class FarmResponse(BaseModel):
    id: UUID
    organization_id: UUID
    owner_user_id: UUID
    name: str
    country_code: str
    admin_region: str
    centroid: dict[str, Any] | None
    total_area_ha: float | None
    is_simulated: bool
    created_at: datetime
    updated_at: datetime


class FarmMemberAddRequest(BaseModel):
    user_id: UUID
    access_level: FarmAccessLevel = "MANAGER"


class FarmMemberResponse(BaseModel):
    id: UUID
    farm_id: UUID
    user_id: UUID
    access_level: str
    granted_by: UUID | None
    created_at: datetime


class FieldCreateRequest(BaseModel):
    farm_id: UUID
    name: str = Field(min_length=1, max_length=200)
    boundary: dict[str, Any] | None = None
    location_point: dict[str, Any] | None = None
    soil_type: str | None = Field(default=None, max_length=64)
    irrigation_type: str | None = Field(default=None, max_length=64)


class FieldUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    boundary: dict[str, Any] | None = None
    location_point: dict[str, Any] | None = None
    soil_type: str | None = Field(default=None, max_length=64)
    irrigation_type: str | None = Field(default=None, max_length=64)


class FieldResponse(BaseModel):
    id: UUID
    organization_id: UUID
    farm_id: UUID
    name: str
    boundary: dict[str, Any] | None
    location_point: dict[str, Any] | None
    computed_area_ha: float | None
    area_review_required: bool = False
    soil_type: str | None
    irrigation_type: str | None
    is_simulated: bool
    created_at: datetime


class CropCatalogResponse(BaseModel):
    id: UUID
    code: str
    common_name: str
    scientific_name: str
    localized_names: dict[str, str]
    active: bool


class CropCalendarResponse(BaseModel):
    id: UUID
    country_code: str
    region: str
    crop_id: UUID
    crop_code: str
    stage_code: str
    stage_name: str
    start_day_offset: int
    end_day_offset: int
    source_attribution: str


class CropCycleCreateRequest(BaseModel):
    field_id: UUID
    crop_code: str = Field(min_length=2, max_length=32)
    variety: str | None = Field(default=None, max_length=120)
    planting_date: date
    expected_harvest_date: date | None = None


class CropCycleUpdateRequest(BaseModel):
    variety: str | None = Field(default=None, max_length=120)
    expected_harvest_date: date | None = None
    actual_harvest_date: date | None = None
    status: Literal["ACTIVE", "HARVESTED", "FAILED", "ARCHIVED"] | None = None
    yield_kg: float | None = Field(default=None, ge=0)


class CropCycleResponse(BaseModel):
    id: UUID
    organization_id: UUID
    field_id: UUID
    crop_id: UUID
    crop_code: str
    variety: str | None
    planting_date: date
    expected_harvest_date: date | None
    actual_harvest_date: date | None
    status: str
    yield_kg: float | None
    is_simulated: bool
    created_at: datetime


class FieldActivityCreateRequest(BaseModel):
    field_id: UUID
    crop_cycle_id: UUID | None = None
    activity_type: ActivityType
    input_details: dict[str, Any] = Field(default_factory=dict)
    performed_at: datetime | None = None
    notes: str | None = Field(default=None, max_length=1000)


class FieldActivityResponse(BaseModel):
    id: UUID
    organization_id: UUID
    field_id: UUID
    crop_cycle_id: UUID | None
    activity_type: str
    input_details: dict[str, Any]
    performed_by: UUID
    performed_at: datetime
    notes: str | None
    is_simulated: bool


class ObservationCreateRequest(BaseModel):
    field_id: UUID
    crop_cycle_id: UUID | None = None
    observed_at: datetime | None = None
    location: dict[str, Any] | None = None
    notes: str | None = Field(default=None, max_length=2000)
    sync_source: SyncSource = "ONLINE"


class CropImageResponse(BaseModel):
    id: UUID
    observation_id: UUID
    mime_type: str
    width_px: int
    height_px: int
    size_bytes: int
    sha256_hash: str
    quality_score: float | None = None
    quality_status: str
    quality_issues: list[str] = Field(default_factory=list)
    captured_at: datetime
    is_simulated: bool


class ObservationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    farm_id: UUID
    field_id: UUID
    crop_cycle_id: UUID | None
    submitted_by: UUID
    observed_at: datetime
    location: dict[str, Any] | None
    notes: str | None
    sync_source: str
    client_idempotency_key: str | None
    is_simulated: bool
    images: list[CropImageResponse] = Field(default_factory=list)
    created_at: datetime


class PresignedImageUrlResponse(BaseModel):
    image_id: UUID
    url: str
    expires_in_seconds: int


class AnalyzeObservationResponse(BaseModel):
    inference_record_id: UUID
    prediction_id: UUID | None = None
    observation_id: UUID
    status: CropVisionStatus = CropVisionStatus.NOT_TRAINED
    model_version: str = "none"
    predicted_label: str | None = None
    confidence: float | None = None
    calibrated_probabilities: dict[str, float] = Field(default_factory=dict)
    uncertainty_flags: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    quality_score: float | None = None
    quality_status: str | None = None
    quality_issues: list[str] = Field(default_factory=list)
    message: str
    executed_at: datetime
