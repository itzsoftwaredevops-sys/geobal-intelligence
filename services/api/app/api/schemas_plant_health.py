"""Pydantic v2 schemas for Diagnoses, Expert Reviews, Field Reports, and PlantHealth."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import (
    DiagnosisStatus,
    ExpertReviewDecision,
    ProvenanceClass,
    RecommendationSourceType,
    SeverityLevel,
)

SupportedLocale = Literal["en", "ha", "yo", "ig", "fr"]
AllowedFieldReportType = Literal[
    "SCOUTING",
    "SYMPTOM_FOLLOWUP",
    "TREATMENT_CHECK",
    "SOIL_NUTRIENT_CHECK",
    "HARVEST_HEALTH",
]


class GrowthStageContextResponse(BaseModel):
    crop_code: str
    crop_name: str
    crop_cycle_id: str | None = None
    planting_date: date | None = None
    days_after_planting: int | None = None
    stage_code: str | None = None
    stage_name: str | None = None
    calendar_attribution: str | None = None
    context_note: str


class ExpertReviewCreateRequest(BaseModel):
    decision: ExpertReviewDecision
    confirmed_condition_code: str | None = Field(default=None, max_length=80)
    severity_override: SeverityLevel | None = None
    notes: str | None = Field(default=None, max_length=4000)
    generate_guidance: bool = True
    language_code: SupportedLocale = "en"


class ExpertReviewResponse(BaseModel):
    id: UUID
    organization_id: UUID
    diagnosis_id: UUID
    reviewer_id: UUID
    decision: ExpertReviewDecision
    confirmed_condition_code: str | None = None
    severity_override: SeverityLevel | None = None
    notes: str | None = None
    reviewed_at: datetime


class RecommendationCreateRequest(BaseModel):
    diagnosis_id: UUID | None = None
    field_id: UUID | None = None
    source_type: RecommendationSourceType = RecommendationSourceType.KNOWLEDGE_BASE
    language_code: SupportedLocale = "en"
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=10, max_length=6000)


class RecommendationResponse(BaseModel):
    id: UUID
    organization_id: UUID
    diagnosis_id: UUID | None = None
    field_id: UUID | None = None
    source_type: str
    rule_version: str | None = None
    language_code: str
    title: str
    body: str
    requires_expert_review: bool
    safety_checked: bool
    is_approved: bool
    approved_by: UUID | None = None
    created_at: datetime


class DiagnosisCreateRequest(BaseModel):
    observation_id: UUID
    crop_code: str | None = Field(default=None, max_length=32)
    assessment_status: DiagnosisStatus = DiagnosisStatus.POSSIBLE_SYMPTOM
    condition_code: str | None = Field(default=None, max_length=80)
    severity_level: SeverityLevel = SeverityLevel.UNKNOWN
    nutrient_deficiency_flag: bool = False
    provenance_class: ProvenanceClass = ProvenanceClass.OBSERVED
    generate_draft_guidance: bool = True
    language_code: SupportedLocale = "en"


class DiagnosisUpdateRequest(BaseModel):
    condition_code: str | None = Field(default=None, max_length=80)
    severity_level: SeverityLevel | None = None
    nutrient_deficiency_flag: bool | None = None
    assessment_status: DiagnosisStatus | None = None


class DiagnosisResponse(BaseModel):
    id: UUID
    organization_id: UUID
    observation_id: UUID
    farm_id: UUID
    field_id: UUID
    crop_id: UUID
    crop_code: str
    crop_name: str
    assessment_status: DiagnosisStatus
    is_expert_confirmed: bool
    clinical_disclaimer: str
    condition_code: str | None = None
    severity_level: SeverityLevel
    nutrient_deficiency_flag: bool
    provenance_class: str
    review_count: int = 0
    growth_stage: GrowthStageContextResponse | None = None
    is_simulated: bool = False
    created_at: datetime


class DiagnosisDetailResponse(DiagnosisResponse):
    expert_reviews: list[ExpertReviewResponse] = Field(default_factory=list)
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
    latest_cropvision_status: str | None = None
    image_count: int = 0
    best_image_quality_score: float | None = None


class ReviewQueueItemResponse(DiagnosisResponse):
    farm_name: str
    field_name: str
    observation_notes: str | None = None
    observed_at: datetime
    image_count: int = 0
    best_image_quality_score: float | None = None
    latest_cropvision_status: str | None = None
    priority_rank: int


class FieldReportCreateRequest(BaseModel):
    field_id: UUID
    report_type: AllowedFieldReportType = "SCOUTING"
    summary: str = Field(min_length=5, max_length=4000)
    structured_findings: dict[str, Any] = Field(default_factory=dict)
    reported_at: datetime | None = None


class FieldReportResponse(BaseModel):
    id: UUID
    organization_id: UUID
    field_id: UUID
    author_id: UUID
    report_type: str
    summary: str
    structured_findings: dict[str, Any]
    reported_at: datetime
    is_simulated: bool = False


class FieldPlantHealthSummaryResponse(BaseModel):
    field_id: UUID
    farm_id: UUID
    organization_id: UUID
    field_name: str
    active_growth_stage: GrowthStageContextResponse | None = None
    total_diagnoses: int
    unconfirmed_count: int
    expert_confirmed_count: int
    rejected_count: int
    nutrient_deficiency_flagged_count: int
    severity_breakdown: dict[str, int]
    latest_diagnosis: DiagnosisResponse | None = None
    active_recommendations: list[RecommendationResponse] = Field(default_factory=list)
    recent_field_reports_count: int
    clinical_disclaimer: str
    contains_simulated: bool = False


class PlantHealthTimelineEntry(BaseModel):
    entry_type: Literal["DIAGNOSIS", "FIELD_REPORT"]
    id: UUID
    occurred_at: datetime
    status: str
    severity_level: str | None = None
    condition_code: str | None = None
    summary: str
    is_expert_confirmed: bool = False
    nutrient_deficiency_flag: bool = False
    review_count: int = 0
    is_simulated: bool = False


class NutrientIndicatorResponse(BaseModel):
    indicator_code: str
    nutrient: str
    applicable_crops: list[str]
    visual_cues: list[str]
    differentiation_notes: str
    recommended_verification: str
    matched_keywords: list[str] = Field(default_factory=list)
    disclaimer: str
