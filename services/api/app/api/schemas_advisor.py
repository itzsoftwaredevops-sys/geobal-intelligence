"""Pydantic v2 contracts for AgroAdvisor (/api/v1/advisor)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.schemas import AdvisorInputMode, AdvisorLlmStatus


class VoiceCapabilitiesResponse(BaseModel):
    bcp47: str
    browser_tts_hint: str
    browser_stt_hint: str
    fallback_mode: str


class KnowledgeArticleResponse(BaseModel):
    article_id: str
    category: str
    applicable_crops: list[str]
    tags: list[str]
    offline_priority: int
    validation_status: str
    citation: str
    title: str
    summary: str
    body_en: str
    voice_script: str
    language_code: str
    relevance_score: int
    matched_terms: list[str]


class KnowledgeSearchResponse(BaseModel):
    kb_version: str
    language_code: str
    total_matches: int
    voice_capabilities: VoiceCapabilitiesResponse
    articles: list[KnowledgeArticleResponse]
    disclaimer: str


class OfflineKnowledgePackResponse(BaseModel):
    pack_version: str
    language_code: str
    crop_code: str | None = None
    content_sha256: str
    validation_notice: str
    voice_capabilities: VoiceCapabilitiesResponse
    articles: list[dict[str, Any]]


class AdvisorySessionCreateRequest(BaseModel):
    organization_id: UUID
    farm_id: UUID | None = None
    language_code: str | None = Field(default=None, max_length=16)


class AdvisoryMessageItem(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str
    input_mode: str | None = None
    voice_summary: str | None = None
    language_code: str
    timestamp: datetime
    safety_interventions: list[str] = Field(default_factory=list)
    cited_sources: list[str] = Field(default_factory=list)
    llm_used: bool = False
    llm_status: str | None = None


class AdvisorySessionSummaryResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    farm_id: UUID | None
    language_code: str
    message_count: int
    cited_sources: list[str]
    safety_interventions: list[str]
    escalated_to_expert: bool
    created_at: datetime
    updated_at: datetime


class AdvisorySessionDetailResponse(BaseModel):
    id: UUID
    organization_id: UUID
    user_id: UUID
    farm_id: UUID | None
    language_code: str
    messages: list[dict[str, Any]]
    cited_sources: list[str]
    safety_interventions: list[str]
    escalated_to_expert: bool
    voice_capabilities: VoiceCapabilitiesResponse
    disclaimer: str
    created_at: datetime
    updated_at: datetime


class AdvisoryMessageCreateRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    field_id: UUID | None = None
    crop_code: str | None = Field(default=None, max_length=32)
    input_mode: AdvisorInputMode = AdvisorInputMode.TEXT
    language_code: str | None = Field(default=None, max_length=16)
    save_recommendation: bool = False


class AdvisoryTurnResponse(BaseModel):
    session_id: UUID
    reply_text: str
    voice_summary: str
    input_mode: AdvisorInputMode
    language_code: str
    cited_sources: list[str]
    matched_article_ids: list[str]
    safety_interventions: list[str]
    requires_expert_review: bool
    escalation_recommended: bool
    escalation_reasons: list[str]
    escalated_to_expert: bool
    llm_used: bool
    llm_status: AdvisorLlmStatus
    llm_provider: str
    llm_model: str | None = None
    engine_version: str
    safety_checked: bool
    saved_recommendation_id: UUID | None = None
    contains_simulated: bool = False
    disclaimer: str
    voice_capabilities: VoiceCapabilitiesResponse
    created_at: datetime


class AdvisoryEscalateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)
    urgency: Literal["MODERATE", "HIGH", "CRITICAL"] = "HIGH"


class AdvisoryEscalateResponse(BaseModel):
    session_id: UUID
    escalated_to_expert: bool
    alert_id: UUID
    notified_experts_count: int
    urgency: str
    escalated_at: datetime


class ContextualRecommendationsRequest(BaseModel):
    organization_id: UUID | None = None
    farm_id: UUID | None = None
    field_id: UUID | None = None
    crop_code: str | None = Field(default=None, max_length=32)
    language_code: str | None = Field(default=None, max_length=16)
    persist: bool = False


class ContextualRecommendationResponseItem(BaseModel):
    recommendation_id: UUID | None = None
    category: str
    priority: Literal["LOW", "MODERATE", "HIGH"]
    title: str
    body: str
    source_type: Literal["RULE_ENGINE", "KNOWLEDGE_BASE"]
    rule_version: str
    cited_sources: list[str]
    requires_expert_review: bool
    safety_checked: bool
    voice_summary: str


class ContextualRecommendationsResponse(BaseModel):
    engine_version: str
    language_code: str
    crop_code: str | None = None
    field_id: UUID | None = None
    recommendations: list[ContextualRecommendationResponseItem]
    voice_capabilities: VoiceCapabilitiesResponse
    contains_simulated: bool = False
    disclaimer: str