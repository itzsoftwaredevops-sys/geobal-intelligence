"""PestRisk catalog, reports, expert verification, heuristic risk & regional overview."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_pest_risk import (
    PestProfileResponse,
    PestReportCreateRequest,
    PestReportResponse,
    PestRiskAssessRequest,
    RegionalPestRiskCell,
    RegionalPestRiskResponse,
    RiskAssessmentResponse,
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
    ClimateRiskLevel,
    PaginatedResponse,
    PaginationMeta,
    PestIncidenceLevel,
    ProvenanceClass,
    UserRole,
)
from app.db.models import (
    Alert,
    Crop,
    CropCycle,
    Farm,
    FarmMembership,
    Field,
    Membership,
    Notification,
    PestReport,
    RiskAssessment,
    WeatherObservation,
)
from app.services.agro_climate import compute_location_hash, extract_field_coordinates
from app.services.audit import record_audit_event
from app.services.geospatial import ewkt_to_geojson, geometry_to_ewkt, validate_geojson_point
from app.services.pest_risk import (
    PESTRISK_ENGINE_VERSION,
    PESTRISK_LIMITATIONS,
    PestReportSignal,
    get_pest_profile,
    list_pest_profiles,
    score_pest_risk,
)
from app.services.plant_health import resolve_growth_stage_context

router = APIRouter(prefix="/api/v1/pest-risk", tags=["PestRisk"])

_ORG_WIDE_READ_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)
_RISK_ORDER: dict[str, int] = {"LOW": 0, "MODERATE": 1, "HIGH": 2, "CRITICAL": 3}


@dataclass
class _RegionBucket:
    total: int = 0
    verified: int = 0
    fields: set[UUID] = field(default_factory=set)
    highest_level: str = "LOW"
    latest_score: float | None = None
    latest_ts: datetime | None = None
    alerts: int = 0
    sim: bool = False


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _require_assessor_write(db: Session, auth: AuthContext, farm_id: UUID) -> Farm:
    """Allow farm observations:write OR org agronomist expert_reviews:write on /assess."""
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


def _to_report_resp(rep: PestReport) -> PestReportResponse:
    return PestReportResponse(
        id=rep.id,
        organization_id=rep.organization_id,
        field_id=rep.field_id,
        crop_cycle_id=rep.crop_cycle_id,
        pest_code=rep.pest_code,
        incidence_level=PestIncidenceLevel(rep.incidence_level),
        count_per_plot=rep.count_per_plot,
        location=ewkt_to_geojson(rep.location),
        reporter_id=rep.reporter_id,
        observed_at=rep.observed_at,
        verified_by=rep.verified_by,
        is_verified=rep.verified_by is not None,
        is_simulated=rep.is_simulated,
    )


def _to_risk_resp(
    row: RiskAssessment,
    *,
    factors: list[str] | None = None,
    recommended_action: str | None = None,
    alert_id: UUID | None = None,
    contains_simulated: bool = False,
) -> RiskAssessmentResponse:
    return RiskAssessmentResponse(
        id=row.id,
        organization_id=row.organization_id,
        region_code=row.region_code,
        field_id=row.field_id,
        risk_domain=row.risk_domain,
        risk_level=ClimateRiskLevel(row.risk_level),
        score=row.score,
        confidence=row.confidence,
        provenance_class=ProvenanceClass(row.provenance_class),
        engine_version=PESTRISK_ENGINE_VERSION,
        is_ml_model=False,
        limitations=row.limitations or PESTRISK_LIMITATIONS,
        contributing_factors=factors or [],
        recommended_action=recommended_action,
        alert_id=alert_id,
        valid_from=row.valid_from,
        valid_to=row.valid_to,
        contains_simulated=contains_simulated,
    )


@router.get("/catalog", response_model=list[PestProfileResponse])
def get_pest_catalog(
    crop_code: str | None = Query(default=None),
    _auth: AuthContext = Depends(get_auth_context),
) -> list[PestProfileResponse]:
    profiles = list_pest_profiles(crop_code=crop_code)
    return [
        PestProfileResponse(
            pest_code=p.pest_code,
            common_name=p.common_name,
            scientific_name=p.scientific_name,
            applicable_crops=list(p.applicable_crops),
            susceptible_stages=list(p.susceptible_stages),
            optimal_temp_min_c=p.optimal_temp_min_c,
            optimal_temp_max_c=p.optimal_temp_max_c,
            optimal_humidity_min_pct=p.optimal_humidity_min_pct,
            optimal_humidity_max_pct=p.optimal_humidity_max_pct,
            dry_spell_favored=p.dry_spell_favored,
            scouting_guidance=p.scouting_guidance,
            reference_note=p.reference_note,
        )
        for p in profiles
    ]


@router.post("/reports", response_model=PestReportResponse, status_code=status.HTTP_201_CREATED)
def create_pest_report(
    payload: PestReportCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PestReportResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "observations:write", write=True)

    clean_idem = idempotency_key.strip()[:128] if idempotency_key else None
    cache_key = f"pest_idem:{farm.organization_id}:{clean_idem}" if clean_idem else None
    if cache_key is not None:
        existing_id = request.app.state.cache.get(cache_key)
        if existing_id:
            try:
                existing_rep = db.get(PestReport, UUID(existing_id))
                if existing_rep is not None:
                    response.status_code = status.HTTP_200_OK
                    return _to_report_resp(existing_rep)
            except ValueError:
                pass

    if payload.crop_cycle_id is not None:
        cycle = db.get(CropCycle, payload.crop_cycle_id)
        if cycle is None or cycle.field_id != field.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Crop cycle not found on this field.",
            )

    loc_ewkt: str | None = None
    if payload.location is not None:
        check_pt = validate_geojson_point(payload.location)
        if not check_pt.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check_pt.errors),
            )
        loc_ewkt = geometry_to_ewkt(payload.location)

    obs_dt = _ensure_utc(payload.observed_at) if payload.observed_at else datetime.now(UTC)
    rep = PestReport(
        organization_id=farm.organization_id,
        field_id=field.id,
        crop_cycle_id=payload.crop_cycle_id,
        pest_code=payload.pest_code.strip().upper(),
        incidence_level=payload.incidence_level.value,
        count_per_plot=payload.count_per_plot,
        location=loc_ewkt,
        reporter_id=auth.user.id,
        observed_at=obs_dt,
        verified_by=None,
        is_simulated=(payload.is_simulated or field.is_simulated),
    )
    db.add(rep)
    db.flush()
    record_audit_event(
        db,
        action="pest_reports.create",
        resource_type="pest_report",
        resource_id=rep.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"field_id": str(field.id), "pest_code": rep.pest_code},
    )
    db.commit()
    db.refresh(rep)
    if cache_key is not None:
        request.app.state.cache.set(cache_key, str(rep.id), ttl_seconds=86400)
    return _to_report_resp(rep)


@router.get("/reports", response_model=PaginatedResponse[PestReportResponse])
def list_pest_reports(
    field_id: UUID | None = Query(default=None),
    pest_code: str | None = Query(default=None),
    incidence_level: PestIncidenceLevel | None = Query(default=None),
    verified_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[PestReportResponse]:
    stmt = (
        sa.select(PestReport)
        .join(Field, PestReport.field_id == Field.id)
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
        stmt = stmt.where(PestReport.field_id == field.id)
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
            if any(r in _ORG_WIDE_READ_ROLES for r in get_org_roles(db, auth.user.id, oid)):
                org_wide_ids.append(oid)
            elif "farms:read" in get_org_permissions(db, auth.user.id, oid):
                farm_scoped_ids.append(oid)
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        clauses: list[sa.ColumnElement[bool]] = []
        if org_wide_ids:
            clauses.append(PestReport.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            clauses.append(
                sa.and_(
                    PestReport.organization_id.in_(farm_scoped_ids),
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

    if pest_code is not None:
        stmt = stmt.where(PestReport.pest_code == pest_code.strip().upper())
    if incidence_level is not None:
        stmt = stmt.where(PestReport.incidence_level == incidence_level.value)
    if verified_only:
        stmt = stmt.where(PestReport.verified_by.is_not(None))

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(PestReport.observed_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_report_resp(r) for r in rows]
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


@router.post("/reports/{report_id}/verify", response_model=PestReportResponse)
def verify_pest_report(
    report_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PestReportResponse:
    rep = db.get(PestReport, report_id)
    if rep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested pest report could not be found in your scope.",
        )
    require_org_permission(db, auth, rep.organization_id, "expert_reviews:write")

    rep.verified_by = auth.user.id
    record_audit_event(
        db,
        action="pest_reports.verify",
        resource_type="pest_report",
        resource_id=rep.id,
        actor_user_id=auth.user.id,
        organization_id=rep.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"pest_code": rep.pest_code, "incidence_level": rep.incidence_level},
    )
    db.commit()
    db.refresh(rep)
    return _to_report_resp(rep)


@router.post("/assess", response_model=RiskAssessmentResponse, status_code=status.HTTP_201_CREATED)
def assess_field_pest_risk(
    payload: PestRiskAssessRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> RiskAssessmentResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = _require_assessor_write(db, auth, field.farm_id)

    now = datetime.now(UTC)
    active_cycle = db.scalar(
        sa.select(CropCycle)
        .where(CropCycle.field_id == field.id, CropCycle.status == "ACTIVE")
        .order_by(CropCycle.planting_date.desc())
        .limit(1)
    )
    crop_code: str | None = None
    stage_code: str | None = None
    if active_cycle is not None:
        crop = db.get(Crop, active_cycle.crop_id)
        if crop is not None:
            crop_code = crop.code
            ctx = resolve_growth_stage_context(
                db, crop, farm.country_code, active_cycle, now.date()
            )
            stage_code = ctx.stage_code

    profile = None
    if payload.pest_code:
        profile = get_pest_profile(payload.pest_code)
    else:
        candidates = list_pest_profiles(crop_code=crop_code)
        profile = candidates[0] if candidates else get_pest_profile("FALL_ARMYWORM")

    mean_temp_c: float | None = None
    mean_humidity_pct: float | None = None
    recent_rain_mm: float | None = None
    coords = extract_field_coordinates(field, farm)
    if coords is not None:
        loc_hash = compute_location_hash(coords[0], coords[1])
        cutoff_weather = now - timedelta(days=14)
        w_rows = db.scalars(
            sa.select(WeatherObservation).where(WeatherObservation.location_hash == loc_hash)
        ).all()
        recent_w = [w for w in w_rows if _ensure_utc(w.observed_at) >= cutoff_weather]
        temps = [w.temp_c for w in recent_w if w.temp_c is not None]
        hums = [w.humidity_pct for w in recent_w if w.humidity_pct is not None]
        rains = [w.rainfall_mm for w in recent_w if w.rainfall_mm is not None]
        mean_temp_c = (sum(temps) / len(temps)) if temps else None
        mean_humidity_pct = (sum(hums) / len(hums)) if hums else None
        recent_rain_mm = sum(rains) if rains else None

    cutoff_reports = now - timedelta(days=30)
    org_reports = db.execute(
        sa.select(PestReport, Farm.admin_region)
        .join(Field, PestReport.field_id == Field.id)
        .join(Farm, Field.farm_id == Farm.id)
        .where(
            PestReport.organization_id == farm.organization_id,
            Farm.admin_region == farm.admin_region,
        )
    ).all()

    field_signals: list[PestReportSignal] = []
    affected_fields: set[UUID] = set()
    has_sim = field.is_simulated
    for rep, _region in org_reports:
        if _ensure_utc(rep.observed_at) < cutoff_reports:
            continue
        if payload.pest_code and rep.pest_code != payload.pest_code.strip().upper():
            continue
        if rep.is_simulated:
            has_sim = True
        affected_fields.add(rep.field_id)
        if rep.field_id == field.id:
            field_signals.append(
                PestReportSignal(
                    incidence_level=rep.incidence_level,
                    verified=(rep.verified_by is not None),
                )
            )

    calc = score_pest_risk(
        pest_profile=profile,
        pest_code_fallback=payload.pest_code,
        crop_code=crop_code,
        stage_code=stage_code,
        mean_temp_c=mean_temp_c,
        mean_humidity_pct=mean_humidity_pct,
        recent_rainfall_mm=recent_rain_mm,
        field_reports_30d=field_signals,
        regional_affected_fields_30d=len(affected_fields),
    )

    region_code = f"{farm.country_code.upper()}:{farm.admin_region.strip()}"
    risk = RiskAssessment(
        organization_id=farm.organization_id,
        region_code=region_code,
        field_id=field.id,
        risk_domain="PEST_RISK",
        risk_level=calc.risk_level.value,
        score=calc.score,
        confidence=calc.confidence,
        provenance_class=calc.provenance_class.value,
        limitations=calc.limitations,
        model_version_id=None,
        valid_from=now,
        valid_to=now + timedelta(days=payload.valid_days),
    )
    db.add(risk)
    db.flush()

    created_alert_id: UUID | None = None
    if payload.trigger_alert and calc.risk_level in {
        ClimateRiskLevel.HIGH,
        ClimateRiskLevel.CRITICAL,
    }:
        alert = Alert(
            organization_id=farm.organization_id,
            severity=calc.risk_level.value,
            category="PEST_RISK",
            title=f"{calc.risk_level.value} Pest Risk ({calc.pest_code}) — {field.name}"[:200],
            message=(
                f"Heuristic PestRisk estimate ({calc.engine_version}): score {calc.score:.2f} "
                f"(confidence {calc.confidence:.2f}). {calc.recommended_action}"
            ),
            source_risk_id=risk.id,
            issued_at=now,
            expires_at=now + timedelta(days=payload.valid_days),
            is_simulated=has_sim,
        )
        db.add(alert)
        db.flush()
        created_alert_id = alert.id

        member_ids = set(
            db.scalars(
                sa.select(Membership.user_id).where(
                    Membership.organization_id == farm.organization_id,
                    Membership.status == "ACTIVE",
                )
            ).all()
        )
        member_ids.add(farm.owner_user_id)
        for uid in member_ids:
            db.add(
                Notification(
                    organization_id=farm.organization_id,
                    user_id=uid,
                    alert_id=alert.id,
                    channel="IN_APP",
                    status="QUEUED",
                )
            )
        record_audit_event(
            db,
            action="alerts.create",
            resource_type="alert",
            resource_id=alert.id,
            actor_user_id=auth.user.id,
            organization_id=farm.organization_id,
            request_id=request_id_ctx.get(),
            metadata={"severity": alert.severity, "category": "PEST_RISK"},
        )

    record_audit_event(
        db,
        action="pest_risk.assess",
        resource_type="risk_assessment",
        resource_id=risk.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "field_id": str(field.id),
            "pest_code": calc.pest_code,
            "score": calc.score,
            "risk_level": calc.risk_level.value,
            "engine_version": calc.engine_version,
        },
    )
    db.commit()
    db.refresh(risk)
    return _to_risk_resp(
        risk,
        factors=calc.contributing_factors,
        recommended_action=calc.recommended_action,
        alert_id=created_alert_id,
        contains_simulated=has_sim,
    )


@router.get("/risk-assessments", response_model=PaginatedResponse[RiskAssessmentResponse])
def list_risk_assessments(
    field_id: UUID | None = Query(default=None),
    region_code: str | None = Query(default=None),
    risk_level: ClimateRiskLevel | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[RiskAssessmentResponse]:
    stmt = sa.select(RiskAssessment).where(RiskAssessment.risk_domain == "PEST_RISK")
    if field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        stmt = stmt.where(RiskAssessment.field_id == field.id)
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
            if any(r in _ORG_WIDE_READ_ROLES for r in get_org_roles(db, auth.user.id, oid)):
                org_wide_ids.append(oid)
            elif "farms:read" in get_org_permissions(db, auth.user.id, oid):
                farm_scoped_ids.append(oid)
        clauses: list[sa.ColumnElement[bool]] = []
        if org_wide_ids:
            clauses.append(RiskAssessment.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            member_farm_ids = sa.select(FarmMembership.farm_id).where(
                FarmMembership.user_id == auth.user.id
            )
            accessible_fields = (
                sa.select(Field.id)
                .join(Farm, Field.farm_id == Farm.id)
                .where(
                    Farm.organization_id.in_(farm_scoped_ids),
                    Farm.deleted_at.is_(None),
                    sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
                )
            )
            clauses.append(RiskAssessment.field_id.in_(accessible_fields))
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

    if region_code is not None:
        stmt = stmt.where(RiskAssessment.region_code == region_code.strip())
    if risk_level is not None:
        stmt = stmt.where(RiskAssessment.risk_level == risk_level.value)

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(RiskAssessment.valid_from.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_risk_resp(r) for r in rows]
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


@router.get("/regional-risk", response_model=RegionalPestRiskResponse)
def get_regional_pest_risk(
    organization_id: UUID | None = Query(default=None),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> RegionalPestRiskResponse:
    target_org_ids: list[UUID] = []
    if organization_id is not None:
        require_org_permission(db, auth, organization_id, "farms:read")
        target_org_ids = [organization_id]
    elif not auth.is_global_admin:
        active_orgs = db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == auth.user.id,
                Membership.status == "ACTIVE",
            )
        ).all()
        target_org_ids = [
            oid for oid in active_orgs if "farms:read" in get_org_permissions(db, auth.user.id, oid)
        ]

    now = datetime.now(UTC)
    cutoff_reports = now - timedelta(days=30)

    rep_stmt = (
        sa.select(PestReport, Farm.country_code, Farm.admin_region)
        .join(Field, PestReport.field_id == Field.id)
        .join(Farm, Field.farm_id == Farm.id)
        .where(Farm.deleted_at.is_(None))
    )
    risk_stmt = sa.select(RiskAssessment).where(RiskAssessment.risk_domain == "PEST_RISK")
    alert_stmt = sa.select(Alert).where(Alert.category == "PEST_RISK")

    if target_org_ids:
        rep_stmt = rep_stmt.where(PestReport.organization_id.in_(target_org_ids))
        risk_stmt = risk_stmt.where(RiskAssessment.organization_id.in_(target_org_ids))
        alert_stmt = alert_stmt.where(Alert.organization_id.in_(target_org_ids))
    elif not auth.is_global_admin:
        return RegionalPestRiskResponse(
            organization_id=organization_id,
            regions=[],
            engine_version=PESTRISK_ENGINE_VERSION,
            is_ml_model=False,
            limitations=PESTRISK_LIMITATIONS,
            contains_simulated=False,
        )

    region_data: dict[str, _RegionBucket] = {}

    def _bucket(code: str) -> _RegionBucket:
        if code not in region_data:
            region_data[code] = _RegionBucket()
        return region_data[code]

    for rep, cc, admin_reg in db.execute(rep_stmt).all():
        if _ensure_utc(rep.observed_at) < cutoff_reports:
            continue
        code = f"{cc.upper()}:{admin_reg.strip()}"
        b = _bucket(code)
        b.total += 1
        if rep.verified_by is not None:
            b.verified += 1
        b.fields.add(rep.field_id)
        if rep.is_simulated:
            b.sim = True

    active_alert_by_risk: set[UUID] = set()
    risk_by_id: dict[UUID, RiskAssessment] = {}
    for risk in db.scalars(risk_stmt).all():
        risk_by_id[risk.id] = risk
        if risk.valid_to is not None and _ensure_utc(risk.valid_to) < now:
            continue
        b = _bucket(risk.region_code)
        if _RISK_ORDER.get(risk.risk_level, 0) > _RISK_ORDER.get(b.highest_level, 0):
            b.highest_level = risk.risk_level
        vf = _ensure_utc(risk.valid_from)
        if b.latest_ts is None or vf >= b.latest_ts:
            b.latest_ts = vf
            b.latest_score = risk.score

    for alert in db.scalars(alert_stmt).all():
        if alert.expires_at is not None and _ensure_utc(alert.expires_at) < now:
            continue
        if alert.source_risk_id and alert.source_risk_id in risk_by_id:
            if alert.source_risk_id in active_alert_by_risk:
                continue
            active_alert_by_risk.add(alert.source_risk_id)
            r_code = risk_by_id[alert.source_risk_id].region_code
            b = _bucket(r_code)
            b.alerts += 1
            if alert.is_simulated:
                b.sim = True

    cells = [
        RegionalPestRiskCell(
            region_code=code,
            total_reports_30d=b.total,
            verified_reports_30d=b.verified,
            affected_fields_count=len(b.fields),
            highest_risk_level=ClimateRiskLevel(b.highest_level),
            latest_score=b.latest_score,
            active_alerts_count=b.alerts,
            provenance_class=ProvenanceClass.MODEL_ESTIMATE,
            engine_version=PESTRISK_ENGINE_VERSION,
            limitations=PESTRISK_LIMITATIONS,
            contains_simulated=b.sim,
        )
        for code, b in sorted(region_data.items())
    ]
    return RegionalPestRiskResponse(
        organization_id=organization_id,
        regions=cells,
        engine_version=PESTRISK_ENGINE_VERSION,
        is_ml_model=False,
        limitations=PESTRISK_LIMITATIONS,
        contains_simulated=any(c.contains_simulated for c in cells),
    )
