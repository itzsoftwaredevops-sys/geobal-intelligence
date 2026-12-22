"""GeoAgro satellite monitoring, spectral indices, trends & MapLibre layers (/api/v1/geo)."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.adapters.satellite import (
    SatelliteProviderError,
    SatelliteScenePayload,
    SpectralBandSamples,
)
from app.api.schemas_geo import (
    FieldComparisonItem,
    FieldComparisonResponse,
    FieldVegetationTrendsResponse,
    GeoSyncRequest,
    GeoSyncResponse,
    NdviLayerFeatureCollection,
    SatelliteObservationResponse,
    SatelliteSceneIngestRequest,
    SatelliteSceneIngestResponse,
    VegetationIndexResponse,
    VegetationTrendSummary,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_permissions,
    get_org_roles,
    require_farm_access,
)
from app.core.schemas import PaginatedResponse, PaginationMeta, UserRole, VegetationIndexType
from app.core.security import enforce_rate_limit
from app.db.models import (
    Farm,
    FarmMembership,
    Field,
    Membership,
    SatelliteObservation,
    VegetationIndex,
)
from app.services.audit import record_audit_event
from app.services.geo_agro import (
    DISCLAIMER_CODE,
    INDEX_FORMULAS,
    NON_DIAGNOSTIC_DISCLAIMER,
    evaluate_vegetation_anomaly,
    ingest_satellite_scene,
)
from app.services.geospatial import (
    bboxes_intersect,
    ewkt_to_geojson,
    extract_geometry_bbox,
    simplify_geojson_for_zoom,
)

router = APIRouter(prefix="/api/v1/geo", tags=["GeoAgro & Satellite Monitoring"])

_ORG_WIDE_READ_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.EXTENSION_OFFICER.value,
        UserRole.AGRONOMIST.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)


def _to_obs_resp(obs: SatelliteObservation) -> SatelliteObservationResponse:
    return SatelliteObservationResponse(
        id=obs.id,
        field_id=obs.field_id,
        provider_name=obs.provider_name,
        scene_id=obs.scene_id,
        sensor=obs.sensor,
        acquired_at=obs.acquired_at,
        cloud_cover_pct=obs.cloud_cover_pct,
        scl_quality_passed=obs.scl_quality_passed,
        raster_object_key=obs.raster_object_key,
        bbox=ewkt_to_geojson(obs.bbox),
        attribution=obs.attribution,
        is_simulated=obs.is_simulated,
    )


def _to_idx_resp(idx: VegetationIndex, obs: SatelliteObservation) -> VegetationIndexResponse:
    return VegetationIndexResponse(
        id=idx.id,
        satellite_observation_id=idx.satellite_observation_id,
        field_id=idx.field_id,
        index_type=VegetationIndexType(idx.index_type),
        formula=INDEX_FORMULAS.get(idx.index_type, ""),
        mean_val=idx.mean_val,
        median_val=idx.median_val,
        min_val=idx.min_val,
        max_val=idx.max_val,
        valid_pixel_pct=idx.valid_pixel_pct,
        cloud_cover_pct=obs.cloud_cover_pct,
        sensor=obs.sensor,
        acquired_at=obs.acquired_at,
        attribution=obs.attribution,
        anomaly_flag=idx.anomaly_flag,
        disclaimer_code=DISCLAIMER_CODE,
        disclaimer_text=NON_DIAGNOSTIC_DISCLAIMER,
        computed_at=idx.computed_at,
        is_simulated=obs.is_simulated,
    )


def _extract_field_bbox(
    field: Field, farm: Farm
) -> tuple[float, float, float, float] | None:
    for raw in (field.boundary, field.location_point, farm.centroid):
        geom = ewkt_to_geojson(raw)
        bbox = extract_geometry_bbox(geom)
        if bbox is not None:
            return bbox
    return None


def _parse_bbox_query(raw: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) != 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="bbox must contain 4 comma-separated floats: min_lon,min_lat,max_lon,max_lat.",
        )
    try:
        min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="bbox coordinates must be valid numbers.",
        ) from exc
    if not all(math.isfinite(v) for v in (min_lon, min_lat, max_lon, max_lat)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="bbox coordinates must be finite.",
        )
    if not (-180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "bbox must satisfy -180 <= min_lon < max_lon <= 180 "
                "and -90 <= min_lat < max_lat <= 90."
            ),
        )
    return min_lon, min_lat, max_lon, max_lat


# Declare /fields/compare BEFORE /fields/{field_id}/... so FastAPI never parses 'compare' as UUID.
@router.get("/fields/compare", response_model=FieldComparisonResponse)
def compare_fields(
    field_ids: list[UUID] = Query(..., min_length=2, max_length=10),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldComparisonResponse:
    items: list[FieldComparisonItem] = []
    contains_sim = False
    for fid in field_ids:
        field = db.get(Field, fid)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more requested fields could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

        latest_obs = db.scalar(
            sa.select(SatelliteObservation)
            .where(
                SatelliteObservation.field_id == field.id,
                SatelliteObservation.scl_quality_passed.is_(True),
            )
            .order_by(SatelliteObservation.acquired_at.desc())
            .limit(1)
        )
        ndvi_m: float | None = None
        evi_m: float | None = None
        ndwi_m: float | None = None
        valid_pct: float | None = None
        anomaly = False
        if latest_obs is not None:
            idx_rows = db.scalars(
                sa.select(VegetationIndex).where(
                    VegetationIndex.satellite_observation_id == latest_obs.id
                )
            ).all()
            for r in idx_rows:
                valid_pct = r.valid_pixel_pct
                if r.anomaly_flag:
                    anomaly = True
                if r.index_type == "NDVI":
                    ndvi_m = r.mean_val
                elif r.index_type == "EVI":
                    evi_m = r.mean_val
                elif r.index_type == "NDWI":
                    ndwi_m = r.mean_val
            if latest_obs.is_simulated:
                contains_sim = True

        if field.is_simulated:
            contains_sim = True
        items.append(
            FieldComparisonItem(
                field_id=field.id,
                farm_id=field.farm_id,
                field_name=field.name,
                computed_area_ha=field.computed_area_ha,
                latest_acquired_at=latest_obs.acquired_at if latest_obs else None,
                cloud_cover_pct=latest_obs.cloud_cover_pct if latest_obs else None,
                valid_pixel_pct=valid_pct,
                ndvi_mean=ndvi_m,
                evi_mean=evi_m,
                ndwi_mean=ndwi_m,
                anomaly_flag=anomaly,
                attribution=latest_obs.attribution if latest_obs else None,
                is_simulated=(field.is_simulated or bool(latest_obs and latest_obs.is_simulated)),
            )
        )

    return FieldComparisonResponse(
        disclaimer_code=DISCLAIMER_CODE,
        disclaimer_text=NON_DIAGNOSTIC_DISCLAIMER,
        fields=items,
        contains_simulated=contains_sim,
    )


@router.get(
    "/fields/{field_id}/satellite-observations",
    response_model=PaginatedResponse[SatelliteObservationResponse],
)
def list_satellite_observations(
    field_id: UUID,
    passed_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[SatelliteObservationResponse]:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    stmt = sa.select(SatelliteObservation).where(SatelliteObservation.field_id == field.id)
    if passed_only:
        stmt = stmt.where(SatelliteObservation.scl_quality_passed.is_(True))

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(SatelliteObservation.acquired_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_obs_resp(r) for r in rows]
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


@router.get(
    "/fields/{field_id}/vegetation-indices",
    response_model=FieldVegetationTrendsResponse,
)
def get_field_vegetation_indices(
    field_id: UUID,
    index_type: VegetationIndexType = Query(default=VegetationIndexType.NDVI),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> FieldVegetationTrendsResponse:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    require_farm_access(db, auth, field.farm_id, "farms:read", write=False)

    stmt = (
        sa.select(VegetationIndex, SatelliteObservation)
        .join(
            SatelliteObservation,
            VegetationIndex.satellite_observation_id == SatelliteObservation.id,
        )
        .where(
            VegetationIndex.field_id == field.id,
            VegetationIndex.index_type == index_type.value,
            SatelliteObservation.scl_quality_passed.is_(True),
        )
    )
    if start_date is not None:
        stmt = stmt.where(
            SatelliteObservation.acquired_at
            >= datetime(start_date.year, start_date.month, start_date.day, tzinfo=UTC)
        )
    if end_date is not None:
        stmt = stmt.where(
            SatelliteObservation.acquired_at
            <= datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=UTC)
        )

    rows = db.execute(stmt.order_by(SatelliteObservation.acquired_at.asc())).all()
    points = [_to_idx_resp(idx, obs) for idx, obs in rows]

    valid_means = [p.mean_val for p in points if p.mean_val is not None]
    if valid_means:
        latest_val = valid_means[-1]
        prior = valid_means[:-1]
        eval_res = evaluate_vegetation_anomaly(latest_val, prior)
    else:
        latest_val = None
        eval_res = evaluate_vegetation_anomaly(0.0, [])

    summary = VegetationTrendSummary(
        index_type=index_type,
        formula=INDEX_FORMULAS[index_type.value],
        valid_observation_count=len(points),
        latest_value=latest_val,
        baseline_mean=eval_res.baseline_mean if valid_means else None,
        delta_from_baseline=eval_res.delta if valid_means else None,
        z_score=eval_res.z_score if valid_means else None,
        baseline_status=eval_res.baseline_status,
        anomaly_detected=any(p.anomaly_flag for p in points),
        disclaimer_code=DISCLAIMER_CODE,
        disclaimer_text=NON_DIAGNOSTIC_DISCLAIMER,
    )
    return FieldVegetationTrendsResponse(
        field_id=field.id,
        index_type=index_type,
        summary=summary,
        points=points,
        contains_simulated=any(p.is_simulated for p in points),
    )


@router.post("/fields/{field_id}/sync", response_model=GeoSyncResponse)
def sync_field_satellite_scenes(
    field_id: UUID,
    payload: GeoSyncRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> GeoSyncResponse:
    if payload.start_date > payload.end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be less than or equal to end_date.",
        )
    if (payload.end_date - payload.start_date).days > 180:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Satellite sync date window cannot exceed 180 days.",
        )

    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "observations:write", write=True)
    enforce_rate_limit(
        request.app.state.cache, f"geo_sync:{auth.user.id}", max_attempts=20, window_seconds=300
    )

    bbox = _extract_field_bbox(field, farm)
    if bbox is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Field and parent farm have no geographic geometry configured.",
        )

    cfg = request.app.state.settings
    providers = list(request.app.state.satellite_providers)
    scenes: list[SatelliteScenePayload] | None = None
    active_provider_name = ""
    active_attribution = ""
    errors: list[str] = []

    for provider in providers:
        if not provider.is_configured:
            errors.append(f"{provider.provider_name}: not configured")
            continue
        try:
            scenes = provider.search_scenes(
                bbox=bbox,
                start_date=payload.start_date,
                end_date=payload.end_date,
                max_cloud_cover_pct=payload.max_cloud_cover_pct,
            )
            active_provider_name = provider.provider_name
            active_attribution = provider.attribution
            break
        except SatelliteProviderError as exc:
            errors.append(str(exc))

    if scenes is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "PROVIDER_UNAVAILABLE: No configured satellite provider returned scenes. "
                f"({'; '.join(errors) if errors else 'No providers configured.'})"
            ),
        )

    max_cloud = min(payload.max_cloud_cover_pct, cfg.geo_max_cloud_cover_pct)
    outcomes = [
        ingest_satellite_scene(
            db,
            field_id=field.id,
            scene=scene,
            max_cloud_cover_pct=max_cloud,
            min_valid_pixel_pct=cfg.geo_min_valid_pixel_pct,
        )
        for scene in scenes
    ]
    passed_count = sum(1 for o in outcomes if o.observation.scl_quality_passed)
    idx_count = sum(o.indices_created for o in outcomes)

    record_audit_event(
        db,
        action="geo.sync",
        resource_type="field",
        resource_id=field.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "provider": active_provider_name,
            "scenes_fetched": len(scenes),
            "scenes_passed_scl": passed_count,
            "indices_created": idx_count,
        },
    )
    db.commit()
    return GeoSyncResponse(
        field_id=field.id,
        provider_name=active_provider_name,
        scenes_fetched=len(scenes),
        scenes_passed_scl=passed_count,
        indices_created=idx_count,
        attribution=active_attribution,
        disclaimer_code=DISCLAIMER_CODE,
        disclaimer_text=NON_DIAGNOSTIC_DISCLAIMER,
        observations=[_to_obs_resp(o.observation) for o in outcomes],
    )


@router.post(
    "/fields/{field_id}/ingest-scene",
    response_model=SatelliteSceneIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_scene_manual(
    field_id: UUID,
    payload: SatelliteSceneIngestRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> SatelliteSceneIngestResponse:
    field = db.get(Field, field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "observations:write", write=True)
    bbox = _extract_field_bbox(field, farm)

    samples: SpectralBandSamples | None = None
    if payload.band_samples is not None:
        bs = payload.band_samples
        lengths = {len(bs.b02), len(bs.b04), len(bs.b08), len(bs.b11), len(bs.scl)}
        if len(lengths) != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="All spectral band arrays (b02, b04, b08, b11, scl) must have equal length.",
            )
        samples = SpectralBandSamples(
            b02=bs.b02, b04=bs.b04, b08=bs.b08, b11=bs.b11, scl=bs.scl
        )

    cfg = request.app.state.settings
    scene_payload = SatelliteScenePayload(
        provider_name=payload.provider_name.strip(),
        scene_id=payload.scene_id.strip(),
        sensor=payload.sensor.strip(),
        acquired_at=payload.acquired_at,
        cloud_cover_pct=payload.cloud_cover_pct,
        bbox=bbox,
        attribution=payload.attribution.strip(),
        raster_object_key=payload.raster_object_key,
        band_samples=samples,
        is_simulated=payload.is_simulated,
    )
    outcome = ingest_satellite_scene(
        db,
        field_id=field.id,
        scene=scene_payload,
        max_cloud_cover_pct=cfg.geo_max_cloud_cover_pct,
        min_valid_pixel_pct=cfg.geo_min_valid_pixel_pct,
    )
    record_audit_event(
        db,
        action="geo.ingest_scene",
        resource_type="satellite_observation",
        resource_id=outcome.observation.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "field_id": str(field.id),
            "scene_id": scene_payload.scene_id,
            "scl_quality_passed": outcome.observation.scl_quality_passed,
            "indices_created": outcome.indices_created,
        },
    )
    db.commit()
    db.refresh(outcome.observation)
    return SatelliteSceneIngestResponse(
        observation=_to_obs_resp(outcome.observation),
        indices_created=outcome.indices_created,
        indices=[_to_idx_resp(i, outcome.observation) for i in outcome.indices],
        rejection_reason=outcome.rejection_reason,
        disclaimer_code=DISCLAIMER_CODE,
        disclaimer_text=NON_DIAGNOSTIC_DISCLAIMER,
    )


@router.get("/layers/ndvi", response_model=NdviLayerFeatureCollection)
def get_ndvi_layer(
    bbox: str = Query(...),
    zoom: float = Query(default=12.0, ge=0.0, le=22.0),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> NdviLayerFeatureCollection:
    query_bbox = _parse_bbox_query(bbox)
    stmt = (
        sa.select(Field, Farm)
        .join(Farm, Field.farm_id == Farm.id)
        .where(Farm.deleted_at.is_(None))
    )
    if not auth.is_global_admin:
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
        clauses: list[sa.ColumnElement[bool]] = []
        if org_wide_ids:
            clauses.append(Field.organization_id.in_(org_wide_ids))
        if farm_scoped_ids:
            clauses.append(
                sa.and_(
                    Field.organization_id.in_(farm_scoped_ids),
                    sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
                )
            )
        if not clauses:
            return NdviLayerFeatureCollection(
                features=[],
                metadata={
                    "bbox": list(query_bbox),
                    "zoom": zoom,
                    "simplified": zoom < 13.0,
                    "disclaimer_code": DISCLAIMER_CODE,
                    "disclaimer_text": NON_DIAGNOSTIC_DISCLAIMER,
                    "attribution": "Contains modified Copernicus Sentinel data",
                    "contains_simulated": False,
                },
            )
        stmt = stmt.where(sa.or_(*clauses))

    features: list[dict[str, Any]] = []
    contains_sim = False
    attributions: set[str] = set()
    for field, farm in db.execute(stmt).all():
        geom = ewkt_to_geojson(field.boundary) or ewkt_to_geojson(field.location_point)
        if geom is None:
            geom = ewkt_to_geojson(farm.centroid)
        field_bbox = extract_geometry_bbox(geom)
        if geom is None or field_bbox is None or not bboxes_intersect(field_bbox, query_bbox):
            continue

        simplified_geom = simplify_geojson_for_zoom(geom, zoom)
        latest_row = db.execute(
            sa.select(VegetationIndex, SatelliteObservation)
            .join(
                SatelliteObservation,
                VegetationIndex.satellite_observation_id == SatelliteObservation.id,
            )
            .where(
                VegetationIndex.field_id == field.id,
                VegetationIndex.index_type == "NDVI",
                SatelliteObservation.scl_quality_passed.is_(True),
            )
            .order_by(SatelliteObservation.acquired_at.desc())
            .limit(1)
        ).first()
        ndvi_val: float | None = None
        valid_pct: float | None = None
        cloud_pct: float | None = None
        acquired_iso: str | None = None
        anomaly = False
        obs_sim = False
        attr_text: str | None = None
        if latest_row is not None:
            idx_obj, obs_obj = latest_row
            ndvi_val = idx_obj.mean_val
            valid_pct = idx_obj.valid_pixel_pct
            cloud_pct = obs_obj.cloud_cover_pct
            acquired_iso = obs_obj.acquired_at.isoformat()
            anomaly = idx_obj.anomaly_flag
            obs_sim = obs_obj.is_simulated
            attr_text = obs_obj.attribution
            attributions.add(obs_obj.attribution)

        is_sim = field.is_simulated or obs_sim
        if is_sim:
            contains_sim = True
        features.append(
            {
                "type": "Feature",
                "id": str(field.id),
                "geometry": simplified_geom,
                "properties": {
                    "field_id": str(field.id),
                    "farm_id": str(field.farm_id),
                    "field_name": field.name,
                    "computed_area_ha": field.computed_area_ha,
                    "ndvi_mean": ndvi_val,
                    "valid_pixel_pct": valid_pct,
                    "cloud_cover_pct": cloud_pct,
                    "acquired_at": acquired_iso,
                    "anomaly_flag": anomaly,
                    "attribution": attr_text,
                    "disclaimer_code": DISCLAIMER_CODE,
                    "is_simulated": is_sim,
                },
            }
        )

    return NdviLayerFeatureCollection(
        features=features,
        metadata={
            "bbox": list(query_bbox),
            "zoom": zoom,
            "simplified": zoom < 13.0,
            "feature_count": len(features),
            "disclaimer_code": DISCLAIMER_CODE,
            "disclaimer_text": NON_DIAGNOSTIC_DISCLAIMER,
            "attribution": (
                "; ".join(sorted(attributions))
                if attributions
                else "Contains modified Copernicus Sentinel data"
            ),
            "contains_simulated": contains_sim,
        },
    )
