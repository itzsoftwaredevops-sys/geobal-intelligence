"""Field registry and EPSG:4326 geometry validation routes (/api/v1/fields)."""

from __future__ import annotations

import math
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_agriculture import (
    FieldCreateRequest,
    FieldResponse,
    FieldUpdateRequest,
    GeometryValidateRequest,
    GeometryValidateResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    require_farm_access,
)
from app.core.schemas import PaginatedResponse, PaginationMeta
from app.db.models import Farm, FarmMembership, Field, Membership
from app.services.audit import record_audit_event
from app.services.geospatial import (
    MAX_REVIEW_AREA_HA,
    ewkt_to_geojson,
    geometry_to_ewkt,
    validate_geojson_geometry,
    validate_geojson_point,
    validate_geojson_polygon,
)
from app.services.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_fingerprint,
    normalize_idempotency_key,
)

router = APIRouter(prefix="/api/v1/fields", tags=["Fields"])


def _to_field_response(field: Field) -> FieldResponse:
    area = field.computed_area_ha
    return FieldResponse(
        id=field.id,
        organization_id=field.organization_id,
        farm_id=field.farm_id,
        name=field.name,
        boundary=ewkt_to_geojson(field.boundary),
        location_point=ewkt_to_geojson(field.location_point),
        computed_area_ha=area,
        area_review_required=bool(area is not None and area > MAX_REVIEW_AREA_HA),
        soil_type=field.soil_type,
        irrigation_type=field.irrigation_type,
        is_simulated=field.is_simulated,
        created_at=field.created_at,
    )


@router.post("/validate-geometry", response_model=GeometryValidateResponse)
def validate_geometry(
    payload: GeometryValidateRequest,
    _auth: AuthContext = Depends(get_auth_context),
) -> GeometryValidateResponse:
    res = validate_geojson_geometry(payload.geometry)
    return GeometryValidateResponse(
        valid=res.valid,
        geometry_type=res.geometry_type,
        vertex_count=res.vertex_count,
        computed_area_ha=res.computed_area_ha,
        area_review_required=res.area_review_required,
        errors=res.errors,
    )


@router.post("/", response_model=FieldResponse, status_code=status.HTTP_201_CREATED)
def create_field(
    payload: FieldCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldResponse:
    farm = require_farm_access(db, auth, payload.farm_id, "farms:write", write=True)

    clean_idem = normalize_idempotency_key(idempotency_key)
    idem_record = None
    if clean_idem is not None:
        decision = begin_idempotency(
            db,
            key=clean_idem,
            user_id=auth.user.id,
            organization_id=farm.organization_id,
            method="POST",
            route_path="/api/v1/fields/",
            fingerprint=compute_request_fingerprint(payload.model_dump(mode="json")),
            metrics=request.app.state.metrics,
        )
        if decision.is_replay and decision.replay_body is not None:
            response.status_code = status.HTTP_200_OK
            return FieldResponse.model_validate(decision.replay_body)
        idem_record = decision.record

    boundary_ewkt: str | None = None
    computed_area_ha: float | None = None
    if payload.boundary is not None:
        check = validate_geojson_polygon(payload.boundary)
        if not check.valid:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check.errors),
            )
        boundary_ewkt = geometry_to_ewkt(payload.boundary)
        computed_area_ha = check.computed_area_ha

    point_ewkt: str | None = None
    if payload.location_point is not None:
        check_pt = validate_geojson_point(payload.location_point)
        if not check_pt.valid:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check_pt.errors),
            )
        point_ewkt = geometry_to_ewkt(payload.location_point)

    field = Field(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        name=payload.name.strip(),
        boundary=boundary_ewkt,
        location_point=point_ewkt,
        computed_area_ha=computed_area_ha,
        soil_type=payload.soil_type,
        irrigation_type=payload.irrigation_type,
    )
    db.add(field)
    db.flush()
    record_audit_event(
        db,
        action="fields.create",
        resource_type="field",
        resource_id=field.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"farm_id": str(farm.id), "computed_area_ha": computed_area_ha},
    )
    db.flush()
    db.refresh(field)
    result = _to_field_response(field)
    complete_idempotency(
        idem_record,
        status_code=status.HTTP_201_CREATED,
        response_body=result.model_dump(mode="json"),
    )
    db.commit()
    return result


@router.get("/", response_model=PaginatedResponse[FieldResponse])
def list_fields(
    farm_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[FieldResponse]:
    base_stmt = (
        sa.select(Field)
        .join(Farm, Field.farm_id == Farm.id)
        .where(Farm.deleted_at.is_(None))
    )
    if farm_id is not None:
        require_farm_access(db, auth, farm_id, "farms:read", write=False)
        base_stmt = base_stmt.where(Field.farm_id == farm_id)
    elif not auth.is_global_admin:
        org_ids = sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        base_stmt = base_stmt.where(
            Field.organization_id.in_(org_ids),
            sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
        )

    total = int(db.scalar(sa.select(sa.func.count()).select_from(base_stmt.subquery())) or 0)
    rows = db.scalars(
        base_stmt.order_by(Field.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_field_response(r) for r in rows]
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


@router.get("/{field_id}", response_model=FieldResponse)
def get_field(
    field_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldResponse:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
    return _to_field_response(field)


@router.patch("/{field_id}", response_model=FieldResponse)
def update_field(
    field_id: UUID,
    payload: FieldUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldResponse:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:write", write=True)

    if payload.name is not None:
        field.name = payload.name.strip()
    if payload.soil_type is not None:
        field.soil_type = payload.soil_type
    if payload.irrigation_type is not None:
        field.irrigation_type = payload.irrigation_type
    if payload.boundary is not None:
        check = validate_geojson_polygon(payload.boundary)
        if not check.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check.errors),
            )
        field.boundary = geometry_to_ewkt(payload.boundary)
        field.computed_area_ha = check.computed_area_ha
    if payload.location_point is not None:
        check_pt = validate_geojson_point(payload.location_point)
        if not check_pt.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check_pt.errors),
            )
        field.location_point = geometry_to_ewkt(payload.location_point)

    record_audit_event(
        db,
        action="fields.update",
        resource_type="field",
        resource_id=field.id,
        actor_user_id=auth.user.id,
        organization_id=field.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(field)
    return _to_field_response(field)
