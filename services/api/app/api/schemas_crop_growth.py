"""Pydantic v2 schemas for /api/v1/crop-growth endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.api.schemas_plant_health import GrowthStageContextResponse
from app.core.schemas import GrowthObservationSource, ProvenanceClass


class GrowthRecordCreateRequest(BaseModel):
    crop_cycle_id: UUID
    stage_code: str = Field(min_length=2, max_length=32)
    stage_label: str = Field(min_length=2, max_length=120)
    observed_height_cm: float | None = Field(default=None, ge=0.0, le=600.0)
    health_note: str | None = Field(default=None, max_length=2000)
    source: GrowthObservationSource = GrowthObservationSource.FARMER
    observed_at: datetime | None = None
    is_simulated: bool = False


class GrowthRecordResponse(BaseModel):
    id: UUID
    organization_id: UUID
    crop_cycle_id: UUID
    field_id: UUID
    stage_code: str
    stage_label: str
    days_after_planting: int
    observed_height_cm: float | None = None
    health_note: str | None = None
    source: str
    source_kind: Literal["FIELD_OBSERVED", "SATELLITE_PROXY"]
    provenance_class: ProvenanceClass
    recorded_by: UUID
    observed_at: datetime
    is_simulated: bool = False


class HarvestRecordRequest(BaseModel):
    actual_harvest_date: date
    yield_kg: float | None = Field(default=None, ge=0.0, le=5000000.0)
    notes: str | None = Field(default=None, max_length=2000)


class HarvestRecordResponse(BaseModel):
    crop_cycle_id: UUID
    field_id: UUID
    crop_code: str
    planting_date: date
    actual_harvest_date: date
    cycle_duration_days: int
    status: str
    yield_kg: float | None = None
    field_area_ha: float | None = None
    yield_t_per_ha: float | None = None
    is_simulated: bool = False


class CalendarMilestoneItem(BaseModel):
    stage_code: str
    stage_name: str
    start_day_offset: int
    end_day_offset: int
    expected_start_date: date
    expected_end_date: date
    source_attribution: str


class GrowthTimelineEvent(BaseModel):
    event_type: Literal[
        "PLANTING", "GROWTH_OBSERVATION", "FIELD_ACTIVITY", "VEGETATION_PROXY", "HARVEST"
    ]
    id: str
    occurred_at: datetime
    days_after_planting: int
    source_kind: Literal["FIELD_OBSERVED", "SATELLITE_PROXY", "CALENDAR_REFERENCE"]
    provenance_class: ProvenanceClass
    title: str
    summary: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    is_simulated: bool = False


class CycleGrowthTimelineResponse(BaseModel):
    crop_cycle_id: UUID
    field_id: UUID
    farm_id: UUID
    organization_id: UUID
    crop_code: str
    crop_name: str
    variety: str | None = None
    status: str
    planting_date: date
    expected_harvest_date: date | None = None
    actual_harvest_date: date | None = None
    days_since_planting: int
    yield_kg: float | None = None
    yield_t_per_ha: float | None = None
    expected_calendar_stage: GrowthStageContextResponse | None = None
    latest_field_stage_code: str | None = None
    stage_alignment_status: str
    calendar_milestones: list[CalendarMilestoneItem]
    events: list[GrowthTimelineEvent]
    phenology_disclaimer: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False


class GrowthAnomalyItem(BaseModel):
    code: str
    severity: Literal["LOW", "MODERATE", "HIGH"]
    source_kind: Literal["FIELD_OBSERVED", "SATELLITE_PROXY", "CALENDAR_REFERENCE"]
    provenance_class: ProvenanceClass
    title: str
    detail: str
    disclaimer_code: str | None = None


class CycleGrowthAnomaliesResponse(BaseModel):
    crop_cycle_id: UUID
    field_id: UUID
    crop_code: str
    overall_status: Literal["NORMAL", "WATCH", "ANOMALY_DETECTED"]
    stage_alignment_status: str
    field_observations_count: int
    satellite_observations_count: int
    anomalies: list[GrowthAnomalyItem]
    phenology_disclaimer: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False
