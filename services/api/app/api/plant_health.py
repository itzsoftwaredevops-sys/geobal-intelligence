"""PlantHealth summary, timeline history, nutrient indicators, reports & recommendations."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.diagnoses import build_diagnosis_response, to_recommendation_resp
from app.api.schemas_plant_health import (
    FieldPlantHealthSummaryResponse,
    FieldReportCreateRequest,
    FieldReportResponse,
    GrowthStageContextResponse,
    NutrientIndicatorResponse,
    PlantHealthTimelineEntry,
    RecommendationCreateRequest,
    RecommendationResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_permissions,
    get_org_roles,
    require_farm_access,
    require_org_permission,
)
from app.core.schemas import (
    DiagnosisStatus,
    PaginatedResponse,
    PaginationMeta,
    SeverityLevel,
    UserRole,
)
from app.db.models import (
    Crop,
    CropCycle,
    Diagnosis,
    ExpertReview,
    Farm,
    FarmMembership,
    Field,
    FieldReport,
    Membership,
    Observation,
    Recommendation,
)
from app.services.audit import record_audit_event
from app.services.plant_health import (
    FIELD_SUMMARY_DISCLAIMER,
    UNCONFIRMED_DIAGNOSIS_STATUSES,
    list_nutrient_indicators,
    resolve_growth_stage_context,
    validate_recommendation_safety,
)

router = APIRouter(prefix="/api/v1/plant-health", tags=["PlantHealth"])

_ORG_WIDE_READ_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def _require_field_writer(db: Session, auth: AuthContext, farm_id: UUID) -> Farm:
    """Allow org agronomists (expert_reviews:write) or farm writers (observations:write)."""
    farm = db.scalar(sa.select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None)))
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )
    if auth.is_global_admin:
        return farm
    roles = get_org_roles(db, auth.user.id, farm.organization_id)
    if not roles:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )
    perms = get_org_permissions(db, auth.user.id, farm.organization_id)
    if "expert_reviews:write" in perms:
        return farm
    return require_farm_access(db, auth, farm.id, "observations:write", write=True)


def _to_field_report_resp(rep: FieldReport) -> FieldReportResponse:
    return FieldReportResponse(
        id=rep.id,
        organization_id=rep.organization_id,
        field_id=rep.field_id,
        author_id=rep.author_id,
        report_type=rep.report_type,
        summary=rep.summary,
        structured_findings=rep.structured_findings,
        reported_at=rep.reported_at,
        is_simulated=rep.is_simulated,
    )


def _accessible_farm_scope(db: Session, auth: AuthContext) -> tuple[list[UUID], list[UUID]]:
    """Return (org_wide_ids, farm_scoped_org_ids) for active memberships."""
    active_org_ids = db.scalars(
        sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
    ).all()
    org_wide_ids: list[UUID] = []
    farm_scoped_ids: list[UUID] = []
    for oid in active_org_ids:
        roles = get_org_roles(db, auth.user.id, oid)
        if any(r in _ORG_WIDE_READ_ROLES for r in roles):
            org_wide_ids.append(oid)
        elif "farms:read" in get_org_permissions(db, auth.user.id, oid):
            farm_scoped_ids.append(oid)
    return org_wide_ids, farm_scoped_ids


@router.get("/fields/{field_id}/summary", response_model=FieldPlantHealthSummaryResponse)
def get_field_plant_health_summary(
    field_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldPlantHealthSummaryResponse:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    active_cycle = db.scalar(
        sa.select(CropCycle)
        .where(CropCycle.field_id == field.id, CropCycle.status == "ACTIVE")
        .order_by(CropCycle.planting_date.desc())
        .limit(1)
    )
    active_stage_resp: GrowthStageContextResponse | None = None
    if active_cycle is not None:
        crop = db.get(Crop, active_cycle.crop_id)
        if crop is not None:
            ctx = resolve_growth_stage_context(
                db, crop, farm.country_code, active_cycle, datetime.now(UTC).date()
            )
            active_stage_resp = GrowthStageContextResponse(
                crop_code=ctx.crop_code,
                crop_name=ctx.crop_name,
                crop_cycle_id=ctx.crop_cycle_id,
                planting_date=ctx.planting_date,
                days_after_planting=ctx.days_after_planting,
                stage_code=ctx.stage_code,
                stage_name=ctx.stage_name,
                calendar_attribution=ctx.calendar_attribution,
                context_note=ctx.context_note,
            )

    diag_rows = db.execute(
        sa.select(Diagnosis, Observation)
        .join(Observation, Diagnosis.observation_id == Observation.id)
        .where(Observation.field_id == field.id)
        .order_by(Diagnosis.created_at.desc())
    ).all()

    severity_breakdown: dict[str, int] = {level.value: 0 for level in SeverityLevel}
    unconfirmed_count = 0
    expert_confirmed_count = 0
    rejected_count = 0
    nutrient_flagged = 0
    contains_simulated = field.is_simulated

    diag_ids: list[UUID] = []
    for diag, obs in diag_rows:
        diag_ids.append(diag.id)
        severity_breakdown[diag.severity_level] = severity_breakdown.get(diag.severity_level, 0) + 1
        if diag.assessment_status in UNCONFIRMED_DIAGNOSIS_STATUSES:
            unconfirmed_count += 1
        elif diag.assessment_status == DiagnosisStatus.EXPERT_CONFIRMED.value:
            expert_confirmed_count += 1
        elif diag.assessment_status == DiagnosisStatus.REJECTED.value:
            rejected_count += 1
        if diag.nutrient_deficiency_flag:
            nutrient_flagged += 1
        if obs.is_simulated:
            contains_simulated = True

    latest_diag = (
        build_diagnosis_response(db, diag_rows[0][0], obs=diag_rows[0][1], farm=farm)
        if diag_rows
        else None
    )

    rec_filters = [Recommendation.field_id == field.id]
    if diag_ids:
        rec_filters.append(Recommendation.diagnosis_id.in_(diag_ids))
    recs = db.scalars(
        sa.select(Recommendation)
        .where(sa.or_(*rec_filters))
        .order_by(Recommendation.created_at.desc())
        .limit(10)
    ).all()

    recent_reports_count = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(FieldReport)
            .where(FieldReport.field_id == field.id)
        )
        or 0
    )
    if recent_reports_count > 0:
        has_sim_rep = db.scalar(
            sa.select(FieldReport.id)
            .where(FieldReport.field_id == field.id, FieldReport.is_simulated.is_(True))
            .limit(1)
        )
        if has_sim_rep is not None:
            contains_simulated = True

    return FieldPlantHealthSummaryResponse(
        field_id=field.id,
        farm_id=farm.id,
        organization_id=farm.organization_id,
        field_name=field.name,
        active_growth_stage=active_stage_resp,
        total_diagnoses=len(diag_rows),
        unconfirmed_count=unconfirmed_count,
        expert_confirmed_count=expert_confirmed_count,
        rejected_count=rejected_count,
        nutrient_deficiency_flagged_count=nutrient_flagged,
        severity_breakdown=severity_breakdown,
        latest_diagnosis=latest_diag,
        active_recommendations=[to_recommendation_resp(r) for r in recs],
        recent_field_reports_count=recent_reports_count,
        clinical_disclaimer=FIELD_SUMMARY_DISCLAIMER,
        contains_simulated=contains_simulated,
    )


@router.get(
    "/fields/{field_id}/history",
    response_model=PaginatedResponse[PlantHealthTimelineEntry],
)
def get_field_plant_health_history(
    field_id: UUID,
    assessment_status: DiagnosisStatus | None = Query(default=None),
    severity_level: SeverityLevel | None = Query(default=None),
    include_field_reports: bool = Query(default=True),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[PlantHealthTimelineEntry]:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    diag_stmt = (
        sa.select(Diagnosis, Observation)
        .join(Observation, Diagnosis.observation_id == Observation.id)
        .where(Observation.field_id == field.id)
    )
    if assessment_status is not None:
        diag_stmt = diag_stmt.where(Diagnosis.assessment_status == assessment_status.value)
    if severity_level is not None:
        diag_stmt = diag_stmt.where(Diagnosis.severity_level == severity_level.value)

    entries: list[PlantHealthTimelineEntry] = []
    for diag, obs in db.execute(diag_stmt).all():
        review_count = int(
            db.scalar(
                sa.select(sa.func.count())
                .select_from(ExpertReview)
                .where(ExpertReview.diagnosis_id == diag.id)
            )
            or 0
        )
        cond_label = diag.condition_code or "unspecified condition"
        entries.append(
            PlantHealthTimelineEntry(
                entry_type="DIAGNOSIS",
                id=diag.id,
                occurred_at=diag.created_at,
                status=diag.assessment_status,
                severity_level=diag.severity_level,
                condition_code=diag.condition_code,
                summary=f"{diag.assessment_status}: {cond_label}",
                is_expert_confirmed=(
                    diag.assessment_status == DiagnosisStatus.EXPERT_CONFIRMED.value
                ),
                nutrient_deficiency_flag=diag.nutrient_deficiency_flag,
                review_count=review_count,
                is_simulated=obs.is_simulated,
            )
        )

    if include_field_reports and assessment_status is None and severity_level is None:
        reports = db.scalars(
            sa.select(FieldReport).where(FieldReport.field_id == field.id)
        ).all()
        for rep in reports:
            entries.append(
                PlantHealthTimelineEntry(
                    entry_type="FIELD_REPORT",
                    id=rep.id,
                    occurred_at=rep.reported_at,
                    status=rep.report_type,
                    severity_level=None,
                    condition_code=None,
                    summary=rep.summary,
                    is_expert_confirmed=False,
                    nutrient_deficiency_flag=False,
                    review_count=0,
                    is_simulated=rep.is_simulated,
                )
            )

    # Normalize naive SQLite datetimes to UTC before sorting mixed timestamps.
    def _sort_key(e: PlantHealthTimelineEntry) -> datetime:
        ts = e.occurred_at
        return ts.replace(tzinfo=UTC) if ts.tzinfo is None else ts

    entries.sort(key=_sort_key, reverse=True)
    total = len(entries)
    start = (page - 1) * page_size
    page_items = entries[start : start + page_size]

    return PaginatedResponse(
        data=page_items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=any(i.is_simulated for i in page_items),
        ),
    )


@router.get("/nutrient-indicators", response_model=list[NutrientIndicatorResponse])
def get_nutrient_indicators(
    crop_code: str | None = Query(default=None),
    symptom_text: str | None = Query(default=None),
    auth: AuthContext = Depends(get_auth_context),
) -> list[NutrientIndicatorResponse]:
    _ = auth
    matches = list_nutrient_indicators(crop_code=crop_code, symptom_text=symptom_text)
    return [
        NutrientIndicatorResponse(
            indicator_code=m.indicator.indicator_code,
            nutrient=m.indicator.nutrient,
            applicable_crops=list(m.indicator.applicable_crops),
            visual_cues=list(m.indicator.visual_cues),
            differentiation_notes=m.indicator.differentiation_notes,
            recommended_verification=m.indicator.recommended_verification,
            matched_keywords=list(m.matched_keywords),
            disclaimer=m.indicator.disclaimer,
        )
        for m in matches
    ]


@router.post(
    "/field-reports",
    response_model=FieldReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_field_report(
    payload: FieldReportCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldReportResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = _require_field_writer(db, auth, field.farm_id)

    rep = FieldReport(
        organization_id=farm.organization_id,
        field_id=field.id,
        author_id=auth.user.id,
        report_type=payload.report_type,
        summary=payload.summary.strip(),
        structured_findings=payload.structured_findings,
        reported_at=payload.reported_at or datetime.now(UTC),
    )
    db.add(rep)
    db.flush()
    record_audit_event(
        db,
        action="field_reports.create",
        resource_type="field_report",
        resource_id=rep.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"field_id": str(field.id), "report_type": rep.report_type},
    )
    db.commit()
    db.refresh(rep)
    return _to_field_report_resp(rep)


@router.get("/field-reports", response_model=PaginatedResponse[FieldReportResponse])
def list_field_reports(
    field_id: UUID | None = Query(default=None),
    report_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[FieldReportResponse]:
    stmt = (
        sa.select(FieldReport)
        .join(Field, FieldReport.field_id == Field.id)
        .join(Farm, Field.farm_id == Farm.id)
        .where(Farm.deleted_at.is_(None))
    )
    if field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        stmt = stmt.where(FieldReport.field_id == field.id)
    elif not auth.is_global_admin:
        org_wide_ids, farm_scoped_ids = _accessible_farm_scope(db, auth)
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        clauses: list[sa.ColumnElement[bool]] = []
        if org_wide_ids:
            clauses.append(FieldReport.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            clauses.append(
                sa.and_(
                    FieldReport.organization_id.in_(farm_scoped_ids),
                    sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
                )
            )
        if not clauses:
            return PaginatedResponse(
                data=[],
                meta=PaginationMeta(
                    page=page,
                    page_size=page_size,
                    total_items=0,
                    total_pages=0,
                    request_id=request_id_ctx.get(),
                    contains_simulated=False,
                ),
            )
        stmt = stmt.where(sa.or_(*clauses))

    if report_type is not None:
        stmt = stmt.where(FieldReport.report_type == report_type.strip().upper())

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(FieldReport.reported_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_field_report_resp(r) for r in rows]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=any(i.is_simulated for i in items),
        ),
    )


@router.post(
    "/recommendations",
    response_model=RecommendationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_recommendation(
    payload: RecommendationCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> RecommendationResponse:
    if payload.diagnosis_id is None and payload.field_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one of diagnosis_id or field_id is required.",
        )

    target_field: Field | None = None
    target_diag: Diagnosis | None = None
    if payload.diagnosis_id is not None:
        target_diag = db.get(Diagnosis, payload.diagnosis_id)
        if target_diag is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested diagnosis could not be found in your scope.",
            )
        obs = db.get(Observation, target_diag.observation_id)
        if obs is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Context not found.")
        target_field = db.get(Field, obs.field_id)

    if payload.field_id is not None:
        explicit_field = db.get(Field, payload.field_id)
        if explicit_field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        if target_field is not None and target_field.id != explicit_field.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="diagnosis_id and field_id must refer to the same field.",
            )
        target_field = explicit_field

    if target_field is None:  # pragma: no cover - defensive invariant
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")

    farm = _require_field_writer(db, auth, target_field.farm_id)
    if payload.source_type.value == "EXPERT_AUTHORED":
        require_org_permission(db, auth, farm.organization_id, "expert_reviews:write")

    safety = validate_recommendation_safety(
        payload.title, payload.body, source_type=payload.source_type.value
    )
    if not safety.passed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{safety.safety_note} Violations: {', '.join(safety.violations)}",
        )

    rec = Recommendation(
        organization_id=farm.organization_id,
        diagnosis_id=target_diag.id if target_diag else None,
        field_id=target_field.id,
        source_type=payload.source_type.value,
        rule_version=None,
        language_code=payload.language_code,
        title=payload.title.strip(),
        body=payload.body.strip(),
        requires_expert_review=True,
        safety_checked=True,
        approved_by=None,
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="recommendations.create",
        resource_type="recommendation",
        resource_id=rec.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"source_type": rec.source_type, "safety_checked": True},
    )
    db.commit()
    db.refresh(rec)
    return to_recommendation_resp(rec)


@router.get("/recommendations", response_model=PaginatedResponse[RecommendationResponse])
def list_recommendations(
    field_id: UUID | None = Query(default=None),
    diagnosis_id: UUID | None = Query(default=None),
    approved_only: bool = Query(default=False),
    language_code: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[RecommendationResponse]:
    stmt = sa.select(Recommendation)
    if diagnosis_id is not None:
        diag = db.get(Diagnosis, diagnosis_id)
        if diag is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested diagnosis could not be found in your scope.",
            )
        obs = db.get(Observation, diag.observation_id)
        if obs is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Context not found.")
        require_farm_access(db, auth, obs.farm_id, "farms:read", write=False)
        stmt = stmt.where(Recommendation.diagnosis_id == diag.id)
    elif field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        stmt = stmt.where(Recommendation.field_id == field.id)
    elif not auth.is_global_admin:
        org_wide_ids, farm_scoped_ids = _accessible_farm_scope(db, auth)
        clauses = []
        if org_wide_ids:
            clauses.append(Recommendation.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            member_farm_ids = sa.select(FarmMembership.farm_id).where(
                FarmMembership.user_id == auth.user.id
            )
            accessible_field_ids = (
                sa.select(Field.id)
                .join(Farm, Field.farm_id == Farm.id)
                .where(
                    Farm.organization_id.in_(farm_scoped_ids),
                    Farm.deleted_at.is_(None),
                    sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
                )
            )
            clauses.append(Recommendation.field_id.in_(accessible_field_ids))
        if not clauses:
            return PaginatedResponse(
                data=[],
                meta=PaginationMeta(
                    page=page,
                    page_size=page_size,
                    total_items=0,
                    total_pages=0,
                    request_id=request_id_ctx.get(),
                    contains_simulated=False,
                ),
            )
        stmt = stmt.where(sa.or_(*clauses))

    if approved_only:
        stmt = stmt.where(Recommendation.approved_by.is_not(None))
    if language_code is not None:
        stmt = stmt.where(Recommendation.language_code == language_code.strip().lower())

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(Recommendation.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [to_recommendation_resp(r) for r in rows]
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


@router.post(
    "/recommendations/{recommendation_id}/approve",
    response_model=RecommendationResponse,
)
def approve_recommendation(
    recommendation_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> RecommendationResponse:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested recommendation could not be found in your scope.",
        )
    require_org_permission(db, auth, rec.organization_id, "expert_reviews:write")

    safety = validate_recommendation_safety(rec.title, rec.body, source_type="EXPERT_AUTHORED")
    if not safety.passed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{safety.safety_note} Violations: {', '.join(safety.violations)}",
        )

    rec.approved_by = auth.user.id
    rec.requires_expert_review = False
    rec.safety_checked = True
    record_audit_event(
        db,
        action="recommendations.approve",
        resource_type="recommendation",
        resource_id=rec.id,
        actor_user_id=auth.user.id,
        organization_id=rec.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(rec)
    return to_recommendation_resp(rec)
