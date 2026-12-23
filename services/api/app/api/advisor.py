"""AgroAdvisor routes: KB, offline pack, hybrid chat, escalation & contextual guidance."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_advisor import (
    AdvisoryEscalateRequest,
    AdvisoryEscalateResponse,
    AdvisoryMessageCreateRequest,
    AdvisorySessionCreateRequest,
    AdvisorySessionDetailResponse,
    AdvisorySessionSummaryResponse,
    AdvisoryTurnResponse,
    ContextualRecommendationResponseItem,
    ContextualRecommendationsRequest,
    ContextualRecommendationsResponse,
    KnowledgeArticleResponse,
    KnowledgeSearchResponse,
    OfflineKnowledgePackResponse,
    VoiceCapabilitiesResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_roles,
    require_farm_access,
    require_org_permission,
)
from app.core.schemas import (
    AdvisorLlmStatus,
    PaginatedResponse,
    PaginationMeta,
    UserRole,
)
from app.db.models import (
    AdvisorySession,
    Alert,
    Crop,
    CropCycle,
    Diagnosis,
    Farm,
    Field,
    Membership,
    Notification,
    Observation,
    Recommendation,
    RiskAssessment,
    Role,
    SatelliteObservation,
    VegetationIndex,
    WeatherObservation,
)
from app.services.agro_advisor import (
    ADVISORY_SAFETY_DISCLAIMER,
    AGROADVISOR_ENGINE_VERSION,
    KNOWLEDGE_BASE_VERSION,
    VOICE_CAPABILITIES_BY_LOCALE,
    FarmAdvisoryContext,
    build_offline_knowledge_pack,
    generate_advisory_turn,
    generate_contextual_recommendations,
    normalize_advisor_locale,
    search_knowledge_base,
)
from app.services.agro_climate import compute_location_hash, extract_field_coordinates
from app.services.audit import record_audit_event
from app.services.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_fingerprint,
    normalize_idempotency_key,
)
from app.services.plant_health import resolve_growth_stage_context

router = APIRouter(prefix="/api/v1/advisor", tags=["AgroAdvisor & Knowledge Base"])

_TRIAGE_ROLES: frozenset[str] = frozenset(
    {
        UserRole.AGRONOMIST.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _voice_caps(locale: str) -> VoiceCapabilitiesResponse:
    caps = VOICE_CAPABILITIES_BY_LOCALE[locale]
    return VoiceCapabilitiesResponse(
        bcp47=caps["bcp47"],
        browser_tts_hint=caps["browser_tts_hint"],
        browser_stt_hint=caps["browser_stt_hint"],
        fallback_mode=caps["fallback_mode"],
    )


def _resolve_locale(
    explicit: str | None,
    accept_language: str | None,
    fallback: str | None = None,
) -> str:
    if explicit:
        return normalize_advisor_locale(explicit)
    if accept_language:
        return normalize_advisor_locale(accept_language)
    return normalize_advisor_locale(fallback)


def _build_farm_context(
    db: Session,
    *,
    organization_id: UUID | None,
    farm: Farm | None,
    field: Field | None,
    crop_code_override: str | None,
    stale_max_age_seconds: int,
) -> FarmAdvisoryContext:
    """Gather real persisted multi-engine context (excluding cloudy satellite scenes)."""
    now = datetime.now(UTC)
    contains_sim = bool(
        (farm is not None and farm.is_simulated) or (field is not None and field.is_simulated)
    )
    crop_code = crop_code_override.strip().lower() if crop_code_override else None
    crop_name: str | None = None
    stage_code: str | None = None
    stage_name: str | None = None
    dap: int | None = None
    diag_status: str | None = None
    diag_severity: str | None = None
    diag_cond: str | None = None
    weather_available = False
    weather_stale = False
    weather_temp: float | None = None
    weather_hum: float | None = None
    weather_rain: float | None = None
    pest_level: str | None = None
    pest_score: float | None = None
    ndvi_mean: float | None = None
    ndvi_anomaly = False
    data_gaps: list[str] = []

    if field is not None and farm is not None:
        cycle = db.scalar(
            sa.select(CropCycle)
            .where(CropCycle.field_id == field.id, CropCycle.status == "ACTIVE")
            .order_by(CropCycle.planting_date.desc())
            .limit(1)
        )
        if cycle is not None:
            if cycle.is_simulated:
                contains_sim = True
            crop = db.get(Crop, cycle.crop_id)
            if crop is not None:
                crop_code = crop.code
                crop_name = crop.common_name
                stage_ctx = resolve_growth_stage_context(
                    db, crop, farm.country_code, cycle, now.date()
                )
                stage_code = stage_ctx.stage_code
                stage_name = stage_ctx.stage_name
                dap = stage_ctx.days_after_planting

        diag = db.scalar(
            sa.select(Diagnosis)
            .join(Observation, Diagnosis.observation_id == Observation.id)
            .where(Observation.field_id == field.id)
            .order_by(Diagnosis.created_at.desc())
            .limit(1)
        )
        if diag is not None:
            diag_status = diag.assessment_status
            diag_severity = diag.severity_level
            diag_cond = diag.condition_code

        coords = extract_field_coordinates(field, farm)
        if coords is not None:
            loc_hash = compute_location_hash(coords[0], coords[1])
            w_row = db.scalar(
                sa.select(WeatherObservation)
                .where(WeatherObservation.location_hash == loc_hash)
                .order_by(WeatherObservation.observed_at.desc())
                .limit(1)
            )
            if w_row is not None:
                weather_available = True
                if w_row.is_simulated:
                    contains_sim = True
                age_sec = (now - _ensure_utc(w_row.retrieved_at)).total_seconds()
                weather_stale = age_sec > stale_max_age_seconds
                weather_temp = w_row.temp_c
                weather_hum = w_row.humidity_pct
                weather_rain = w_row.rainfall_mm
            else:
                data_gaps.append("NO_WEATHER_OBSERVATION")
        else:
            data_gaps.append("NO_FIELD_COORDINATES")

        risk_row = db.scalar(
            sa.select(RiskAssessment)
            .where(
                RiskAssessment.field_id == field.id,
                RiskAssessment.risk_domain == "PEST_RISK",
            )
            .order_by(RiskAssessment.valid_from.desc())
            .limit(1)
        )
        if risk_row is not None and (
            risk_row.valid_to is None or _ensure_utc(risk_row.valid_to) >= now
        ):
            pest_level = risk_row.risk_level
            pest_score = risk_row.score

        ndvi_pair = db.execute(
            sa.select(VegetationIndex, SatelliteObservation)
            .join(
                SatelliteObservation,
                VegetationIndex.satellite_observation_id == SatelliteObservation.id,
            )
            .where(
                VegetationIndex.field_id == field.id,
                VegetationIndex.index_type == "NDVI",
                SatelliteObservation.scl_quality_passed.is_(True),
                VegetationIndex.mean_val.is_not(None),
            )
            .order_by(SatelliteObservation.acquired_at.desc())
            .limit(1)
        ).first()
        if ndvi_pair is not None:
            idx_obj, obs_obj = ndvi_pair
            if idx_obj.mean_val is not None:
                ndvi_mean = float(idx_obj.mean_val)
                ndvi_anomaly = bool(idx_obj.anomaly_flag)
                if obs_obj.is_simulated:
                    contains_sim = True
        else:
            data_gaps.append("NO_SCL_PASSED_SATELLITE_SCENE")
    elif crop_code is not None:
        crop = db.scalar(sa.select(Crop).where(Crop.code == crop_code))
        if crop is not None:
            crop_name = crop.common_name

    return FarmAdvisoryContext(
        organization_id=str(organization_id) if organization_id else None,
        farm_name=farm.name if farm else None,
        field_name=field.name if field else None,
        crop_code=crop_code,
        crop_name=crop_name,
        stage_code=stage_code,
        stage_name=stage_name,
        days_after_planting=dap,
        latest_diagnosis_status=diag_status,
        latest_diagnosis_severity=diag_severity,
        latest_condition_code=diag_cond,
        cropvision_status="NOT_TRAINED",
        weather_available=weather_available,
        weather_is_stale=weather_stale,
        weather_temp_c=weather_temp,
        weather_humidity_pct=weather_hum,
        weather_rainfall_mm=weather_rain,
        latest_pest_risk_level=pest_level,
        latest_pest_risk_score=pest_score,
        latest_ndvi_mean=ndvi_mean,
        latest_ndvi_anomaly=ndvi_anomaly,
        contains_simulated=contains_sim,
        data_gaps=data_gaps,
    )


def _load_session_for_read(
    db: Session, auth: AuthContext, session_id: UUID
) -> AdvisorySession:
    sess = db.get(AdvisorySession, session_id)
    if sess is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested advisory session could not be found in your scope.",
        )
    if auth.is_global_admin or sess.user_id == auth.user.id:
        return sess
    roles = get_org_roles(db, auth.user.id, sess.organization_id)
    if any(r in _TRIAGE_ROLES for r in roles):
        return sess
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="The requested advisory session could not be found in your scope.",
    )


def _load_session_for_owner_write(
    db: Session, auth: AuthContext, session_id: UUID
) -> AdvisorySession:
    sess = db.get(AdvisorySession, session_id)
    if sess is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested advisory session could not be found in your scope.",
        )
    if auth.is_global_admin or sess.user_id == auth.user.id:
        return sess
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="The requested advisory session could not be found in your scope.",
    )


@router.get("/knowledge-base", response_model=KnowledgeSearchResponse)
def query_knowledge_base(
    q: str | None = Query(default=None, max_length=200),
    crop_code: str | None = Query(default=None, max_length=32),
    category: str | None = Query(default=None, max_length=48),
    language_code: str | None = Query(default=None, max_length=16),
    offline_only: bool = Query(default=False),
    limit: int = Query(default=10, ge=1, le=20),
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
    _auth: AuthContext = Depends(get_auth_context),
) -> KnowledgeSearchResponse:
    locale = _resolve_locale(language_code, accept_language, "en")
    matches = search_knowledge_base(
        query=q,
        crop_code=crop_code,
        category=category,
        language_code=locale,
        offline_only=offline_only,
        limit=limit,
    )
    items = [
        KnowledgeArticleResponse(
            article_id=m.article.article_id,
            category=m.article.category,
            applicable_crops=list(m.article.applicable_crops),
            tags=list(m.article.tags),
            offline_priority=m.article.offline_priority,
            validation_status=m.article.validation_status,
            citation=m.article.citation,
            title=m.article.localized_titles.get(locale, m.article.localized_titles["en"]),
            summary=m.article.localized_summaries.get(
                locale, m.article.localized_summaries["en"]
            ),
            body_en=m.article.body_en,
            voice_script=m.article.voice_scripts.get(locale, m.article.voice_scripts["en"]),
            language_code=locale,
            relevance_score=m.score,
            matched_terms=list(m.matched_terms),
        )
        for m in matches
    ]
    return KnowledgeSearchResponse(
        kb_version=KNOWLEDGE_BASE_VERSION,
        language_code=locale,
        total_matches=len(items),
        voice_capabilities=_voice_caps(locale),
        articles=items,
        disclaimer=ADVISORY_SAFETY_DISCLAIMER,
    )


@router.get("/knowledge-base/offline-pack", response_model=OfflineKnowledgePackResponse)
def get_offline_knowledge_pack(
    response: Response,
    crop_code: str | None = Query(default=None, max_length=32),
    language_code: str | None = Query(default=None, max_length=16),
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
    _auth: AuthContext = Depends(get_auth_context),
) -> OfflineKnowledgePackResponse:
    locale = _resolve_locale(language_code, accept_language, "en")
    pack = build_offline_knowledge_pack(language_code=locale, crop_code=crop_code)
    response.headers["ETag"] = f'"{pack.content_sha256}"'
    response.headers["Cache-Control"] = "private, max-age=3600"
    return OfflineKnowledgePackResponse(
        pack_version=pack.pack_version,
        language_code=pack.language_code,
        crop_code=pack.crop_code,
        content_sha256=pack.content_sha256,
        validation_notice=pack.validation_notice,
        voice_capabilities=_voice_caps(locale),
        articles=pack.articles,
    )


@router.post(
    "/sessions",
    response_model=AdvisorySessionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_advisory_session(
    payload: AdvisorySessionCreateRequest,
    request: Request,
    response: Response,
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AdvisorySessionDetailResponse:
    require_org_permission(db, auth, payload.organization_id, "orgs:read")
    if payload.farm_id is not None:
        farm = require_farm_access(db, auth, payload.farm_id, "farms:read", write=False)
        if farm.organization_id != payload.organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested farm could not be found in your organization scope.",
            )

    clean_idem = normalize_idempotency_key(idempotency_key)
    idem_record = None
    if clean_idem is not None:
        decision = begin_idempotency(
            db,
            key=clean_idem,
            user_id=auth.user.id,
            organization_id=payload.organization_id,
            method="POST",
            route_path="/api/v1/advisor/sessions",
            fingerprint=compute_request_fingerprint(payload.model_dump(mode="json")),
            metrics=request.app.state.metrics,
        )
        if decision.is_replay and decision.replay_body is not None:
            response.status_code = status.HTTP_200_OK
            return AdvisorySessionDetailResponse.model_validate(decision.replay_body)
        idem_record = decision.record

    locale = _resolve_locale(
        payload.language_code, accept_language, auth.user.preferred_language
    )
    sess = AdvisorySession(
        organization_id=payload.organization_id,
        user_id=auth.user.id,
        farm_id=payload.farm_id,
        language_code=locale,
        messages=[],
        cited_sources=[],
        safety_interventions=[],
        escalated_to_expert=False,
    )
    db.add(sess)
    db.flush()
    record_audit_event(
        db,
        action="advisor.session_create",
        resource_type="advisory_session",
        resource_id=sess.id,
        actor_user_id=auth.user.id,
        organization_id=sess.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "language_code": locale,
            "farm_id": str(payload.farm_id) if payload.farm_id else None,
        },
    )
    db.flush()
    db.refresh(sess)
    result = AdvisorySessionDetailResponse(
        id=sess.id,
        organization_id=sess.organization_id,
        user_id=sess.user_id,
        farm_id=sess.farm_id,
        language_code=sess.language_code,
        messages=list(sess.messages),
        cited_sources=list(sess.cited_sources),
        safety_interventions=list(sess.safety_interventions),
        escalated_to_expert=sess.escalated_to_expert,
        voice_capabilities=_voice_caps(sess.language_code),
        disclaimer=ADVISORY_SAFETY_DISCLAIMER,
        created_at=_ensure_utc(sess.created_at),
        updated_at=_ensure_utc(sess.updated_at),
    )
    complete_idempotency(
        idem_record,
        status_code=status.HTTP_201_CREATED,
        response_body=result.model_dump(mode="json"),
    )
    db.commit()
    return result


@router.get("/sessions", response_model=PaginatedResponse[AdvisorySessionSummaryResponse])
def list_advisory_sessions(
    organization_id: UUID | None = Query(default=None),
    escalated_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[AdvisorySessionSummaryResponse]:
    stmt = sa.select(AdvisorySession)
    if organization_id is not None:
        roles = require_org_permission(db, auth, organization_id, "orgs:read")
        stmt = stmt.where(AdvisorySession.organization_id == organization_id)
        if not auth.is_global_admin and not any(r in _TRIAGE_ROLES for r in roles):
            stmt = stmt.where(AdvisorySession.user_id == auth.user.id)
    elif not auth.is_global_admin:
        stmt = stmt.where(AdvisorySession.user_id == auth.user.id)

    if escalated_only:
        stmt = stmt.where(AdvisorySession.escalated_to_expert.is_(True))

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(AdvisorySession.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AdvisorySessionSummaryResponse(
            id=r.id,
            organization_id=r.organization_id,
            user_id=r.user_id,
            farm_id=r.farm_id,
            language_code=r.language_code,
            message_count=len(r.messages or []),
            cited_sources=list(r.cited_sources or []),
            safety_interventions=list(r.safety_interventions or []),
            escalated_to_expert=r.escalated_to_expert,
            created_at=_ensure_utc(r.created_at),
            updated_at=_ensure_utc(r.updated_at),
        )
        for r in rows
    ]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=False,
        ),
    )


@router.get("/sessions/{session_id}", response_model=AdvisorySessionDetailResponse)
def get_advisory_session(
    session_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AdvisorySessionDetailResponse:
    sess = _load_session_for_read(db, auth, session_id)
    locale = normalize_advisor_locale(sess.language_code)
    return AdvisorySessionDetailResponse(
        id=sess.id,
        organization_id=sess.organization_id,
        user_id=sess.user_id,
        farm_id=sess.farm_id,
        language_code=locale,
        messages=list(sess.messages or []),
        cited_sources=list(sess.cited_sources or []),
        safety_interventions=list(sess.safety_interventions or []),
        escalated_to_expert=sess.escalated_to_expert,
        voice_capabilities=_voice_caps(locale),
        disclaimer=ADVISORY_SAFETY_DISCLAIMER,
        created_at=_ensure_utc(sess.created_at),
        updated_at=_ensure_utc(sess.updated_at),
    )


@router.post(
    "/sessions/{session_id}/messages",
    response_model=AdvisoryTurnResponse,
    status_code=status.HTTP_201_CREATED,
)
def post_advisory_message(
    session_id: UUID,
    payload: AdvisoryMessageCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AdvisoryTurnResponse:
    sess = _load_session_for_owner_write(db, auth, session_id)
    settings = request.app.state.settings

    clean_idem = idempotency_key.strip()[:128] if idempotency_key else None
    cache_key = (
        f"advisor_idem:{sess.organization_id}:{sess.id}:{clean_idem}" if clean_idem else None
    )
    if cache_key is not None:
        cached_raw = request.app.state.cache.get(cache_key)
        if cached_raw:
            try:
                response.status_code = status.HTTP_200_OK
                return AdvisoryTurnResponse.model_validate_json(cached_raw)
            except ValueError:
                pass

    existing_msgs = list(sess.messages or [])
    if len(existing_msgs) + 2 > settings.advisor_max_messages_per_session:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Session message limit reached. Please start a new advisory session.",
        )

    field_obj: Field | None = None
    farm_obj: Farm | None = None
    if payload.field_id is not None:
        field_obj = db.get(Field, payload.field_id)
        if field_obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        farm_obj = require_farm_access(db, auth, field_obj.farm_id, "farms:read", write=False)
        if farm_obj.organization_id != sess.organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your organization scope.",
            )
    elif sess.farm_id is not None:
        farm_obj = db.get(Farm, sess.farm_id)

    locale = _resolve_locale(payload.language_code, accept_language, sess.language_code)
    context = _build_farm_context(
        db,
        organization_id=sess.organization_id,
        farm=farm_obj,
        field=field_obj,
        crop_code_override=payload.crop_code,
        stale_max_age_seconds=settings.weather_stale_max_age_seconds,
    )
    turn = generate_advisory_turn(
        user_message=payload.message.strip(),
        context=context,
        explanation_adapter=request.app.state.advisor_explanation_adapter,
        language_code=locale,
    )

    now = datetime.now(UTC)
    now_iso = now.isoformat()
    user_entry: dict[str, Any] = {
        "role": "user",
        "content": payload.message.strip(),
        "input_mode": payload.input_mode.value,
        "language_code": locale,
        "timestamp": now_iso,
    }
    assistant_entry: dict[str, Any] = {
        "role": "assistant",
        "content": turn.reply_text,
        "voice_summary": turn.voice_summary,
        "language_code": locale,
        "timestamp": now_iso,
        "cited_sources": turn.cited_sources,
        "safety_interventions": turn.safety_interventions,
        "llm_used": turn.llm_used,
        "llm_status": turn.llm_status.value,
        "llm_provider": turn.llm_provider,
    }

    # Reassign fresh lists so SQLAlchemy reliably flags JSON columns dirty.
    sess.messages = [*existing_msgs, user_entry, assistant_entry]
    sess.cited_sources = list(dict.fromkeys([*(sess.cited_sources or []), *turn.cited_sources]))
    sess.safety_interventions = list(
        dict.fromkeys([*(sess.safety_interventions or []), *turn.safety_interventions])
    )
    sess.language_code = locale

    saved_rec_id: UUID | None = None
    if payload.save_recommendation:
        rec = Recommendation(
            organization_id=sess.organization_id,
            diagnosis_id=None,
            field_id=field_obj.id if field_obj is not None else None,
            source_type="RULE_ENGINE",
            rule_version=turn.engine_version,
            language_code=locale,
            title=f"AgroAdvisor Guidance ({context.crop_code or 'general'})"[:200],
            body=turn.reply_text,
            requires_expert_review=turn.requires_expert_review,
            safety_checked=turn.safety_checked,
            approved_by=None,
        )
        db.add(rec)
        db.flush()
        saved_rec_id = rec.id

    record_audit_event(
        db,
        action="advisor.message",
        resource_type="advisory_session",
        resource_id=sess.id,
        actor_user_id=auth.user.id,
        organization_id=sess.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "input_mode": payload.input_mode.value,
            "language_code": locale,
            "llm_status": turn.llm_status.value,
            "safety_interventions": turn.safety_interventions,
            "saved_recommendation_id": str(saved_rec_id) if saved_rec_id else None,
        },
    )
    db.commit()

    resp_model = AdvisoryTurnResponse(
        session_id=sess.id,
        reply_text=turn.reply_text,
        voice_summary=turn.voice_summary,
        input_mode=payload.input_mode,
        language_code=locale,
        cited_sources=turn.cited_sources,
        matched_article_ids=turn.matched_article_ids,
        safety_interventions=turn.safety_interventions,
        requires_expert_review=turn.requires_expert_review,
        escalation_recommended=turn.escalation_recommended,
        escalation_reasons=turn.escalation_reasons,
        escalated_to_expert=sess.escalated_to_expert,
        llm_used=turn.llm_used,
        llm_status=AdvisorLlmStatus(turn.llm_status.value),
        llm_provider=turn.llm_provider,
        llm_model=turn.llm_model,
        engine_version=turn.engine_version,
        safety_checked=turn.safety_checked,
        saved_recommendation_id=saved_rec_id,
        contains_simulated=context.contains_simulated,
        disclaimer=turn.disclaimer,
        voice_capabilities=_voice_caps(locale),
        created_at=now,
    )
    if cache_key is not None:
        request.app.state.cache.set(
            cache_key, json.dumps(resp_model.model_dump(mode="json")), 86400
        )
    return resp_model


@router.post("/sessions/{session_id}/escalate", response_model=AdvisoryEscalateResponse)
def escalate_advisory_session(
    session_id: UUID,
    payload: AdvisoryEscalateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AdvisoryEscalateResponse:
    sess = _load_session_for_read(db, auth, session_id)
    now = datetime.now(UTC)
    sess.escalated_to_expert = True

    esc_entry: dict[str, Any] = {
        "role": "system",
        "content": f"Escalated to expert review ({payload.urgency}): {payload.reason.strip()}",
        "language_code": normalize_advisor_locale(sess.language_code),
        "timestamp": now.isoformat(),
    }
    sess.messages = [*(sess.messages or []), esc_entry]

    alert = Alert(
        organization_id=sess.organization_id,
        severity=payload.urgency,
        category="ADVISORY_ESCALATION",
        title=f"{payload.urgency} Advisory Escalation — Session {str(sess.id)[:8]}",
        message=f"User requested agronomist/extension review: {payload.reason.strip()}",
        source_risk_id=None,
        issued_at=now,
        expires_at=now + timedelta(days=7),
        is_simulated=False,
    )
    db.add(alert)
    db.flush()

    expert_user_ids = list(
        dict.fromkeys(
            db.scalars(
                sa.select(Membership.user_id)
                .join(Role, Membership.role_id == Role.id)
                .where(
                    Membership.organization_id == sess.organization_id,
                    Membership.status == "ACTIVE",
                    Role.name.in_(
                        [
                            UserRole.AGRONOMIST.value,
                            UserRole.EXTENSION_OFFICER.value,
                            UserRole.ORGANIZATION_ADMIN.value,
                        ]
                    ),
                )
            ).all()
        )
    )
    for uid in expert_user_ids:
        db.add(
            Notification(
                organization_id=sess.organization_id,
                user_id=uid,
                alert_id=alert.id,
                channel="IN_APP",
                status="QUEUED",
            )
        )

    record_audit_event(
        db,
        action="advisor.escalate",
        resource_type="advisory_session",
        resource_id=sess.id,
        actor_user_id=auth.user.id,
        organization_id=sess.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "urgency": payload.urgency,
            "alert_id": str(alert.id),
            "notified_experts_count": len(expert_user_ids),
        },
    )
    db.commit()
    return AdvisoryEscalateResponse(
        session_id=sess.id,
        escalated_to_expert=True,
        alert_id=alert.id,
        notified_experts_count=len(expert_user_ids),
        urgency=payload.urgency,
        escalated_at=now,
    )


@router.post("/recommendations/contextual", response_model=ContextualRecommendationsResponse)
def get_contextual_recommendations(
    payload: ContextualRecommendationsRequest,
    request: Request,
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ContextualRecommendationsResponse:
    settings = request.app.state.settings
    field_obj: Field | None = None
    farm_obj: Farm | None = None
    org_id: UUID | None = payload.organization_id

    if payload.field_id is not None:
        field_obj = db.get(Field, payload.field_id)
        if field_obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        farm_obj = require_farm_access(db, auth, field_obj.farm_id, "farms:read", write=False)
        org_id = farm_obj.organization_id
    elif payload.farm_id is not None:
        farm_obj = require_farm_access(db, auth, payload.farm_id, "farms:read", write=False)
        org_id = farm_obj.organization_id
    elif org_id is not None:
        require_org_permission(db, auth, org_id, "orgs:read")

    if payload.persist and org_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="organization_id, farm_id, or field_id is required when persist=true.",
        )

    locale = _resolve_locale(payload.language_code, accept_language, auth.user.preferred_language)
    context = _build_farm_context(
        db,
        organization_id=org_id,
        farm=farm_obj,
        field=field_obj,
        crop_code_override=payload.crop_code,
        stale_max_age_seconds=settings.weather_stale_max_age_seconds,
    )
    recs = generate_contextual_recommendations(context, language_code=locale)

    out_items: list[ContextualRecommendationResponseItem] = []
    for r in recs:
        rec_id: UUID | None = None
        if payload.persist and org_id is not None:
            row = Recommendation(
                organization_id=org_id,
                diagnosis_id=None,
                field_id=field_obj.id if field_obj is not None else None,
                source_type=r.source_type,
                rule_version=r.rule_version,
                language_code=locale,
                title=r.title,
                body=r.body,
                requires_expert_review=r.requires_expert_review,
                safety_checked=r.safety_checked,
                approved_by=None,
            )
            db.add(row)
            db.flush()
            rec_id = row.id
        out_items.append(
            ContextualRecommendationResponseItem(
                recommendation_id=rec_id,
                category=r.category,
                priority=r.priority,
                title=r.title,
                body=r.body,
                source_type=r.source_type,
                rule_version=r.rule_version,
                cited_sources=r.cited_sources,
                requires_expert_review=r.requires_expert_review,
                safety_checked=r.safety_checked,
                voice_summary=r.voice_summary,
            )
        )

    if payload.persist and org_id is not None:
        record_audit_event(
            db,
            action="advisor.contextual_recommendations_persist",
            resource_type="recommendation_batch",
            resource_id=field_obj.id if field_obj is not None else org_id,
            actor_user_id=auth.user.id,
            organization_id=org_id,
            request_id=request_id_ctx.get(),
            metadata={"count": len(out_items), "language_code": locale},
        )
        db.commit()

    return ContextualRecommendationsResponse(
        engine_version=AGROADVISOR_ENGINE_VERSION,
        language_code=locale,
        crop_code=context.crop_code,
        field_id=field_obj.id if field_obj is not None else None,
        recommendations=out_items,
        voice_capabilities=_voice_caps(locale),
        contains_simulated=context.contains_simulated,
        disclaimer=ADVISORY_SAFETY_DISCLAIMER,
    )