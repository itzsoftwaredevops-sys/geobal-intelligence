"""Pydantic v2 schemas for /api/v1/pest-risk and /api/v1/alerts."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import ClimateRiskLevel, PestIncidenceLevel, ProvenanceClass


class PestProfileResponse(BaseModel):
    pest_code: str
    common_name: str
    scientific_name: str
    applicable_crops: list[str]
    susceptible_stages: list[str]
    optimal_temp_min_c: float
    optimal_temp_max_c: float
    optimal_humidity_min_pct: float
    optimal_humidity_max_pct: float
    dry_spell_favored: bool
    scouting_guidance: str
    reference_note: str


class PestReportCreateRequest(BaseModel):
    field_id: UUID
    crop_cycle_id: UUID | None = None
    pest_code: str = Field(min_length=2, max_length=80)
    incidence_level: PestIncidenceLevel
    count_per_plot: int | None = Field(default=None, ge=0, le=100000)
    location: dict[str, Any] | None = None
    observed_at: datetime | None = None
    is_simulated: bool = False


class PestReportResponse(BaseModel):
    id: UUID
    organization_id: UUID
    field_id: UUID
    crop_cycle_id: UUID | None = None
    pest_code: str
    incidence_level: PestIncidenceLevel
    count_per_plot: int | None = None
    location: dict[str, Any] | None = None
    reporter_id: UUID
    observed_at: datetime
    verified_by: UUID | None = None
    is_verified: bool
    is_simulated: bool = False


class PestRiskAssessRequest(BaseModel):
    field_id: UUID
    pest_code: str | None = Field(default=None, max_length=80)
    trigger_alert: bool = True
    valid_days: int = Field(default=7, ge=1, le=30)


class RiskAssessmentResponse(BaseModel):
    id: UUID
    organization_id: UUID | None = None
    region_code: str
    field_id: UUID | None = None
    risk_domain: str
    risk_level: ClimateRiskLevel
    score: float | None = None
    confidence: float | None = None
    provenance_class: ProvenanceClass
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    contributing_factors: list[str] = Field(default_factory=list)
    recommended_action: str | None = None
    alert_id: UUID | None = None
    valid_from: datetime
    valid_to: datetime | None = None
    contains_simulated: bool = False


class RegionalPestRiskCell(BaseModel):
    region_code: str
    total_reports_30d: int
    verified_reports_30d: int
    affected_fields_count: int
    highest_risk_level: ClimateRiskLevel
    latest_score: float | None = None
    active_alerts_count: int
    provenance_class: ProvenanceClass
    engine_version: str
    limitations: str
    contains_simulated: bool = False


class RegionalPestRiskResponse(BaseModel):
    organization_id: UUID | None = None
    regions: list[RegionalPestRiskCell]
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    contains_simulated: bool = False


class AlertResponse(BaseModel):
    id: UUID
    organization_id: UUID | None = None
    severity: str
    category: str
    title: str
    message: str
    source_risk_id: UUID | None = None
    issued_at: datetime
    expires_at: datetime | None = None
    acknowledged: bool = False
    acknowledged_at: datetime | None = None
    is_simulated: bool = False


class AlertAcknowledgeResponse(BaseModel):
    alert_id: UUID
    notification_id: UUID
    status: str
    read_at: datetime
