"""Crop catalog, calendars, seasonal crop cycles, and field activities (/api/v1/crops)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.schemas_agriculture import (
    CropCalendarResponse,
    CropCatalogResponse,
    CropCycleCreateRequest,
    CropCycleResponse,
    CropCycleUpdateRequest,
    FieldActivityCreateRequest,
    FieldActivityResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import AuthContext, get_auth_context, get_db_session, require_farm_access
from app.db.models import Crop, CropCalendar, CropCycle, Field, FieldActivity
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/v1/crops", tags=["Crops"])


@router.get("/catalog", response_model=list[CropCatalogResponse])
def list_crop_catalog(
    db: Session = Depends(get_db_session),
) -> list[CropCatalogResponse]:
    crops = db.scalars(sa.select(Crop).where(Crop.active.is_(True)).order_by(Crop.code)).all()
    return [
        CropCatalogResponse(
            id=c.id,
            code=c.code,
            common_name=c.common_name,
            scientific_name=c.scientific_name,
            localized_names=c.localized_names,
            active=c.active,
        )
        for c in crops
    ]


@router.get("/calendars", response_model=list[CropCalendarResponse])
def list_crop_calendars(
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    crop_code: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
) -> list[CropCalendarResponse]:
    stmt = (
        sa.select(CropCalendar, Crop)
        .join(Crop, CropCalendar.crop_id == Crop.id)
        .order_by(Crop.code, CropCalendar.start_day_offset)
    )
    if country_code is not None:
        stmt = stmt.where(CropCalendar.country_code == country_code.upper())
    if crop_code is not None:
        stmt = stmt.where(Crop.code == crop_code.lower())
    rows = db.execute(stmt).all()
    return [
        CropCalendarResponse(
            id=cal.id,
            country_code=cal.country_code,
            region=cal.region,
            crop_id=crop.id,
            crop_code=crop.code,
            stage_code=cal.stage_code,
            stage_name=cal.stage_name,
            start_day_offset=cal.start_day_offset,
            end_day_offset=cal.end_day_offset,
            source_attribution=cal.source_attribution,
        )
        for cal, crop in rows
    ]


@router.post("/cycles", response_model=CropCycleResponse, status_code=status.HTTP_201_CREATED)
def create_crop_cycle(
    payload: CropCycleCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> CropCycleResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:write", write=True)

    if (
        payload.expected_harvest_date is not None
        and payload.expected_harvest_date < payload.planting_date
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="expected_harvest_date cannot be earlier than planting_date.",
        )

    crop = db.scalar(sa.select(Crop).where(Crop.code == payload.crop_code.lower().strip()))
    if crop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Crop '{payload.crop_code}' is not in the catalog.",
        )

    cycle = CropCycle(
        organization_id=field.organization_id,
        field_id=field.id,
        crop_id=crop.id,
        variety=payload.variety,
        planting_date=payload.planting_date,
        expected_harvest_date=payload.expected_harvest_date,
        status="ACTIVE",
    )
    db.add(cycle)
    db.flush()
    record_audit_event(
        db,
        action="crop_cycles.create",
        resource_type="crop_cycle",
        resource_id=cycle.id,
        actor_user_id=auth.user.id,
        organization_id=field.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"field_id": str(field.id), "crop_code": crop.code},
    )
    db.commit()
    db.refresh(cycle)
    return CropCycleResponse(
        id=cycle.id,
        organization_id=cycle.organization_id,
        field_id=cycle.field_id,
        crop_id=crop.id,
        crop_code=crop.code,
        variety=cycle.variety,
        planting_date=cycle.planting_date,
        expected_harvest_date=cycle.expected_harvest_date,
        actual_harvest_date=cycle.actual_harvest_date,
        status=cycle.status,
        yield_kg=cycle.yield_kg,
        is_simulated=cycle.is_simulated,
        created_at=cycle.created_at,
    )


@router.get("/cycles", response_model=list[CropCycleResponse])
def list_crop_cycles(
    field_id: UUID = Query(...),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[CropCycleResponse]:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    rows = db.execute(
        sa.select(CropCycle, Crop)
        .join(Crop, CropCycle.crop_id == Crop.id)
        .where(CropCycle.field_id == field.id)
        .order_by(CropCycle.planting_date.desc())
    ).all()
    return [
        CropCycleResponse(
            id=cycle.id,
            organization_id=cycle.organization_id,
            field_id=cycle.field_id,
            crop_id=crop.id,
            crop_code=crop.code,
            variety=cycle.variety,
            planting_date=cycle.planting_date,
            expected_harvest_date=cycle.expected_harvest_date,
            actual_harvest_date=cycle.actual_harvest_date,
            status=cycle.status,
            yield_kg=cycle.yield_kg,
            is_simulated=cycle.is_simulated,
            created_at=cycle.created_at,
        )
        for cycle, crop in rows
    ]


@router.patch("/cycles/{cycle_id}", response_model=CropCycleResponse)
def update_crop_cycle(
    cycle_id: UUID,
    payload: CropCycleUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> CropCycleResponse:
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

    if (
        payload.expected_harvest_date is not None
        and payload.expected_harvest_date < cycle.planting_date
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="expected_harvest_date cannot be earlier than planting_date.",
        )
    if (
        payload.actual_harvest_date is not None
        and payload.actual_harvest_date < cycle.planting_date
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="actual_harvest_date cannot be earlier than planting_date.",
        )

    if payload.variety is not None:
        cycle.variety = payload.variety
    if payload.expected_harvest_date is not None:
        cycle.expected_harvest_date = payload.expected_harvest_date
    if payload.actual_harvest_date is not None:
        cycle.actual_harvest_date = payload.actual_harvest_date
    if payload.status is not None:
        cycle.status = payload.status
    if payload.yield_kg is not None:
        cycle.yield_kg = payload.yield_kg

    crop = db.get(Crop, cycle.crop_id)
    assert crop is not None
    record_audit_event(
        db,
        action="crop_cycles.update",
        resource_type="crop_cycle",
        resource_id=cycle.id,
        actor_user_id=auth.user.id,
        organization_id=cycle.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(cycle)
    return CropCycleResponse(
        id=cycle.id,
        organization_id=cycle.organization_id,
        field_id=cycle.field_id,
        crop_id=crop.id,
        crop_code=crop.code,
        variety=cycle.variety,
        planting_date=cycle.planting_date,
        expected_harvest_date=cycle.expected_harvest_date,
        actual_harvest_date=cycle.actual_harvest_date,
        status=cycle.status,
        yield_kg=cycle.yield_kg,
        is_simulated=cycle.is_simulated,
        created_at=cycle.created_at,
    )


@router.post(
    "/activities",
    response_model=FieldActivityResponse,
    status_code=status.HTTP_201_CREATED,
)
def log_field_activity(
    payload: FieldActivityCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldActivityResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:write", write=True)

    if payload.crop_cycle_id is not None:
        cycle = db.get(CropCycle, payload.crop_cycle_id)
        if cycle is None or cycle.field_id != field.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Crop cycle not found on this field.",
            )

    activity = FieldActivity(
        organization_id=field.organization_id,
        field_id=field.id,
        crop_cycle_id=payload.crop_cycle_id,
        activity_type=payload.activity_type,
        input_details=payload.input_details,
        performed_by=auth.user.id,
        performed_at=payload.performed_at or datetime.now(UTC),
        notes=payload.notes,
    )
    db.add(activity)
    db.flush()
    record_audit_event(
        db,
        action="field_activities.create",
        resource_type="field_activity",
        resource_id=activity.id,
        actor_user_id=auth.user.id,
        organization_id=field.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"activity_type": payload.activity_type},
    )
    db.commit()
    db.refresh(activity)
    return FieldActivityResponse(
        id=activity.id,
        organization_id=activity.organization_id,
        field_id=activity.field_id,
        crop_cycle_id=activity.crop_cycle_id,
        activity_type=activity.activity_type,
        input_details=activity.input_details,
        performed_by=activity.performed_by,
        performed_at=activity.performed_at,
        notes=activity.notes,
        is_simulated=activity.is_simulated,
    )


@router.get("/activities", response_model=list[FieldActivityResponse])
def list_field_activities(
    field_id: UUID = Query(...),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[FieldActivityResponse]:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    rows = db.scalars(
        sa.select(FieldActivity)
        .where(FieldActivity.field_id == field.id)
        .order_by(FieldActivity.performed_at.desc())
    ).all()
    return [
        FieldActivityResponse(
            id=a.id,
            organization_id=a.organization_id,
            field_id=a.field_id,
            crop_cycle_id=a.crop_cycle_id,
            activity_type=a.activity_type,
            input_details=a.input_details,
            performed_by=a.performed_by,
            performed_at=a.performed_at,
            notes=a.notes,
            is_simulated=a.is_simulated,
        )
        for a in rows
    ]
