"""Diagnoses & Expert Review Queue API (/api/v1/diagnoses)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.schemas_plant_health import (
    DiagnosisCreateRequest,
    DiagnosisDetailResponse,
    DiagnosisResponse,
    DiagnosisUpdateRequest,
    ExpertReviewCreateRequest,
    ExpertReviewResponse,
    GrowthStageContextResponse,
    RecommendationResponse,
    ReviewQueueItemResponse,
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
    ExpertReviewDecision,
    PaginatedResponse,
    PaginationMeta,
    SeverityLevel,
    UserRole,
)
from app.db.models import (
    Crop,
    CropCycle,
    CropImage,
    Diagnosis,
    ExpertReview,
    Farm,
    FarmMembership,
    Field,
    InferenceRecord,
    Membership,
    Observation,
    Prediction,
    Recommendation,
)
from app.services.audit import record_audit_event
from app.services.plant_health import (
    SEVERITY_PRIORITY,
    UNCONFIRMED_DIAGNOSIS_STATUSES,
    GrowthStageContext,
    generate_guidance_draft,
    get_clinical_disclaimer,
    resolve_growth_stage_context,
)

router = APIRouter(prefix="/api/v1/diagnoses", tags=["Diagnoses & Expert Review"])

_QUEUE_ALLOWED_ROLES: frozenset[str] = frozenset(
    {
        UserRole.AGRONOMIST.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)
_ORG_WIDE_READ_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def _require_assessment_writer(db: Session, auth: AuthContext, farm_id: UUID) -> Farm:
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


def _to_growth_stage_resp(ctx: GrowthStageContext | None) -> GrowthStageContextResponse | None:
    if ctx is None:
        return None
    return GrowthStageContextResponse(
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


def _to_review_resp(rev: ExpertReview) -> ExpertReviewResponse:
    return ExpertReviewResponse(
        id=rev.id,
        organization_id=rev.organization_id,
        diagnosis_id=rev.diagnosis_id,
        reviewer_id=rev.reviewer_id,
        decision=ExpertReviewDecision(rev.decision),
        confirmed_condition_code=rev.confirmed_condition_code,
        severity_override=SeverityLevel(rev.severity_override) if rev.severity_override else None,
        notes=rev.notes,
        reviewed_at=rev.reviewed_at,
    )


def to_recommendation_resp(rec: Recommendation) -> RecommendationResponse:
    return RecommendationResponse(
        id=rec.id,
        organization_id=rec.organization_id,
        diagnosis_id=rec.diagnosis_id,
        field_id=rec.field_id,
        source_type=rec.source_type,
        rule_version=rec.rule_version,
        language_code=rec.language_code,
        title=rec.title,
        body=rec.body,
        requires_expert_review=rec.requires_expert_review,
        safety_checked=rec.safety_checked,
        is_approved=rec.approved_by is not None,
        approved_by=rec.approved_by,
        created_at=rec.created_at,
    )


def _build_image_and_cv_stats(
    db: Session, observation_id: UUID
) -> tuple[int, float | None, str | None]:
    images = db.scalars(
        sa.select(CropImage).where(CropImage.observation_id == observation_id)
    ).all()
    image_count = len(images)
    quality_scores = [img.quality_score for img in images if img.quality_score is not None]
    best_quality = max(quality_scores) if quality_scores else None

    latest_cv_status: str | None = None
    if images:
        image_ids = [img.id for img in images]
        pred = db.scalar(
            sa.select(Prediction)
            .join(InferenceRecord, Prediction.inference_record_id == InferenceRecord.id)
            .where(InferenceRecord.crop_image_id.in_(image_ids))
            .order_by(Prediction.created_at.desc())
            .limit(1)
        )
        if pred is not None:
            latest_cv_status = pred.status
    return image_count, best_quality, latest_cv_status


def build_diagnosis_response(
    db: Session,
    diag: Diagnosis,
    obs: Observation | None = None,
    farm: Farm | None = None,
    crop: Crop | None = None,
) -> DiagnosisResponse:
    active_obs = obs or db.get(Observation, diag.observation_id)
    if active_obs is None:  # pragma: no cover - FK integrity guarantees observation exists
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Observation not found.")
    active_farm = farm or db.get(Farm, active_obs.farm_id)
    active_crop = crop or db.get(Crop, diag.crop_id)
    if active_farm is None or active_crop is None:  # pragma: no cover - FK integrity
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Context not found.")

    review_count = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(ExpertReview)
            .where(ExpertReview.diagnosis_id == diag.id)
        )
        or 0
    )
    cycle = db.get(CropCycle, active_obs.crop_cycle_id) if active_obs.crop_cycle_id else None
    stage_ctx = resolve_growth_stage_context(
        db, active_crop, active_farm.country_code, cycle, active_obs.observed_at.date()
    )
    return DiagnosisResponse(
        id=diag.id,
        organization_id=diag.organization_id,
        observation_id=diag.observation_id,
        farm_id=active_obs.farm_id,
        field_id=active_obs.field_id,
        crop_id=diag.crop_id,
        crop_code=active_crop.code,
        crop_name=active_crop.common_name,
        assessment_status=DiagnosisStatus(diag.assessment_status),
        is_expert_confirmed=(diag.assessment_status == DiagnosisStatus.EXPERT_CONFIRMED.value),
        clinical_disclaimer=get_clinical_disclaimer(diag.assessment_status),
        condition_code=diag.condition_code,
        severity_level=SeverityLevel(diag.severity_level),
        nutrient_deficiency_flag=diag.nutrient_deficiency_flag,
        provenance_class=diag.provenance_class,
        review_count=review_count,
        growth_stage=_to_growth_stage_resp(stage_ctx),
        is_simulated=active_obs.is_simulated,
        created_at=diag.created_at,
    )


def _build_diagnosis_detail(db: Session, diag: Diagnosis) -> DiagnosisDetailResponse:
    base = build_diagnosis_response(db, diag)
    reviews = db.scalars(
        sa.select(ExpertReview)
        .where(ExpertReview.diagnosis_id == diag.id)
        .order_by(ExpertReview.reviewed_at.asc())
    ).all()
    recs = db.scalars(
        sa.select(Recommendation)
        .where(Recommendation.diagnosis_id == diag.id)
        .order_by(Recommendation.created_at.desc())
    ).all()
    image_count, best_quality, latest_cv_status = _build_image_and_cv_stats(db, diag.observation_id)
    return DiagnosisDetailResponse(
        **base.model_dump(),
        expert_reviews=[_to_review_resp(r) for r in reviews],
        recommendations=[to_recommendation_resp(rec) for rec in recs],
        latest_cropvision_status=latest_cv_status,
        image_count=image_count,
        best_image_quality_score=best_quality,
    )


def _resolve_crop(
    db: Session, crop_code: str | None, obs: Observation
) -> Crop:
    if crop_code is not None:
        crop = db.scalar(
            sa.select(Crop).where(Crop.code == crop_code.strip().lower(), Crop.active.is_(True))
        )
        if crop is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported or inactive crop_code: {crop_code}",
            )
        return crop
    if obs.crop_cycle_id is not None:
        cycle = db.get(CropCycle, obs.crop_cycle_id)
        if cycle is not None:
            crop = db.get(Crop, cycle.crop_id)
            if crop is not None:
                return crop
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="crop_code is required when the observation is not linked to a crop cycle.",
    )


@router.post("/", response_model=DiagnosisDetailResponse, status_code=status.HTTP_201_CREATED)
def create_diagnosis(
    payload: DiagnosisCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DiagnosisDetailResponse:
    obs = db.get(Observation, payload.observation_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested observation could not be found in your scope.",
        )
    _require_assessment_writer(db, auth, obs.farm_id)

    if payload.assessment_status in {DiagnosisStatus.EXPERT_CONFIRMED, DiagnosisStatus.REJECTED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Confirmed or rejected status requires an audited expert review "
                "via POST /api/v1/diagnoses/{diagnosis_id}/expert-reviews."
            ),
        )

    crop = _resolve_crop(db, payload.crop_code, obs)
    diag = Diagnosis(
        organization_id=obs.organization_id,
        observation_id=obs.id,
        crop_id=crop.id,
        assessment_status=payload.assessment_status.value,
        condition_code=payload.condition_code.strip() if payload.condition_code else None,
        severity_level=payload.severity_level.value,
        nutrient_deficiency_flag=payload.nutrient_deficiency_flag,
        provenance_class=payload.provenance_class.value,
    )
    db.add(diag)
    db.flush()

    if payload.generate_draft_guidance:
        draft = generate_guidance_draft(
            crop_code=crop.code,
            condition_code=diag.condition_code,
            severity_level=diag.severity_level,
            assessment_status=diag.assessment_status,
            nutrient_deficiency_flag=diag.nutrient_deficiency_flag,
            language_code=payload.language_code,
        )
        db.add(
            Recommendation(
                organization_id=obs.organization_id,
                diagnosis_id=diag.id,
                field_id=obs.field_id,
                source_type=draft.source_type,
                rule_version=draft.rule_version,
                language_code=draft.language_code,
                title=draft.title,
                body=draft.body,
                requires_expert_review=draft.requires_expert_review,
                safety_checked=draft.safety_checked,
                approved_by=None,
            )
        )

    record_audit_event(
        db,
        action="diagnoses.create",
        resource_type="diagnosis",
        resource_id=diag.id,
        actor_user_id=auth.user.id,
        organization_id=obs.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "assessment_status": diag.assessment_status,
            "severity_level": diag.severity_level,
            "crop_code": crop.code,
        },
    )
    db.commit()
    db.refresh(diag)
    return _build_diagnosis_detail(db, diag)


@router.get("/", response_model=PaginatedResponse[DiagnosisResponse])
def list_diagnoses(
    organization_id: UUID | None = Query(default=None),
    farm_id: UUID | None = Query(default=None),
    field_id: UUID | None = Query(default=None),
    assessment_status: DiagnosisStatus | None = Query(default=None),
    severity_level: SeverityLevel | None = Query(default=None),
    nutrient_deficiency_flag: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[DiagnosisResponse]:
    stmt = (
        sa.select(Diagnosis)
        .join(Observation, Diagnosis.observation_id == Observation.id)
        .join(Farm, Observation.farm_id == Farm.id)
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
        stmt = stmt.where(Observation.field_id == field.id)
    elif farm_id is not None:
        require_farm_access(db, auth, farm_id, "farms:read", write=False)
        stmt = stmt.where(Observation.farm_id == farm_id)
    elif organization_id is not None:
        roles = require_org_permission(db, auth, organization_id, "farms:read")
        stmt = stmt.where(Diagnosis.organization_id == organization_id)
        if not any(r in _ORG_WIDE_READ_ROLES for r in roles):
            member_farm_ids = sa.select(FarmMembership.farm_id).where(
                FarmMembership.user_id == auth.user.id
            )
            stmt = stmt.where(
                sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids))
            )
    elif not auth.is_global_admin:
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
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        scope_clauses: list[sa.ColumnElement[bool]] = []
        if org_wide_ids:
            scope_clauses.append(Diagnosis.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            scope_clauses.append(
                sa.and_(
                    Diagnosis.organization_id.in_(farm_scoped_ids),
                    sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
                )
            )
        if not scope_clauses:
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
        stmt = stmt.where(sa.or_(*scope_clauses))

    if assessment_status is not None:
        stmt = stmt.where(Diagnosis.assessment_status == assessment_status.value)
    if severity_level is not None:
        stmt = stmt.where(Diagnosis.severity_level == severity_level.value)
    if nutrient_deficiency_flag is not None:
        stmt = stmt.where(Diagnosis.nutrient_deficiency_flag == nutrient_deficiency_flag)

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(Diagnosis.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [build_diagnosis_response(db, diag) for diag in rows]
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


# Declare /review-queue BEFORE /{diagnosis_id} so FastAPI does not parse it as a UUID.
@router.get("/review-queue", response_model=PaginatedResponse[ReviewQueueItemResponse])
def get_review_queue(
    organization_id: UUID | None = Query(default=None),
    severity_level: SeverityLevel | None = Query(default=None),
    crop_code: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[ReviewQueueItemResponse]:
    allowed_org_ids: list[UUID] | None = None
    if organization_id is not None:
        if auth.is_global_admin:
            allowed_org_ids = [organization_id]
        else:
            roles = get_org_roles(db, auth.user.id, organization_id)
            if not roles:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="The requested organization could not be found in your scope.",
                )
            if not any(r in _QUEUE_ALLOWED_ROLES for r in roles):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "Only agronomists, extension officers, or org admins may view the queue."
                    ),
                )
            allowed_org_ids = [organization_id]
    elif not auth.is_global_admin:
        active_org_ids = db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == auth.user.id,
                Membership.status == "ACTIVE",
            )
        ).all()
        permitted = [
            oid
            for oid in active_org_ids
            if any(r in _QUEUE_ALLOWED_ROLES for r in get_org_roles(db, auth.user.id, oid))
        ]
        if not permitted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only agronomists, extension officers, or org admins may view the queue.",
            )
        allowed_org_ids = permitted

    stmt = (
        sa.select(Diagnosis, Observation, Farm, Field, Crop)
        .join(Observation, Diagnosis.observation_id == Observation.id)
        .join(Farm, Observation.farm_id == Farm.id)
        .join(Field, Observation.field_id == Field.id)
        .join(Crop, Diagnosis.crop_id == Crop.id)
        .where(
            Farm.deleted_at.is_(None),
            Diagnosis.assessment_status.in_(sorted(UNCONFIRMED_DIAGNOSIS_STATUSES)),
        )
    )
    if allowed_org_ids is not None:
        stmt = stmt.where(Diagnosis.organization_id.in_(allowed_org_ids))
    if severity_level is not None:
        stmt = stmt.where(Diagnosis.severity_level == severity_level.value)
    if crop_code is not None:
        stmt = stmt.where(Crop.code == crop_code.strip().lower())

    rows = db.execute(stmt).all()
    sorted_rows = sorted(
        rows,
        key=lambda r: (SEVERITY_PRIORITY.get(r[0].severity_level, 99), r[0].created_at),
    )
    total = len(sorted_rows)
    start = (page - 1) * page_size
    page_rows = sorted_rows[start : start + page_size]

    items: list[ReviewQueueItemResponse] = []
    for diag, obs, farm, field, crop in page_rows:
        base = build_diagnosis_response(db, diag, obs=obs, farm=farm, crop=crop)
        img_count, best_quality, latest_cv = _build_image_and_cv_stats(db, obs.id)
        items.append(
            ReviewQueueItemResponse(
                **base.model_dump(),
                farm_name=farm.name,
                field_name=field.name,
                observation_notes=obs.notes,
                observed_at=obs.observed_at,
                image_count=img_count,
                best_image_quality_score=best_quality,
                latest_cropvision_status=latest_cv,
                priority_rank=SEVERITY_PRIORITY.get(diag.severity_level, 99),
            )
        )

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


@router.get("/{diagnosis_id}", response_model=DiagnosisDetailResponse)
def get_diagnosis(
    diagnosis_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DiagnosisDetailResponse:
    diag = db.get(Diagnosis, diagnosis_id)
    if diag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    obs = db.get(Observation, diag.observation_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "farms:read", write=False)
    return _build_diagnosis_detail(db, diag)


@router.patch("/{diagnosis_id}", response_model=DiagnosisDetailResponse)
def update_diagnosis(
    diagnosis_id: UUID,
    payload: DiagnosisUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DiagnosisDetailResponse:
    diag = db.get(Diagnosis, diagnosis_id)
    if diag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    obs = db.get(Observation, diag.observation_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    _require_assessment_writer(db, auth, obs.farm_id)

    if payload.assessment_status in {DiagnosisStatus.EXPERT_CONFIRMED, DiagnosisStatus.REJECTED}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Confirmed or rejected status requires an audited expert review "
                "via POST /api/v1/diagnoses/{diagnosis_id}/expert-reviews."
            ),
        )

    if diag.assessment_status == DiagnosisStatus.EXPERT_CONFIRMED.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "An expert-confirmed diagnosis cannot be edited directly. "
                "Submit a new expert review record to reclassify or update it."
            ),
        )

    if payload.condition_code is not None:
        diag.condition_code = payload.condition_code.strip() or None
    if payload.severity_level is not None:
        diag.severity_level = payload.severity_level.value
    if payload.nutrient_deficiency_flag is not None:
        diag.nutrient_deficiency_flag = payload.nutrient_deficiency_flag
    if payload.assessment_status is not None:
        diag.assessment_status = payload.assessment_status.value

    record_audit_event(
        db,
        action="diagnoses.update",
        resource_type="diagnosis",
        resource_id=diag.id,
        actor_user_id=auth.user.id,
        organization_id=diag.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "assessment_status": diag.assessment_status,
            "severity_level": diag.severity_level,
        },
    )
    db.commit()
    db.refresh(diag)
    return _build_diagnosis_detail(db, diag)


@router.post(
    "/{diagnosis_id}/expert-reviews",
    response_model=ExpertReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_expert_review(
    diagnosis_id: UUID,
    payload: ExpertReviewCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ExpertReviewResponse:
    diag = db.get(Diagnosis, diagnosis_id)
    if diag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    require_org_permission(db, auth, diag.organization_id, "expert_reviews:write")

    confirmed_code = (
        payload.confirmed_condition_code.strip() if payload.confirmed_condition_code else None
    )
    if payload.decision == ExpertReviewDecision.CONFIRM:
        final_code = confirmed_code or diag.condition_code
        if not final_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CONFIRM requires confirmed_condition_code when none is set on diagnosis.",
            )
        diag.condition_code = final_code
        diag.assessment_status = DiagnosisStatus.EXPERT_CONFIRMED.value
        if payload.severity_override is not None:
            diag.severity_level = payload.severity_override.value
    elif payload.decision == ExpertReviewDecision.RECLASSIFY:
        if not confirmed_code:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="RECLASSIFY requires confirmed_condition_code.",
            )
        diag.condition_code = confirmed_code
        diag.assessment_status = DiagnosisStatus.EXPERT_CONFIRMED.value
        if payload.severity_override is not None:
            diag.severity_level = payload.severity_override.value
    elif payload.decision == ExpertReviewDecision.REJECT:
        diag.assessment_status = DiagnosisStatus.REJECTED.value
        if payload.severity_override is not None:
            diag.severity_level = payload.severity_override.value
    elif payload.decision == ExpertReviewDecision.NEEDS_MORE_DATA:
        diag.assessment_status = DiagnosisStatus.UNCERTAIN.value

    review = ExpertReview(
        organization_id=diag.organization_id,
        diagnosis_id=diag.id,
        reviewer_id=auth.user.id,
        decision=payload.decision.value,
        confirmed_condition_code=confirmed_code,
        severity_override=payload.severity_override.value if payload.severity_override else None,
        notes=payload.notes.strip() if payload.notes else None,
        reviewed_at=datetime.now(UTC),
    )
    db.add(review)
    db.flush()

    if (
        payload.decision in {ExpertReviewDecision.CONFIRM, ExpertReviewDecision.RECLASSIFY}
        and payload.generate_guidance
    ):
        crop = db.get(Crop, diag.crop_id)
        obs = db.get(Observation, diag.observation_id)
        if crop is not None and obs is not None:
            draft = generate_guidance_draft(
                crop_code=crop.code,
                condition_code=diag.condition_code,
                severity_level=diag.severity_level,
                assessment_status=diag.assessment_status,
                nutrient_deficiency_flag=diag.nutrient_deficiency_flag,
                language_code=payload.language_code,
            )
            db.add(
                Recommendation(
                    organization_id=diag.organization_id,
                    diagnosis_id=diag.id,
                    field_id=obs.field_id,
                    source_type=draft.source_type,
                    rule_version=draft.rule_version,
                    language_code=draft.language_code,
                    title=draft.title,
                    body=draft.body,
                    requires_expert_review=False,
                    safety_checked=draft.safety_checked,
                    approved_by=auth.user.id,
                )
            )

    record_audit_event(
        db,
        action="diagnoses.expert_review",
        resource_type="expert_review",
        resource_id=review.id,
        actor_user_id=auth.user.id,
        organization_id=diag.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "diagnosis_id": str(diag.id),
            "decision": payload.decision.value,
            "new_status": diag.assessment_status,
        },
    )
    db.commit()
    db.refresh(review)
    return _to_review_resp(review)


@router.get("/{diagnosis_id}/expert-reviews", response_model=list[ExpertReviewResponse])
def list_expert_reviews(
    diagnosis_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[ExpertReviewResponse]:
    diag = db.get(Diagnosis, diagnosis_id)
    if diag is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    obs = db.get(Observation, diag.observation_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested diagnosis could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "farms:read", write=False)
    reviews = db.scalars(
        sa.select(ExpertReview)
        .where(ExpertReview.diagnosis_id == diag.id)
        .order_by(ExpertReview.reviewed_at.asc())
    ).all()
    return [_to_review_resp(r) for r in reviews]
