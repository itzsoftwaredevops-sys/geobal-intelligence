"""Institutional FoodSecurity intelligence routes (/api/v1/institutions)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.schemas_food_security import (
    InstitutionalGrantCreateRequest,
    InstitutionalOverviewResponse,
    RegionalIndicatorResponse,
    RegionalIndicatorsListResponse,
    VulnerabilityMapResponse,
)
from app.api.schemas_identity import DataAccessGrantResponse
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_roles,
    require_org_permission,
)
from app.core.schemas import ProvenanceClass, UserRole, VulnerabilityLevel
from app.db.models import (
    CropCycle,
    DataAccessGrant,
    Diagnosis,
    Farm,
    Field,
    Membership,
    Observation,
    Organization,
    PestReport,
    RiskAssessment,
    SatelliteObservation,
    VegetationIndex,
    WeatherObservation,
)
from app.services.agro_climate import compute_location_hash, extract_field_coordinates
from app.services.audit import record_audit_event
from app.services.crop_growth import compute_yield_t_per_ha
from app.services.food_security import (
    FOODSECURITY_ENGINE_VERSION,
    FOODSECURITY_LIMITATIONS,
    SIMULATED_DATA_BANNER,
    RegionalFoodSecurityIndicator,
    RegionSignalInput,
    compute_regional_vulnerability,
    indicator_to_dict,
    snap_to_coarse_grid,
)
from app.services.geo_agro import NON_DIAGNOSTIC_DISCLAIMER

router = APIRouter(
    prefix="/api/v1/institutions", tags=["FoodSecurity & Institutional Intelligence"]
)

INSTITUTIONAL_ROLES: frozenset[str] = frozenset(
    {
        UserRole.ORGANIZATION_ADMIN.value,
        UserRole.COUNTRY_ADMIN.value,
        UserRole.RESEARCHER.value,
        UserRole.GLOBAL_ADMIN.value,
    }
)

_ALLOWED_GRANT_SCOPES: frozenset[str] = frozenset({"AGGREGATED_ONLY", "DEIDENTIFIED_RESEARCH"})
_VULN_ORDER: dict[VulnerabilityLevel, int] = {
    VulnerabilityLevel.INSUFFICIENT_DATA: 0,
    VulnerabilityLevel.SUPPRESSED: 1,
    VulnerabilityLevel.LOW: 2,
    VulnerabilityLevel.MODERATE: 3,
    VulnerabilityLevel.HIGH: 4,
    VulnerabilityLevel.CRITICAL: 5,
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


@dataclass
class _RegionAccum:
    country_code: str
    admin_region: str
    farm_ids: set[UUID] = field(default_factory=set)
    field_ids: set[UUID] = field(default_factory=set)
    active_cycles: int = 0
    harvested_cycles: int = 0
    yields_t_ha: list[float] = field(default_factory=list)
    confirmed_diags: int = 0
    unconfirmed_obs: int = 0
    high_sev_diags: int = 0
    pest_reports_30d: int = 0
    high_pest_fields: set[UUID] = field(default_factory=set)
    ndvi_vals: list[float] = field(default_factory=list)
    ndvi_anom_fields: set[UUID] = field(default_factory=set)
    temps: list[float] = field(default_factory=list)
    rains: list[float] = field(default_factory=list)
    weather_data_types: set[str] = field(default_factory=set)
    lats: list[float] = field(default_factory=list)
    lons: list[float] = field(default_factory=list)
    contains_sim: bool = False
    all_sim: bool = True


def _get_caller_institutional_orgs(
    db: Session, auth: AuthContext
) -> tuple[list[UUID], set[str]]:
    """Return active institutional org IDs and COUNTRY_ADMIN country codes."""
    if auth.is_global_admin:
        all_orgs = db.scalars(sa.select(Organization.id)).all()
        return list(all_orgs), set()

    active_org_ids = db.scalars(
        sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
    ).all()
    inst_org_ids: list[UUID] = []
    country_codes: set[str] = set()
    for oid in active_org_ids:
        roles = get_org_roles(db, auth.user.id, oid)
        if roles & INSTITUTIONAL_ROLES:
            inst_org_ids.append(oid)
            if UserRole.COUNTRY_ADMIN.value in roles:
                org = db.get(Organization, oid)
                if org is not None:
                    country_codes.add(org.country_code.upper())
    return inst_org_ids, country_codes


def resolve_authorized_org_ids(
    db: Session,
    auth: AuthContext,
    *,
    requested_org_id: UUID | None = None,
    country_code: str | None = None,
) -> list[UUID]:
    """Enforce institutional RBAC, active DataAccessGrant scoping, and 404 IDOR checks."""
    now = datetime.now(UTC)
    inst_org_ids, admin_countries = _get_caller_institutional_orgs(db, auth)

    if not auth.is_global_admin and not inst_org_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional role required to access FoodSecurity endpoints.",
        )

    authorized: set[UUID] = set()
    if auth.is_global_admin:
        authorized.update(db.scalars(sa.select(Organization.id)).all())
    else:
        authorized.update(inst_org_ids)
        if admin_countries:
            country_orgs = db.scalars(
                sa.select(Organization.id).where(Organization.country_code.in_(admin_countries))
            ).all()
            authorized.update(country_orgs)

        grants = db.scalars(
            sa.select(DataAccessGrant).where(
                DataAccessGrant.grantee_org_id.in_(inst_org_ids),
                DataAccessGrant.revoked_at.is_(None),
                DataAccessGrant.scope.in_(_ALLOWED_GRANT_SCOPES),
            )
        ).all()
        for g in grants:
            if _ensure_utc(g.expires_at) > now:
                authorized.add(g.grantor_org_id)

    if requested_org_id is not None:
        if requested_org_id not in authorized:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested organization could not be found in your authorized scope.",
            )
        authorized = {requested_org_id}

    if country_code is not None and authorized:
        cc = country_code.strip().upper()
        authorized = set(
            db.scalars(
                sa.select(Organization.id).where(
                    Organization.id.in_(authorized),
                    Organization.country_code == cc,
                )
            ).all()
        )
    return sorted(authorized, key=str)


def collect_regional_indicators(
    db: Session,
    *,
    org_ids: list[UUID],
    k_threshold: int,
    include_simulated: bool = False,
) -> tuple[list[RegionalFoodSecurityIndicator], dict[str, int | bool]]:
    """Aggregate multi-engine signals strictly by (country_code, admin_region)."""
    if not org_ids:
        return [], {
            "total_distinct_farms": 0,
            "total_fields": 0,
            "total_active_cycles": 0,
            "total_confirmed_diagnoses": 0,
            "total_unconfirmed_observations": 0,
            "total_pest_reports_30d": 0,
            "contains_simulated": False,
        }

    now = datetime.now(UTC)
    cutoff_30d = now - timedelta(days=30)
    cutoff_14d = now - timedelta(days=14)

    farm_stmt = (
        sa.select(Farm, Organization.is_simulated)
        .join(Organization, Farm.organization_id == Organization.id)
        .where(Farm.organization_id.in_(org_ids), Farm.deleted_at.is_(None))
    )
    if not include_simulated:
        farm_stmt = farm_stmt.where(
            Farm.is_simulated.is_(False), Organization.is_simulated.is_(False)
        )

    farms_rows = db.execute(farm_stmt).all()
    if not farms_rows:
        return [], {
            "total_distinct_farms": 0,
            "total_fields": 0,
            "total_active_cycles": 0,
            "total_confirmed_diagnoses": 0,
            "total_unconfirmed_observations": 0,
            "total_pest_reports_30d": 0,
            "contains_simulated": False,
        }

    farm_map: dict[UUID, tuple[Farm, str, bool]] = {}
    buckets: dict[str, _RegionAccum] = {}
    all_farm_ids: set[UUID] = set()
    any_sim = False

    def _bucket(cc: str, admin_region: str) -> _RegionAccum:
        code = f"{cc}:{admin_region}"
        if code not in buckets:
            buckets[code] = _RegionAccum(country_code=cc, admin_region=admin_region)
        return buckets[code]

    for farm, org_sim in farms_rows:
        cc = farm.country_code.upper()
        reg = farm.admin_region.strip()
        is_sim = bool(farm.is_simulated or org_sim)
        key = f"{cc}:{reg}"
        farm_map[farm.id] = (farm, key, is_sim)
        all_farm_ids.add(farm.id)
        b = _bucket(cc, reg)
        b.farm_ids.add(farm.id)
        if is_sim:
            b.contains_sim = True
            any_sim = True
        else:
            b.all_sim = False

    fields = db.scalars(sa.select(Field).where(Field.farm_id.in_(all_farm_ids))).all()
    field_to_key: dict[UUID, str] = {}
    field_area: dict[UUID, float | None] = {}
    field_loc_hashes: dict[UUID, str] = {}
    for f in fields:
        if not include_simulated and f.is_simulated:
            continue
        farm, key, _ = farm_map[f.farm_id]
        field_to_key[f.id] = key
        field_area[f.id] = f.computed_area_ha
        b = buckets[key]
        b.field_ids.add(f.id)
        if f.is_simulated:
            b.contains_sim = True
            any_sim = True
        coords = extract_field_coordinates(f, farm)
        if coords is not None:
            slat, slon = snap_to_coarse_grid(coords[0], coords[1])
            b.lats.append(slat)
            b.lons.append(slon)
            field_loc_hashes[f.id] = compute_location_hash(coords[0], coords[1])

    all_field_ids = list(field_to_key.keys())
    if all_field_ids:
        cycles = db.scalars(
            sa.select(CropCycle).where(CropCycle.field_id.in_(all_field_ids))
        ).all()
        for c in cycles:
            if not include_simulated and c.is_simulated:
                continue
            b = buckets[field_to_key[c.field_id]]
            if c.is_simulated:
                b.contains_sim = True
                any_sim = True
            if c.status == "ACTIVE":
                b.active_cycles += 1
            elif c.status == "HARVESTED":
                b.harvested_cycles += 1
                yt = compute_yield_t_per_ha(c.yield_kg, field_area.get(c.field_id))
                if yt is not None:
                    b.yields_t_ha.append(yt)

        obs_rows = db.scalars(
            sa.select(Observation).where(Observation.field_id.in_(all_field_ids))
        ).all()
        obs_to_field: dict[UUID, UUID] = {}
        for o in obs_rows:
            if not include_simulated and o.is_simulated:
                continue
            obs_to_field[o.id] = o.field_id
            b = buckets[field_to_key[o.field_id]]
            if o.is_simulated:
                b.contains_sim = True
                any_sim = True

        diags_by_obs: set[UUID] = set()
        if obs_to_field:
            diags = db.scalars(
                sa.select(Diagnosis).where(Diagnosis.observation_id.in_(obs_to_field.keys()))
            ).all()
            for d in diags:
                diags_by_obs.add(d.observation_id)
                b = buckets[field_to_key[obs_to_field[d.observation_id]]]
                if d.assessment_status == "EXPERT_CONFIRMED":
                    b.confirmed_diags += 1
                    if d.severity_level in {"HIGH", "CRITICAL"}:
                        b.high_sev_diags += 1
                elif d.assessment_status != "REJECTED":
                    b.unconfirmed_obs += 1
        for oid, fid in obs_to_field.items():
            if oid not in diags_by_obs:
                buckets[field_to_key[fid]].unconfirmed_obs += 1

        pest_rows = db.scalars(
            sa.select(PestReport).where(PestReport.field_id.in_(all_field_ids))
        ).all()
        for p in pest_rows:
            if not include_simulated and p.is_simulated:
                continue
            if _ensure_utc(p.observed_at) < cutoff_30d:
                continue
            b = buckets[field_to_key[p.field_id]]
            b.pest_reports_30d += 1
            if p.is_simulated:
                b.contains_sim = True
                any_sim = True

        risk_rows = db.scalars(
            sa.select(RiskAssessment).where(
                RiskAssessment.field_id.in_(all_field_ids),
                RiskAssessment.risk_domain == "PEST_RISK",
            )
        ).all()
        for r in risk_rows:
            if r.field_id is None:
                continue
            if r.valid_to is not None and _ensure_utc(r.valid_to) < now:
                continue
            if r.risk_level in {"HIGH", "CRITICAL"}:
                buckets[field_to_key[r.field_id]].high_pest_fields.add(r.field_id)

        sat_rows = db.execute(
            sa.select(VegetationIndex, SatelliteObservation)
            .join(
                SatelliteObservation,
                VegetationIndex.satellite_observation_id == SatelliteObservation.id,
            )
            .where(
                VegetationIndex.field_id.in_(all_field_ids),
                VegetationIndex.index_type == "NDVI",
                SatelliteObservation.scl_quality_passed.is_(True),
                VegetationIndex.mean_val.is_not(None),
            )
        ).all()
        for idx_obj, obs_obj in sat_rows:
            if not include_simulated and obs_obj.is_simulated:
                continue
            if idx_obj.mean_val is None:
                continue
            b = buckets[field_to_key[idx_obj.field_id]]
            b.ndvi_vals.append(float(idx_obj.mean_val))
            if idx_obj.anomaly_flag:
                b.ndvi_anom_fields.add(idx_obj.field_id)
            if obs_obj.is_simulated:
                b.contains_sim = True
                any_sim = True

        unique_hashes = set(field_loc_hashes.values())
        if unique_hashes:
            hash_to_keys: dict[str, set[str]] = {}
            for fid, h in field_loc_hashes.items():
                hash_to_keys.setdefault(h, set()).add(field_to_key[fid])
            w_rows = db.scalars(
                sa.select(WeatherObservation).where(
                    WeatherObservation.location_hash.in_(unique_hashes)
                )
            ).all()
            for w in w_rows:
                if not include_simulated and w.is_simulated:
                    continue
                if _ensure_utc(w.observed_at) < cutoff_14d:
                    continue
                for r_key in hash_to_keys.get(w.location_hash, set()):
                    b = buckets[r_key]
                    if w.temp_c is not None:
                        b.temps.append(w.temp_c)
                    if w.rainfall_mm is not None:
                        b.rains.append(w.rainfall_mm)
                    b.weather_data_types.add(w.data_type)
                    if w.is_simulated:
                        b.contains_sim = True
                        any_sim = True

    indicators: list[RegionalFoodSecurityIndicator] = []
    tot_active = 0
    tot_conf = 0
    tot_unconf = 0
    tot_pest = 0
    for code in sorted(buckets.keys()):
        b = buckets[code]
        tot_active += b.active_cycles
        tot_conf += b.confirmed_diags
        tot_unconf += b.unconfirmed_obs
        tot_pest += b.pest_reports_30d
        w_dtype = (
            "FORECAST"
            if "FORECAST" in b.weather_data_types
            else ("OBSERVED" if b.weather_data_types else None)
        )
        sig = RegionSignalInput(
            country_code=b.country_code,
            admin_region=b.admin_region,
            distinct_farms_count=len(b.farm_ids),
            field_count=len(b.field_ids),
            active_cycles_count=b.active_cycles,
            harvested_cycles_count=b.harvested_cycles,
            mean_yield_t_per_ha=(
                sum(b.yields_t_ha) / len(b.yields_t_ha) if b.yields_t_ha else None
            ),
            confirmed_diagnoses_count=b.confirmed_diags,
            unconfirmed_observations_count=b.unconfirmed_obs,
            high_severity_diagnoses_count=b.high_sev_diags,
            pest_reports_30d=b.pest_reports_30d,
            high_pest_risk_fields=len(b.high_pest_fields),
            mean_ndvi_scl_passed=(sum(b.ndvi_vals) / len(b.ndvi_vals) if b.ndvi_vals else None),
            ndvi_anomaly_fields=len(b.ndvi_anom_fields),
            mean_temp_c=(sum(b.temps) / len(b.temps) if b.temps else None),
            recent_rainfall_mm=(sum(b.rains) if b.rains else None),
            weather_data_type=w_dtype,
            coarse_lat=(sum(b.lats) / len(b.lats) if b.lats else None),
            coarse_lon=(sum(b.lons) / len(b.lons) if b.lons else None),
            contains_simulated=b.contains_sim,
            all_simulated=(b.contains_sim and b.all_sim),
        )
        indicators.append(compute_regional_vulnerability(sig, k_threshold=k_threshold))

    summary: dict[str, int | bool] = {
        "total_distinct_farms": len(all_farm_ids),
        "total_fields": len(field_to_key),
        "total_active_cycles": tot_active,
        "total_confirmed_diagnoses": tot_conf,
        "total_unconfirmed_observations": tot_unconf,
        "total_pest_reports_30d": tot_pest,
        "contains_simulated": any_sim,
    }
    return indicators, summary


def _to_indicator_resp(ind: RegionalFoodSecurityIndicator) -> RegionalIndicatorResponse:
    return RegionalIndicatorResponse(**indicator_to_dict(ind))


@router.get("/overview", response_model=InstitutionalOverviewResponse)
def get_institutional_overview(
    request: Request,
    organization_id: UUID | None = Query(default=None),
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    include_simulated: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> InstitutionalOverviewResponse:
    settings = request.app.state.settings
    k_min = settings.foodsecurity_k_anonymity_min_farms
    org_ids = resolve_authorized_org_ids(
        db, auth, requested_org_id=organization_id, country_code=country_code
    )
    indicators, summary = collect_regional_indicators(
        db, org_ids=org_ids, k_threshold=k_min, include_simulated=include_simulated
    )
    total_farms = int(summary["total_distinct_farms"])
    overview_suppressed = 0 < total_farms < k_min
    contains_sim = bool(summary["contains_simulated"]) or any(
        i.contains_simulated for i in indicators
    )
    released = sum(1 for i in indicators if not i.k_anonymity_suppressed)
    suppressed = len(indicators) - released

    highest = VulnerabilityLevel.INSUFFICIENT_DATA
    for ind in indicators:
        if ind.k_anonymity_suppressed:
            continue
        if _VULN_ORDER[ind.vulnerability_level] > _VULN_ORDER[highest]:
            highest = ind.vulnerability_level
    if released == 0 and suppressed > 0:
        highest = VulnerabilityLevel.SUPPRESSED

    return InstitutionalOverviewResponse(
        authorized_organizations_count=len(org_ids),
        k_anonymity_threshold=k_min,
        overview_suppressed=overview_suppressed,
        suppression_reason=(
            f"SUPPRESSED_BELOW_K_THRESHOLD (requires >= {k_min} distinct farms)."
            if overview_suppressed
            else None
        ),
        total_distinct_farms=None if overview_suppressed else total_farms,
        total_fields=None if overview_suppressed else int(summary["total_fields"]),
        total_active_cycles=None if overview_suppressed else int(summary["total_active_cycles"]),
        total_confirmed_diagnoses=(
            None if overview_suppressed else int(summary["total_confirmed_diagnoses"])
        ),
        total_unconfirmed_observations=(
            None if overview_suppressed else int(summary["total_unconfirmed_observations"])
        ),
        total_pest_reports_30d=(
            None if overview_suppressed else int(summary["total_pest_reports_30d"])
        ),
        regions_total=len(indicators),
        regions_released=released,
        regions_suppressed=suppressed,
        highest_vulnerability_level=highest,
        provenance_summary={
            "observations_and_diagnoses": (
                ProvenanceClass.SIMULATED.value
                if contains_sim
                else ProvenanceClass.OBSERVED.value
            ),
            "vulnerability_indicators": ProvenanceClass.MODEL_ESTIMATE.value,
            "satellite_vegetation": ProvenanceClass.MODEL_ESTIMATE.value,
            "weather_forecasts": ProvenanceClass.FORECAST.value,
        },
        engine_version=FOODSECURITY_ENGINE_VERSION,
        is_ml_model=False,
        limitations=FOODSECURITY_LIMITATIONS,
        non_diagnostic_disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
        contains_simulated=contains_sim,
        simulated_data_banner=SIMULATED_DATA_BANNER if contains_sim else None,
    )


@router.get("/regional-indicators", response_model=RegionalIndicatorsListResponse)
def get_regional_indicators(
    request: Request,
    organization_id: UUID | None = Query(default=None),
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    include_simulated: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> RegionalIndicatorsListResponse:
    k_min = request.app.state.settings.foodsecurity_k_anonymity_min_farms
    org_ids = resolve_authorized_org_ids(
        db, auth, requested_org_id=organization_id, country_code=country_code
    )
    indicators, summary = collect_regional_indicators(
        db, org_ids=org_ids, k_threshold=k_min, include_simulated=include_simulated
    )
    released = sum(1 for i in indicators if not i.k_anonymity_suppressed)
    suppressed = len(indicators) - released
    contains_sim = bool(summary["contains_simulated"]) or any(
        i.contains_simulated for i in indicators
    )
    return RegionalIndicatorsListResponse(
        k_anonymity_threshold=k_min,
        total_regions=len(indicators),
        suppressed_regions_count=suppressed,
        released_regions_count=released,
        regions=[_to_indicator_resp(i) for i in indicators],
        engine_version=FOODSECURITY_ENGINE_VERSION,
        is_ml_model=False,
        limitations=FOODSECURITY_LIMITATIONS,
        non_diagnostic_disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
        contains_simulated=contains_sim,
        simulated_data_banner=SIMULATED_DATA_BANNER if contains_sim else None,
    )


@router.get("/vulnerability-map", response_model=VulnerabilityMapResponse)
def get_vulnerability_map(
    request: Request,
    organization_id: UUID | None = Query(default=None),
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    include_simulated: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> VulnerabilityMapResponse:
    k_min = request.app.state.settings.foodsecurity_k_anonymity_min_farms
    org_ids = resolve_authorized_org_ids(
        db, auth, requested_org_id=organization_id, country_code=country_code
    )
    indicators, summary = collect_regional_indicators(
        db, org_ids=org_ids, k_threshold=k_min, include_simulated=include_simulated
    )
    features = [
        {
            "type": "Feature",
            "geometry": ind.coarse_centroid,
            "properties": {
                k: v for k, v in indicator_to_dict(ind).items() if k != "coarse_centroid"
            },
        }
        for ind in indicators
        if not ind.k_anonymity_suppressed and ind.coarse_centroid is not None
    ]
    suppressed = sum(1 for i in indicators if i.k_anonymity_suppressed)
    contains_sim = bool(summary["contains_simulated"]) or any(
        i.contains_simulated for i in indicators
    )
    return VulnerabilityMapResponse(
        k_anonymity_threshold=k_min,
        released_regions_count=len(features),
        suppressed_regions_count=suppressed,
        features=features,
        engine_version=FOODSECURITY_ENGINE_VERSION,
        is_ml_model=False,
        limitations=FOODSECURITY_LIMITATIONS,
        non_diagnostic_disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
        contains_simulated=contains_sim,
        simulated_data_banner=SIMULATED_DATA_BANNER if contains_sim else None,
    )


@router.get("/data-access-grants", response_model=list[DataAccessGrantResponse])
def list_institutional_grants(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[DataAccessGrantResponse]:
    inst_org_ids, _ = _get_caller_institutional_orgs(db, auth)
    if not auth.is_global_admin and not inst_org_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Institutional role required to list data access grants.",
        )

    stmt = sa.select(DataAccessGrant)
    if not auth.is_global_admin:
        stmt = stmt.where(
            sa.or_(
                DataAccessGrant.grantor_org_id.in_(inst_org_ids),
                DataAccessGrant.grantee_org_id.in_(inst_org_ids),
            )
        )
    grants = db.scalars(stmt.order_by(DataAccessGrant.created_at.desc())).all()
    return [
        DataAccessGrantResponse(
            id=g.id,
            grantor_org_id=g.grantor_org_id,
            grantee_org_id=g.grantee_org_id,
            scope=g.scope,
            purpose=g.purpose,
            approved_by=g.approved_by,
            expires_at=g.expires_at,
            revoked_at=g.revoked_at,
            created_at=g.created_at,
        )
        for g in grants
    ]


@router.post(
    "/data-access-grants",
    response_model=DataAccessGrantResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_institutional_grant(
    payload: InstitutionalGrantCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DataAccessGrantResponse:
    require_org_permission(
        db, auth, payload.grantor_org_id, "data_access_grants:write", require_mfa=True
    )
    if payload.grantor_org_id == payload.grantee_org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grantee organization must differ from grantor organization.",
        )
    expires = _ensure_utc(payload.expires_at)
    if expires <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Grant expiration must be in the future.",
        )
    grantee = db.get(Organization, payload.grantee_org_id)
    if grantee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grantee organization not found.",
        )

    grant = DataAccessGrant(
        grantor_org_id=payload.grantor_org_id,
        grantee_org_id=payload.grantee_org_id,
        scope=payload.scope,
        purpose=payload.purpose.strip(),
        approved_by=auth.user.id,
        expires_at=expires,
    )
    db.add(grant)
    db.flush()
    record_audit_event(
        db,
        action="data_access_grants.create",
        resource_type="data_access_grant",
        resource_id=grant.id,
        actor_user_id=auth.user.id,
        organization_id=payload.grantor_org_id,
        request_id=request_id_ctx.get(),
        metadata={"grantee_org_id": str(payload.grantee_org_id), "scope": payload.scope},
    )
    db.commit()
    db.refresh(grant)
    return DataAccessGrantResponse(
        id=grant.id,
        grantor_org_id=grant.grantor_org_id,
        grantee_org_id=grant.grantee_org_id,
        scope=grant.scope,
        purpose=grant.purpose,
        approved_by=grant.approved_by,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
    )