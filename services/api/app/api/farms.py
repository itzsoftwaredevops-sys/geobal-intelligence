"""Farm registry and farm-membership management routes (/api/v1/farms)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.schemas_agriculture import (
    FarmCreateRequest,
    FarmMemberAddRequest,
    FarmMemberResponse,
    FarmResponse,
    FarmUpdateRequest,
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
from app.core.schemas import PaginatedResponse, PaginationMeta, UserRole
from app.db.models import Farm, FarmMembership, Membership
from app.services.audit import record_audit_event
from app.services.geospatial import ewkt_to_geojson, geometry_to_ewkt, validate_geojson_point
from app.services.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_fingerprint,
    normalize_idempotency_key,
)

router = APIRouter(prefix="/api/v1/farms", tags=["Farms"])


def _to_farm_response(farm: Farm) -> FarmResponse:
    return FarmResponse(
        id=farm.id,
        organization_id=farm.organization_id,
        owner_user_id=farm.owner_user_id,
        name=farm.name,
        country_code=farm.country_code,
        admin_region=farm.admin_region,
        centroid=ewkt_to_geojson(farm.centroid),
        total_area_ha=farm.total_area_ha,
        is_simulated=farm.is_simulated,
        created_at=farm.created_at,
        updated_at=farm.updated_at,
    )


@router.post("/", response_model=FarmResponse, status_code=status.HTTP_201_CREATED)
def create_farm(
    payload: FarmCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FarmResponse:
    require_org_permission(db, auth, payload.organization_id, "farms:write")

    clean_idem = normalize_idempotency_key(idempotency_key)
    idem_record = None
    if clean_idem is not None:
        decision = begin_idempotency(
            db,
            key=clean_idem,
            user_id=auth.user.id,
            organization_id=payload.organization_id,
            method="POST",
            route_path="/api/v1/farms/",
            fingerprint=compute_request_fingerprint(payload.model_dump(mode="json")),
            metrics=request.app.state.metrics,
        )
        if decision.is_replay and decision.replay_body is not None:
            response.status_code = status.HTTP_200_OK
            return FarmResponse.model_validate(decision.replay_body)
        idem_record = decision.record

    centroid_ewkt: str | None = None
    if payload.centroid is not None:
        check = validate_geojson_point(payload.centroid)
        if not check.valid:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check.errors),
            )
        centroid_ewkt = geometry_to_ewkt(payload.centroid)

    farm = Farm(
        organization_id=payload.organization_id,
        owner_user_id=auth.user.id,
        name=payload.name.strip(),
        country_code=payload.country_code,
        admin_region=payload.admin_region.strip(),
        centroid=centroid_ewkt,
        total_area_ha=payload.total_area_ha,
    )
    db.add(farm)
    db.flush()

    db.add(
        FarmMembership(
            farm_id=farm.id,
            user_id=auth.user.id,
            access_level="OWNER",
            granted_by=auth.user.id,
        )
    )
    record_audit_event(
        db,
        action="farms.create",
        resource_type="farm",
        resource_id=farm.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.flush()
    db.refresh(farm)
    result = _to_farm_response(farm)
    complete_idempotency(
        idem_record,
        status_code=status.HTTP_201_CREATED,
        response_body=result.model_dump(mode="json"),
    )
    db.commit()
    return result


@router.get("/", response_model=PaginatedResponse[FarmResponse])
def list_farms(
    organization_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[FarmResponse]:
    base_stmt = sa.select(Farm).where(Farm.deleted_at.is_(None))
    if organization_id is not None:
        roles = require_org_permission(db, auth, organization_id, "farms:read")
        base_stmt = base_stmt.where(Farm.organization_id == organization_id)
        if not any(
            r
            in {
                UserRole.ORGANIZATION_ADMIN.value,
                UserRole.EXTENSION_OFFICER.value,
                UserRole.AGRONOMIST.value,
                UserRole.GLOBAL_ADMIN.value,
            }
            for r in roles
        ):
            member_farm_ids = sa.select(FarmMembership.farm_id).where(
                FarmMembership.user_id == auth.user.id
            )
            base_stmt = base_stmt.where(
                sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids))
            )
    elif not auth.is_global_admin:
        org_ids = sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        base_stmt = base_stmt.where(
            Farm.organization_id.in_(org_ids),
            sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
        )

    total = int(db.scalar(sa.select(sa.func.count()).select_from(base_stmt.subquery())) or 0)
    rows = db.scalars(
        base_stmt.order_by(Farm.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_farm_response(row) for row in rows]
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


@router.get("/{farm_id}", response_model=FarmResponse)
def get_farm(
    farm_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FarmResponse:
    farm = require_farm_access(db, auth, farm_id, "farms:read", write=False)
    return _to_farm_response(farm)


@router.patch("/{farm_id}", response_model=FarmResponse)
def update_farm(
    farm_id: UUID,
    payload: FarmUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FarmResponse:
    farm = require_farm_access(db, auth, farm_id, "farms:write", write=True)
    if payload.name is not None:
        farm.name = payload.name.strip()
    if payload.admin_region is not None:
        farm.admin_region = payload.admin_region.strip()
    if payload.total_area_ha is not None:
        farm.total_area_ha = payload.total_area_ha
    if payload.centroid is not None:
        check = validate_geojson_point(payload.centroid)
        if not check.valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check.errors),
            )
        farm.centroid = geometry_to_ewkt(payload.centroid)

    record_audit_event(
        db,
        action="farms.update",
        resource_type="farm",
        resource_id=farm.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(farm)
    return _to_farm_response(farm)


@router.delete("/{farm_id}", status_code=status.HTTP_200_OK)
def archive_farm(
    farm_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> dict[str, str]:
    farm = require_farm_access(db, auth, farm_id, "farms:write", write=True)
    farm.deleted_at = datetime.now(UTC)
    record_audit_event(
        db,
        action="farms.archive",
        resource_type="farm",
        resource_id=farm.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    return {"message": "Farm archived successfully."}


@router.post(
    "/{farm_id}/members",
    response_model=FarmMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_farm_member(
    farm_id: UUID,
    payload: FarmMemberAddRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FarmMemberResponse:
    farm = require_farm_access(db, auth, farm_id, "farms:write", write=True)

    # Target user must be an active member of the same organization.
    if not get_org_roles(db, payload.user_id, farm.organization_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target user is not an active member of this organization.",
        )

    existing = db.scalar(
        sa.select(FarmMembership).where(
            FarmMembership.farm_id == farm.id,
            FarmMembership.user_id == payload.user_id,
        )
    )
    if existing is not None:
        existing.access_level = payload.access_level
        membership = existing
    else:
        membership = FarmMembership(
            farm_id=farm.id,
            user_id=payload.user_id,
            access_level=payload.access_level,
            granted_by=auth.user.id,
        )
        db.add(membership)
        db.flush()

    record_audit_event(
        db,
        action="farm_memberships.upsert",
        resource_type="farm_membership",
        resource_id=membership.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"target_user_id": str(payload.user_id), "access_level": payload.access_level},
    )
    db.commit()
    db.refresh(membership)
    return FarmMemberResponse(
        id=membership.id,
        farm_id=membership.farm_id,
        user_id=membership.user_id,
        access_level=membership.access_level,
        granted_by=membership.granted_by,
        created_at=membership.created_at,
    )
