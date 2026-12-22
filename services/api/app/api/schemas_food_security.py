"""Pydantic v2 contracts for /api/v1/institutions and /api/v1/reports."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import ReportFormat, ReportType, VulnerabilityLevel


class RegionalIndicatorResponse(BaseModel):
    region_code: str
    country_code: str
    admin_region: str
    k_anonymity_threshold: int
    k_anonymity_suppressed: bool
    suppression_reason: str | None = None
    distinct_farms_count: int | None = None
    field_count: int | None = None
    active_cycles_count: int | None = None
    harvested_cycles_count: int | None = None
    mean_yield_t_per_ha: float | None = None
    confirmed_diagnoses_count: int | None = None
    unconfirmed_observations_count: int | None = None
    high_severity_diagnoses_count: int | None = None
    pest_reports_30d: int | None = None
    high_pest_risk_fields: int | None = None
    mean_ndvi_scl_passed: float | None = None
    ndvi_anomaly_fields: int | None = None
    mean_temp_c: float | None = None
    recent_rainfall_mm: float | None = None
    vulnerability_score: float | None = None
    vulnerability_level: VulnerabilityLevel
    contributing_factors: list[str] = Field(default_factory=list)
    coarse_centroid: dict[str, Any] | None = None
    provenance_breakdown: dict[str, str] = Field(default_factory=dict)
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False


class InstitutionalOverviewResponse(BaseModel):
    authorized_organizations_count: int
    k_anonymity_threshold: int
    overview_suppressed: bool
    suppression_reason: str | None = None
    total_distinct_farms: int | None = None
    total_fields: int | None = None
    total_active_cycles: int | None = None
    total_confirmed_diagnoses: int | None = None
    total_unconfirmed_observations: int | None = None
    total_pest_reports_30d: int | None = None
    regions_total: int
    regions_released: int
    regions_suppressed: int
    highest_vulnerability_level: VulnerabilityLevel
    provenance_summary: dict[str, str]
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False
    simulated_data_banner: str | None = None


class RegionalIndicatorsListResponse(BaseModel):
    k_anonymity_threshold: int
    total_regions: int
    suppressed_regions_count: int
    released_regions_count: int
    regions: list[RegionalIndicatorResponse]
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False
    simulated_data_banner: str | None = None


class VulnerabilityMapResponse(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    k_anonymity_threshold: int
    released_regions_count: int
    suppressed_regions_count: int
    features: list[dict[str, Any]]
    engine_version: str
    is_ml_model: bool = False
    limitations: str
    non_diagnostic_disclaimer: str
    contains_simulated: bool = False
    simulated_data_banner: str | None = None


class InstitutionalGrantCreateRequest(BaseModel):
    grantor_org_id: UUID
    grantee_org_id: UUID
    scope: Literal["AGGREGATED_ONLY", "DEIDENTIFIED_RESEARCH"] = "AGGREGATED_ONLY"
    purpose: str = Field(min_length=5, max_length=1000)
    expires_at: datetime


class ReportGenerateRequest(BaseModel):
    organization_id: UUID
    report_type: ReportType = ReportType.REGIONAL_FOOD_SECURITY
    format: ReportFormat = ReportFormat.JSON
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    include_simulated: bool = False


class ReportResponse(BaseModel):
    id: UUID
    organization_id: UUID
    created_by: UUID
    report_type: str
    format: str
    scope_filters: dict[str, Any]
    status: Literal["READY", "PENDING"]
    contains_simulated: bool
    simulated_data_banner: str | None = None
    created_at: datetime


class ReportStatusResponse(BaseModel):
    id: UUID
    organization_id: UUID
    report_type: str
    format: str
    status: Literal["READY", "PENDING"]
    contains_simulated: bool
    created_at: datetime


class ReportDownloadResponse(BaseModel):
    id: UUID
    format: str
    download_url: str
    expires_in_seconds: int
    contains_simulated: bool
    simulated_data_banner: str | None = None