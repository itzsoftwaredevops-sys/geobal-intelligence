"""CropGrowth records, harvest logging, phenology timelines & anomalies (/api/v1/crop-growth)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_crop_growth import (
    CalendarMilestoneItem,
    CycleGrowthAnomaliesResponse,
    CycleGrowthTimelineResponse,
    GrowthAnomalyItem,
    GrowthRecordCreateRequest,
    GrowthRecordResponse,
    GrowthTimelineEvent,
    HarvestRecordRequest,
    HarvestRecordResponse,
)
from app.api.schemas_plant_health import GrowthStageContextResponse
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_permissions,
    get_org_roles,
    require_farm_access,
)
from app.core.schemas import (
    GrowthObservationSource,
    PaginatedResponse,
    PaginationMeta,
    ProvenanceClass,
    UserRole,
)
from app.db.models import (
    Crop,
    CropCalendar,
    CropCycle,
    Farm,
    FarmMembership,
    Field,
    FieldActivity,
    GrowthRecord,
    Membership,
    SatelliteObservation,
    VegetationIndex,
)
from app.services.audit import record_audit_event
from app.services.crop_growth import (
    PHENOLOGY_DISCLAIMER,
    CalendarStageSlice,
    GrowthRecordSlice,
    SatelliteNdviSlice,
    compute_yield_t_per_ha,
    detect_growth_anomalies,
    evaluate_stage_alignment,
)
from app.services.geo_agro import DISCLAIMER_CODE, NON_DIAGNOSTIC_DISCLAIMER
from app.services.plant_health import resolve_growth_stage_context

router = APIRouter(prefix="/api/v1/crop-growth", tags=["CropGrowth & Phenology"])

_ORG_WIDE_READ_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _date_to_utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def _require_growth_writer(db: Session, auth: AuthContext, farm_id: UUID) -> Farm:
    """Allow farm observations:write OR org agronomist expert_reviews:write."""
    farm = db.scalar(sa.select(Farm).where(Farm.id == farm_id, Farm.deleted_at.is_(None)))
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )
    if auth.is_global_admin:
        return farm
    if not get_org_roles(db, auth.user.id, farm.organization_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested farm could not be found in your scope.",
        )
    if "expert_reviews:write" in get_org_permissions(db, auth.user.id, farm.organization_id):
        return farm
    return require_farm_access(db, auth, farm.id, "observations:write", write=True)


def _source_provenance(
    source: str,
) -> tuple[Literal["FIELD_OBSERVED", "SATELLITE_PROXY"], ProvenanceClass]:
    if source == GrowthObservationSource.SATELLITE_PROXY.value:
        return "SATELLITE_PROXY", ProvenanceClass.MODEL_ESTIMATE
    return "FIELD_OBSERVED", ProvenanceClass.OBSERVED


def _to_growth_resp(row: GrowthRecord, cycle: CropCycle) -> GrowthRecordResponse:
    obs_dt = _ensure_utc(row.observed_at)
    dap = (obs_dt.date() - cycle.planting_date).days
    src_kind, prov = _source_provenance(row.source)
    return GrowthRecordResponse(
        id=row.id,
        organization_id=row.organization_id,
        crop_cycle_id=row.crop_cycle_id,
        field_id=cycle.field_id,
        stage_code=row.stage_code,
        stage_label=row.stage_label,
        days_after_planting=dap,
        observed_height_cm=row.observed_height_cm,
        health_note=row.health_note,
        source=row.source,
        source_kind=src_kind,
        provenance_class=prov,
        recorded_by=row.recorded_by,
        observed_at=obs_dt,
        is_simulated=row.is_simulated,
    )


def _load_calendar_rows(db: Session, crop_id: UUID, country_code: str) -> list[CropCalendar]:
    rows = db.scalars(
        sa.select(CropCalendar)
        .where(
            CropCalendar.crop_id == crop_id,
            CropCalendar.country_code == country_code.upper(),
        )
        .order_by(CropCalendar.start_day_offset.asc())
    ).all()
    if rows:
        return list(rows)
    return list(
        db.scalars(
            sa.select(CropCalendar)
            .where(CropCalendar.crop_id == crop_id)
            .order_by(CropCalendar.start_day_offset.asc())
        ).all()
    )


def _load_in_cycle_ndvi(
    db: Session,
    field_id: UUID,
    start_date: date,
    end_date: date,
) -> list[tuple[VegetationIndex, SatelliteObservation]]:
    start_dt = _date_to_utc(start_date)
    end_dt = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=UTC)
    rows = db.execute(
        sa.select(VegetationIndex, SatelliteObservation)
        .join(
            SatelliteObservation,
            VegetationIndex.satellite_observation_id == SatelliteObservation.id,
        )
        .where(
            VegetationIndex.field_id == field_id,
            VegetationIndex.index_type == "NDVI",
            SatelliteObservation.scl_quality_passed.is_(True),
            SatelliteObservation.acquired_at >= start_dt,
            SatelliteObservation.acquired_at <= end_dt,
            VegetationIndex.mean_val.is_not(None),
        )
        .order_by(SatelliteObservation.acquired_at.asc())
    ).all()
    return [(idx, obs) for idx, obs in rows]


@router.post(
    "/growth-records",
    response_model=GrowthRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_growth_record(
    payload: GrowthRecordCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> GrowthRecordResponse:
    cycle = db.get(CropCycle, payload.crop_cycle_id)
    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested crop cycle could not be found in your scope.",
        )
    field = db.get(Field, cycle.field_id)
    if field is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    farm = _require_growth_writer(db, auth, field.farm_id)

    clean_idem = idempotency_key.strip()[:128] if idempotency_key else None
    cache_key = f"growth_idem:{farm.organization_id}:{clean_idem}" if clean_idem else None
    if cache_key is not None:
        existing_id = request.app.state.cache.get(cache_key)
        if existing_id:
            try:
                existing_row = db.get(GrowthRecord, UUID(existing_id))
                if existing_row is not None:
                    response.status_code = status.HTTP_200_OK
                    return _to_growth_resp(existing_row, cycle)
            except ValueError:
                pass

    obs_dt = _ensure_utc(payload.observed_at) if payload.observed_at else datetime.now(UTC)
    if obs_dt.date() < cycle.planting_date - timedelta(days=14):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="observed_at cannot be more than 14 days prior to cycle planting_date.",
        )

    rec = GrowthRecord(
        organization_id=farm.organization_id,
        crop_cycle_id=cycle.id,
        stage_code=payload.stage_code.strip().upper(),
        stage_label=payload.stage_label.strip(),
        observed_height_cm=payload.observed_height_cm,
        health_note=payload.health_note.strip() if payload.health_note else None,
        source=payload.source.value,
        recorded_by=auth.user.id,
        observed_at=obs_dt,
        is_simulated=(payload.is_simulated or cycle.is_simulated or field.is_simulated),
    )
    db.add(rec)
    db.flush()
    record_audit_event(
        db,
        action="growth_records.create",
        resource_type="growth_record",
        resource_id=rec.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"crop_cycle_id": str(cycle.id), "stage_code": rec.stage_code},
    )
    db.commit()
    db.refresh(rec)
    if cache_key is not None:
        request.app.state.cache.set(cache_key, str(rec.id), ttl_seconds=86400)
    return _to_growth_resp(rec, cycle)


@router.get("/growth-records", response_model=PaginatedResponse[GrowthRecordResponse])
def list_growth_records(
    crop_cycle_id: UUID | None = Query(default=None),
    field_id: UUID | None = Query(default=None),
    source: GrowthObservationSource | None = Query(default=None),
    stage_code: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[GrowthRecordResponse]:
    stmt = (
        sa.select(GrowthRecord, CropCycle)
        .join(CropCycle, GrowthRecord.crop_cycle_id == CropCycle.id)
        .join(Field, CropCycle.field_id == Field.id)
        .join(Farm, Field.farm_id == Farm.id)
        .where(Farm.deleted_at.is_(None))
    )
    if crop_cycle_id is not None:
        cycle = db.get(CropCycle, crop_cycle_id)
        if cycle is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested crop cycle could not be found in your scope.",
            )
        field = db.get(Field, cycle.field_id)
        if field is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        stmt = stmt.where(GrowthRecord.crop_cycle_id == cycle.id)
    elif field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        stmt = stmt.where(CropCycle.field_id == field.id)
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
            clauses.append(GrowthRecord.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            clauses.append(
                sa.and_(
                    GrowthRecord.organization_id.in_(farm_scoped_ids),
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

    if source is not None:
        stmt = stmt.where(GrowthRecord.source == source.value)
    if stage_code is not None:
        stmt = stmt.where(GrowthRecord.stage_code == stage_code.strip().upper())

    all_rows = db.execute(stmt.order_by(GrowthRecord.observed_at.desc())).all()
    total = len(all_rows)
    start = (page - 1) * page_size
    page_rows = all_rows[start : start + page_size]
    items = [_to_growth_resp(rec, cyc) for rec, cyc in page_rows]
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


@router.post("/cycles/{cycle_id}/harvest", response_model=HarvestRecordResponse)
def record_cycle_harvest(
    cycle_id: UUID,
    payload: HarvestRecordRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> HarvestRecordResponse:
    cycle = db.get(CropCycle, cycle_id)
    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested crop cycle could not be found in your scope.",
        )
    field = db.get(Field, cycle.field_id)
    if field is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    require_farm_access(db, auth, field.farm_id, "farms:write", write=True)

    if payload.actual_harvest_date < cycle.planting_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="actual_harvest_date cannot be earlier than planting_date.",
        )

    cycle.actual_harvest_date = payload.actual_harvest_date
    cycle.yield_kg = payload.yield_kg
    cycle.status = "HARVESTED"

    if payload.notes:
        db.add(
            FieldActivity(
                organization_id=field.organization_id,
                field_id=field.id,
                crop_cycle_id=cycle.id,
                activity_type="HARVEST",
                input_details=(
                    {"yield_kg": payload.yield_kg} if payload.yield_kg is not None else {}
                ),
                performed_by=auth.user.id,
                performed_at=_date_to_utc(payload.actual_harvest_date),
                notes=payload.notes.strip(),
                is_simulated=cycle.is_simulated,
            )
        )

    crop = db.get(Crop, cycle.crop_id)
    assert crop is not None
    record_audit_event(
        db,
        action="crop_cycles.harvest",
        resource_type="crop_cycle",
        resource_id=cycle.id,
        actor_user_id=auth.user.id,
        organization_id=cycle.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "actual_harvest_date": payload.actual_harvest_date.isoformat(),
            "yield_kg": payload.yield_kg,
        },
    )
    db.commit()
    db.refresh(cycle)
    return HarvestRecordResponse(
        crop_cycle_id=cycle.id,
        field_id=field.id,
        crop_code=crop.code,
        planting_date=cycle.planting_date,
        actual_harvest_date=payload.actual_harvest_date,
        cycle_duration_days=(payload.actual_harvest_date - cycle.planting_date).days,
        status=cycle.status,
        yield_kg=cycle.yield_kg,
        field_area_ha=field.computed_area_ha,
        yield_t_per_ha=compute_yield_t_per_ha(cycle.yield_kg, field.computed_area_ha),
        is_simulated=cycle.is_simulated,
    )


@router.get("/cycles/{cycle_id}/timeline", response_model=CycleGrowthTimelineResponse)
def get_cycle_growth_timeline(
    cycle_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> CycleGrowthTimelineResponse:
    cycle = db.get(CropCycle, cycle_id)
    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested crop cycle could not be found in your scope.",
        )
    field = db.get(Field, cycle.field_id)
    if field is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    farm = require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
    crop = db.get(Crop, cycle.crop_id)
    assert crop is not None

    today = datetime.now(UTC).date()
    ref_date = cycle.actual_harvest_date or today
    cal_rows = _load_calendar_rows(db, crop.id, farm.country_code)
    cal_slices = [
        CalendarStageSlice(
            stage_code=c.stage_code,
            stage_name=c.stage_name,
            start_day_offset=c.start_day_offset,
            end_day_offset=c.end_day_offset,
        )
        for c in cal_rows
    ]
    milestones = [
        CalendarMilestoneItem(
            stage_code=c.stage_code,
            stage_name=c.stage_name,
            start_day_offset=c.start_day_offset,
            end_day_offset=c.end_day_offset,
            expected_start_date=cycle.planting_date + timedelta(days=c.start_day_offset),
            expected_end_date=cycle.planting_date + timedelta(days=c.end_day_offset),
            source_attribution=c.source_attribution,
        )
        for c in cal_rows
    ]

    stage_ctx = resolve_growth_stage_context(db, crop, farm.country_code, cycle, ref_date)
    stage_resp = GrowthStageContextResponse(
        crop_code=stage_ctx.crop_code,
        crop_name=stage_ctx.crop_name,
        crop_cycle_id=stage_ctx.crop_cycle_id,
        planting_date=stage_ctx.planting_date,
        days_after_planting=stage_ctx.days_after_planting,
        stage_code=stage_ctx.stage_code,
        stage_name=stage_ctx.stage_name,
        calendar_attribution=stage_ctx.calendar_attribution,
        context_note=stage_ctx.context_note,
    )

    events: list[GrowthTimelineEvent] = [
        GrowthTimelineEvent(
            event_type="PLANTING",
            id=f"planting:{cycle.id}",
            occurred_at=_date_to_utc(cycle.planting_date),
            days_after_planting=0,
            source_kind="FIELD_OBSERVED",
            provenance_class=ProvenanceClass.OBSERVED,
            title=f"Planting — {crop.common_name}",
            summary=(
                f"Planted {crop.common_name}"
                + (f" ({cycle.variety})" if cycle.variety else "")
                + f" on {cycle.planting_date.isoformat()}."
            ),
            metrics={},
            is_simulated=cycle.is_simulated,
        )
    ]

    growth_rows = db.scalars(
        sa.select(GrowthRecord)
        .where(GrowthRecord.crop_cycle_id == cycle.id)
        .order_by(GrowthRecord.observed_at.asc())
    ).all()
    field_growth_rows: list[GrowthRecord] = []
    for g in growth_rows:
        g_dt = _ensure_utc(g.observed_at)
        src_kind, prov = _source_provenance(g.source)
        if src_kind == "FIELD_OBSERVED":
            field_growth_rows.append(g)
        events.append(
            GrowthTimelineEvent(
                event_type="GROWTH_OBSERVATION",
                id=str(g.id),
                occurred_at=g_dt,
                days_after_planting=(g_dt.date() - cycle.planting_date).days,
                source_kind=src_kind,
                provenance_class=prov,
                title=f"Stage: {g.stage_label} ({g.stage_code})",
                summary=g.health_note or f"Recorded by {g.source}.",
                metrics=(
                    {"observed_height_cm": g.observed_height_cm}
                    if g.observed_height_cm is not None
                    else {}
                ),
                is_simulated=g.is_simulated,
            )
        )

    act_rows = db.scalars(
        sa.select(FieldActivity)
        .where(FieldActivity.crop_cycle_id == cycle.id)
        .order_by(FieldActivity.performed_at.asc())
    ).all()
    for act in act_rows:
        a_dt = _ensure_utc(act.performed_at)
        events.append(
            GrowthTimelineEvent(
                event_type="FIELD_ACTIVITY",
                id=str(act.id),
                occurred_at=a_dt,
                days_after_planting=(a_dt.date() - cycle.planting_date).days,
                source_kind="FIELD_OBSERVED",
                provenance_class=ProvenanceClass.OBSERVED,
                title=f"Activity: {act.activity_type}",
                summary=act.notes or f"Logged {act.activity_type.lower()} activity.",
                metrics=dict(act.input_details or {}),
                is_simulated=act.is_simulated,
            )
        )

    ndvi_rows = _load_in_cycle_ndvi(db, field.id, cycle.planting_date, ref_date)
    for idx_obj, obs_obj in ndvi_rows:
        o_dt = _ensure_utc(obs_obj.acquired_at)
        events.append(
            GrowthTimelineEvent(
                event_type="VEGETATION_PROXY",
                id=str(idx_obj.id),
                occurred_at=o_dt,
                days_after_planting=(o_dt.date() - cycle.planting_date).days,
                source_kind="SATELLITE_PROXY",
                provenance_class=ProvenanceClass.MODEL_ESTIMATE,
                title="Satellite NDVI Proxy (SCL-Passed)",
                summary=(
                    f"NDVI mean={idx_obj.mean_val:.3f}, valid={idx_obj.valid_pixel_pct:.1f}%."
                    + (" Anomaly flagged." if idx_obj.anomaly_flag else "")
                    + f" ({DISCLAIMER_CODE})"
                ),
                metrics={
                    "ndvi_mean": idx_obj.mean_val,
                    "valid_pixel_pct": idx_obj.valid_pixel_pct,
                    "cloud_cover_pct": obs_obj.cloud_cover_pct,
                    "anomaly_flag": idx_obj.anomaly_flag,
                    "attribution": obs_obj.attribution,
                },
                is_simulated=obs_obj.is_simulated,
            )
        )

    if cycle.actual_harvest_date is not None:
        yield_t_ha = compute_yield_t_per_ha(cycle.yield_kg, field.computed_area_ha)
        events.append(
            GrowthTimelineEvent(
                event_type="HARVEST",
                id=f"harvest:{cycle.id}",
                occurred_at=_date_to_utc(cycle.actual_harvest_date),
                days_after_planting=(cycle.actual_harvest_date - cycle.planting_date).days,
                source_kind="FIELD_OBSERVED",
                provenance_class=ProvenanceClass.OBSERVED,
                title=f"Harvest — {crop.common_name}",
                summary=(
                    f"Harvested on {cycle.actual_harvest_date.isoformat()}."
                    + (f" Yield: {cycle.yield_kg:.1f} kg." if cycle.yield_kg is not None else "")
                ),
                metrics={
                    k: v
                    for k, v in (("yield_kg", cycle.yield_kg), ("yield_t_per_ha", yield_t_ha))
                    if v is not None
                },
                is_simulated=cycle.is_simulated,
            )
        )

    events.sort(key=lambda e: e.occurred_at)

    latest_field_stage: str | None = None
    if field_growth_rows:
        latest_g = field_growth_rows[-1]
        latest_field_stage = latest_g.stage_code
        obs_dap = (_ensure_utc(latest_g.observed_at).date() - cycle.planting_date).days
        obs_stage_ctx = resolve_growth_stage_context(
            db, crop, farm.country_code, cycle, cycle.planting_date + timedelta(days=obs_dap)
        )
        alignment_status, _offset = evaluate_stage_alignment(
            cal_slices, obs_stage_ctx.stage_code, latest_field_stage
        )
    else:
        alignment_status, _offset = evaluate_stage_alignment(
            cal_slices, stage_ctx.stage_code, None
        )

    return CycleGrowthTimelineResponse(
        crop_cycle_id=cycle.id,
        field_id=field.id,
        farm_id=farm.id,
        organization_id=farm.organization_id,
        crop_code=crop.code,
        crop_name=crop.common_name,
        variety=cycle.variety,
        status=cycle.status,
        planting_date=cycle.planting_date,
        expected_harvest_date=cycle.expected_harvest_date,
        actual_harvest_date=cycle.actual_harvest_date,
        days_since_planting=(ref_date - cycle.planting_date).days,
        yield_kg=cycle.yield_kg,
        yield_t_per_ha=compute_yield_t_per_ha(cycle.yield_kg, field.computed_area_ha),
        expected_calendar_stage=stage_resp,
        latest_field_stage_code=latest_field_stage,
        stage_alignment_status=alignment_status,
        calendar_milestones=milestones,
        events=events,
        phenology_disclaimer=PHENOLOGY_DISCLAIMER,
        non_diagnostic_disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
        contains_simulated=any(e.is_simulated for e in events) or field.is_simulated,
    )


@router.get("/cycles/{cycle_id}/anomalies", response_model=CycleGrowthAnomaliesResponse)
def get_cycle_growth_anomalies(
    cycle_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> CycleGrowthAnomaliesResponse:
    cycle = db.get(CropCycle, cycle_id)
    if cycle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested crop cycle could not be found in your scope.",
        )
    field = db.get(Field, cycle.field_id)
    if field is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Field not found.")
    farm = require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
    crop = db.get(Crop, cycle.crop_id)
    assert crop is not None

    ref_date = cycle.actual_harvest_date or datetime.now(UTC).date()
    cal_rows = _load_calendar_rows(db, crop.id, farm.country_code)
    cal_slices = [
        CalendarStageSlice(
            stage_code=c.stage_code,
            stage_name=c.stage_name,
            start_day_offset=c.start_day_offset,
            end_day_offset=c.end_day_offset,
        )
        for c in cal_rows
    ]

    growth_rows = db.scalars(
        sa.select(GrowthRecord)
        .where(
            GrowthRecord.crop_cycle_id == cycle.id,
            GrowthRecord.source != GrowthObservationSource.SATELLITE_PROXY.value,
        )
        .order_by(GrowthRecord.observed_at.asc())
    ).all()
    field_slices = [
        GrowthRecordSlice(
            stage_code=g.stage_code,
            observed_date=_ensure_utc(g.observed_at).date(),
            days_after_planting=(_ensure_utc(g.observed_at).date() - cycle.planting_date).days,
            observed_height_cm=g.observed_height_cm,
            source=g.source,
        )
        for g in growth_rows
    ]

    ndvi_rows = _load_in_cycle_ndvi(db, field.id, cycle.planting_date, ref_date)
    ndvi_slices = [
        SatelliteNdviSlice(
            acquired_date=_ensure_utc(obs.acquired_at).date(),
            ndvi_mean=float(idx.mean_val),
            anomaly_flag=idx.anomaly_flag,
            valid_pixel_pct=idx.valid_pixel_pct,
        )
        for idx, obs in ndvi_rows
        if idx.mean_val is not None
    ]

    report = detect_growth_anomalies(
        crop_code=crop.code,
        cycle_status=cycle.status,
        planting_date=cycle.planting_date,
        expected_harvest_date=cycle.expected_harvest_date,
        reference_date=ref_date,
        calendar_stages=cal_slices,
        field_growth_records=field_slices,
        ndvi_points=ndvi_slices,
    )
    has_sim = (
        cycle.is_simulated
        or field.is_simulated
        or any(g.is_simulated for g in growth_rows)
        or any(obs.is_simulated for _idx, obs in ndvi_rows)
    )
    return CycleGrowthAnomaliesResponse(
        crop_cycle_id=cycle.id,
        field_id=field.id,
        crop_code=crop.code,
        overall_status=report.overall_status,
        stage_alignment_status=report.stage_alignment_status,
        field_observations_count=len(field_slices),
        satellite_observations_count=len(ndvi_slices),
        anomalies=[
            GrowthAnomalyItem(
                code=a.code,
                severity=a.severity,
                source_kind=a.source_kind,
                provenance_class=a.provenance_class,
                title=a.title,
                detail=a.detail,
                disclaimer_code=a.disclaimer_code,
            )
            for a in report.anomalies
        ],
        phenology_disclaimer=report.phenology_disclaimer,
        non_diagnostic_disclaimer=report.non_diagnostic_disclaimer,
        contains_simulated=has_sim,
    )
