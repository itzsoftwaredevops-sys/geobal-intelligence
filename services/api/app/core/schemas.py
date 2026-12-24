"""Shared Pydantic v2 API contracts and envelopes matching Phase 0 API_ARCHITECTURE.md."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class UserRole(StrEnum):
    FARMER = "FARMER"
    FARM_MANAGER = "FARM_MANAGER"
    EXTENSION_OFFICER = "EXTENSION_OFFICER"
    AGRONOMIST = "AGRONOMIST"
    RESEARCHER = "RESEARCHER"
    ORGANIZATION_ADMIN = "ORGANIZATION_ADMIN"
    COUNTRY_ADMIN = "COUNTRY_ADMIN"
    GLOBAL_ADMIN = "GLOBAL_ADMIN"


class CropVisionStatus(StrEnum):
    PREDICTED = "PREDICTED"
    UNCERTAIN_HUMAN_REVIEW_REQUIRED = "UNCERTAIN_HUMAN_REVIEW_REQUIRED"
    NOT_TRAINED = "NOT_TRAINED"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"


class DiagnosisStatus(StrEnum):
    POSSIBLE_SYMPTOM = "POSSIBLE_SYMPTOM"
    AI_SCREENING = "AI_SCREENING"
    UNCERTAIN = "UNCERTAIN"
    EXPERT_CONFIRMED = "EXPERT_CONFIRMED"
    REJECTED = "REJECTED"


class SeverityLevel(StrEnum):
    UNKNOWN = "UNKNOWN"
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ExpertReviewDecision(StrEnum):
    CONFIRM = "CONFIRM"
    RECLASSIFY = "RECLASSIFY"
    REJECT = "REJECT"
    NEEDS_MORE_DATA = "NEEDS_MORE_DATA"


class RecommendationSourceType(StrEnum):
    RULE_ENGINE = "RULE_ENGINE"
    KNOWLEDGE_BASE = "KNOWLEDGE_BASE"
    EXPERT_AUTHORED = "EXPERT_AUTHORED"


class ClimateRiskLevel(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class VegetationIndexType(StrEnum):
    NDVI = "NDVI"
    EVI = "EVI"
    NDWI = "NDWI"


class PestIncidenceLevel(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class GrowthObservationSource(StrEnum):
    FARMER = "FARMER"
    EXTENSION_OFFICER = "EXTENSION_OFFICER"
    AGRONOMIST = "AGRONOMIST"
    SATELLITE_PROXY = "SATELLITE_PROXY"


class AdvisorInputMode(StrEnum):
    TEXT = "TEXT"
    VOICE_TRANSCRIPT = "VOICE_TRANSCRIPT"


class AdvisorLlmStatus(StrEnum):
    NOT_CONFIGURED = "NOT_CONFIGURED"
    USED_SAFETY_VERIFIED = "USED_SAFETY_VERIFIED"
    FALLBACK_UNAVAILABLE = "FALLBACK_UNAVAILABLE"
    FALLBACK_SAFETY_BLOCKED = "FALLBACK_SAFETY_BLOCKED"


class VulnerabilityLevel(StrEnum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    SUPPRESSED = "SUPPRESSED"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class ReportFormat(StrEnum):
    CSV = "CSV"
    JSON = "JSON"
    GEOJSON = "GEOJSON"


class ReportType(StrEnum):
    REGIONAL_FOOD_SECURITY = "REGIONAL_FOOD_SECURITY"
    DISEASE_SURVEILLANCE_SUMMARY = "DISEASE_SURVEILLANCE_SUMMARY"
    VEGETATION_HEALTH_SUMMARY = "VEGETATION_HEALTH_SUMMARY"
    ORGANIZATION_OPERATIONS_SUMMARY = "ORGANIZATION_OPERATIONS_SUMMARY"


class ProvenanceClass(StrEnum):
    OBSERVED = "OBSERVED"
    MODEL_ESTIMATE = "MODEL_ESTIMATE"
    FORECAST = "FORECAST"
    SIMULATED = "SIMULATED"


class ComponentStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAVAILABLE = "unavailable"


class PaginationMeta(BaseModel):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=200)
    total_items: int = Field(ge=0)
    total_pages: int = Field(ge=0)
    request_id: str | None = None
    contains_simulated: bool = False


class PaginatedResponse[T](BaseModel):
    data: list[T]
    meta: PaginationMeta


class ErrorDetail(BaseModel):
    field: str | None = None
    issue: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail | dict[str, Any]] = Field(default_factory=list)
    request_id: str | None = None
    timestamp: datetime


class ErrorResponse(BaseModel):
    error: ErrorBody


class HealthLiveResponse(BaseModel):
    status: str = "ok"
    service: str
    version: str
    timestamp: datetime


class ComponentHealth(BaseModel):
    status: ComponentStatus
    detail: str | None = None
    endpoint_available: bool | None = None
    bucket_ready: bool | None = None
    reason: str | None = None


class HealthReadyResponse(BaseModel):
    status: ComponentStatus
    service: str
    environment: str
    components: dict[str, ComponentHealth]
    timestamp: datetime


class ApiMetaResponse(BaseModel):
    product: str = "GEOBAL INTELLIGENCE"
    api_version: str = "v1"
    phase: str = "Phase 15 — Pilot & Release Readiness"
    environment: str
    cropvision_default_status: CropVisionStatus = CropVisionStatus.NOT_TRAINED
    supported_locales: list[str] = Field(default_factory=lambda: ["en", "ha", "yo", "ig", "fr"])
    planned_domains: list[str] = Field(
        default_factory=lambda: [
            "/auth",
            "/users",
            "/organizations",
            "/farms",
            "/fields",
            "/crops",
            "/crop-health",
            "/diagnoses",
            "/plant-health",
            "/climate",
            "/geo",
            "/pest-risk",
            "/crop-growth",
            "/advisor",
            "/alerts",
            "/reports",
            "/institutions",
            "/ml",
        ]
    )


class CropModelStatusItem(BaseModel):
    crop_code: str
    engine: str = "CropVision"
    model_version: str = "none"
    status: CropVisionStatus = CropVisionStatus.NOT_TRAINED
    independent_eval_completed: bool = False
    note: str


class CropVisionBaselineStatusResponse(BaseModel):
    default_status: CropVisionStatus = CropVisionStatus.NOT_TRAINED
    models: list[CropModelStatusItem]
