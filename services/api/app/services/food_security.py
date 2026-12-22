"""FoodSecurity engine: k-anonymity, coarse gridding, vulnerability scoring & safe exports."""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.schemas import ProvenanceClass, ReportFormat, ReportType, VulnerabilityLevel
from app.services.geo_agro import DISCLAIMER_CODE, NON_DIAGNOSTIC_DISCLAIMER

FOODSECURITY_ENGINE_VERSION = "foodsecurity-composite-v1.0"

FOODSECURITY_LIMITATIONS = (
    "Composite vulnerability indicators are deterministic heuristic estimates "
    "(MODEL_ESTIMATE, is_ml_model=False) — NOT trained yield-forecasting ML models "
    "and NOT official national food-security statistics. Cells below the k-anonymity "
    "farm threshold are suppressed to protect farmer privacy."
)

SIMULATED_DATA_BANNER = (
    "CONTAINS SIMULATED / DEMO DATA — NOT REAL-WORLD PRODUCTION STATISTICS"
)

_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")


def snap_to_coarse_grid(lat: float, lon: float, step_deg: float = 0.5) -> tuple[float, float]:
    """Snap coordinates to a coarse grid cell center (~55 km at 0.5 deg) for privacy."""
    clamped_lat = max(-89.9999, min(89.9999, lat))
    clamped_lon = max(-179.9999, min(179.9999, lon))
    lat_center = (math.floor(clamped_lat / step_deg) + 0.5) * step_deg
    lon_center = (math.floor(clamped_lon / step_deg) + 0.5) * step_deg
    return round(lat_center, 4), round(lon_center, 4)


@dataclass(frozen=True)
class RegionSignalInput:
    country_code: str
    admin_region: str
    distinct_farms_count: int
    field_count: int
    active_cycles_count: int
    harvested_cycles_count: int
    mean_yield_t_per_ha: float | None = None
    confirmed_diagnoses_count: int = 0
    unconfirmed_observations_count: int = 0
    high_severity_diagnoses_count: int = 0
    pest_reports_30d: int = 0
    high_pest_risk_fields: int = 0
    mean_ndvi_scl_passed: float | None = None
    ndvi_anomaly_fields: int = 0
    mean_temp_c: float | None = None
    recent_rainfall_mm: float | None = None
    weather_data_type: str | None = None
    coarse_lat: float | None = None
    coarse_lon: float | None = None
    contains_simulated: bool = False
    all_simulated: bool = False


@dataclass(frozen=True)
class RegionalFoodSecurityIndicator:
    region_code: str
    country_code: str
    admin_region: str
    k_anonymity_threshold: int
    k_anonymity_suppressed: bool
    suppression_reason: str | None
    distinct_farms_count: int | None
    field_count: int | None
    active_cycles_count: int | None
    harvested_cycles_count: int | None
    mean_yield_t_per_ha: float | None
    confirmed_diagnoses_count: int | None
    unconfirmed_observations_count: int | None
    high_severity_diagnoses_count: int | None
    pest_reports_30d: int | None
    high_pest_risk_fields: int | None
    mean_ndvi_scl_passed: float | None
    ndvi_anomaly_fields: int | None
    mean_temp_c: float | None
    recent_rainfall_mm: float | None
    vulnerability_score: float | None
    vulnerability_level: VulnerabilityLevel
    contributing_factors: list[str] = field(default_factory=list)
    coarse_centroid: dict[str, Any] | None = None
    provenance_breakdown: dict[str, str] = field(default_factory=dict)
    engine_version: str = FOODSECURITY_ENGINE_VERSION
    is_ml_model: bool = False
    limitations: str = FOODSECURITY_LIMITATIONS
    non_diagnostic_disclaimer: str = NON_DIAGNOSTIC_DISCLAIMER
    contains_simulated: bool = False


def _build_provenance_breakdown(signal: RegionSignalInput) -> dict[str, str]:
    sim_tag = ProvenanceClass.SIMULATED.value
    obs_tag = sim_tag if signal.all_simulated else ProvenanceClass.OBSERVED.value
    est_tag = sim_tag if signal.all_simulated else ProvenanceClass.MODEL_ESTIMATE.value
    if signal.all_simulated:
        weather_tag = sim_tag
    elif signal.weather_data_type == "FORECAST":
        weather_tag = ProvenanceClass.FORECAST.value
    elif signal.weather_data_type in {"OBSERVED", "HISTORICAL"}:
        weather_tag = ProvenanceClass.OBSERVED.value
    else:
        weather_tag = ProvenanceClass.MODEL_ESTIMATE.value

    return {
        "observations": obs_tag,
        "diagnoses": obs_tag,
        "pest_reports": obs_tag,
        "vulnerability_index": est_tag,
        "vegetation_proxy": est_tag,
        "weather": weather_tag,
    }


def compute_regional_vulnerability(
    signal: RegionSignalInput,
    *,
    k_threshold: int = 10,
) -> RegionalFoodSecurityIndicator:
    """Enforce k-anonymity strictly and compute heuristic composite vulnerability score."""
    cc = signal.country_code.strip().upper()
    admin = signal.admin_region.strip()
    region_code = f"{cc}:{admin}"
    provenance = _build_provenance_breakdown(signal)

    if signal.distinct_farms_count < k_threshold:
        return RegionalFoodSecurityIndicator(
            region_code=region_code,
            country_code=cc,
            admin_region=admin,
            k_anonymity_threshold=k_threshold,
            k_anonymity_suppressed=True,
            suppression_reason=(
                f"SUPPRESSED_BELOW_K_THRESHOLD (requires >= {k_threshold} distinct farms)."
            ),
            distinct_farms_count=None,
            field_count=None,
            active_cycles_count=None,
            harvested_cycles_count=None,
            mean_yield_t_per_ha=None,
            confirmed_diagnoses_count=None,
            unconfirmed_observations_count=None,
            high_severity_diagnoses_count=None,
            pest_reports_30d=None,
            high_pest_risk_fields=None,
            mean_ndvi_scl_passed=None,
            ndvi_anomaly_fields=None,
            mean_temp_c=None,
            recent_rainfall_mm=None,
            vulnerability_score=None,
            vulnerability_level=VulnerabilityLevel.SUPPRESSED,
            contributing_factors=[],
            coarse_centroid=None,
            provenance_breakdown=provenance,
            contains_simulated=signal.contains_simulated,
        )

    score = 0.0
    factors: list[str] = []
    denom_fields = max(signal.field_count, 1)

    has_any_signal = (
        signal.high_severity_diagnoses_count > 0
        or signal.confirmed_diagnoses_count > 0
        or signal.pest_reports_30d > 0
        or signal.high_pest_risk_fields > 0
        or signal.mean_ndvi_scl_passed is not None
        or signal.mean_temp_c is not None
        or signal.recent_rainfall_mm is not None
    )

    if not has_any_signal:
        level = VulnerabilityLevel.INSUFFICIENT_DATA
        final_score: float | None = None
    else:
        # 1. Plant health pressure (max 0.30)
        if signal.high_severity_diagnoses_count > 0:
            ph_contrib = min(0.30, 0.12 + 0.04 * signal.high_severity_diagnoses_count)
            score += ph_contrib
            factors.append(
                f"PlantHealth: {signal.high_severity_diagnoses_count} high/critical diagnosis(es)"
            )
        elif signal.confirmed_diagnoses_count > 0:
            score += min(0.15, 0.04 * signal.confirmed_diagnoses_count)
            factors.append(
                f"PlantHealth: {signal.confirmed_diagnoses_count} expert-confirmed diagnosis(es)"
            )

        # 2. Pest risk pressure (max 0.25)
        pest_ratio = signal.high_pest_risk_fields / denom_fields
        if signal.high_pest_risk_fields > 0 or signal.pest_reports_30d > 0:
            pest_contrib = min(0.25, 0.15 * pest_ratio + 0.02 * signal.pest_reports_30d)
            score += pest_contrib
            factors.append(
                f"PestRisk: {signal.high_pest_risk_fields} high-risk field(s), "
                f"{signal.pest_reports_30d} report(s)/30d"
            )

        # 3. Satellite NDVI anomaly proxy (max 0.25, non-diagnostic)
        if signal.ndvi_anomaly_fields > 0:
            ndvi_ratio = signal.ndvi_anomaly_fields / denom_fields
            ndvi_contrib = min(0.25, 0.25 * ndvi_ratio)
            score += ndvi_contrib
            factors.append(
                f"GeoAgro NDVI proxy: {signal.ndvi_anomaly_fields} flagged field(s) "
                f"({DISCLAIMER_CODE})"
            )
        elif signal.mean_ndvi_scl_passed is not None and signal.mean_ndvi_scl_passed < 0.35:
            score += 0.12
            factors.append(
                f"GeoAgro NDVI proxy low ({signal.mean_ndvi_scl_passed:.3f}; {DISCLAIMER_CODE})"
            )

        # 4. Climate stress (max 0.20)
        if signal.mean_temp_c is not None and signal.mean_temp_c >= 35.0:
            score += 0.12
            factors.append(f"AgroClimate heat stress (mean {signal.mean_temp_c:.1f} C)")
        if signal.recent_rainfall_mm is not None and signal.recent_rainfall_mm < 5.0:
            score += 0.08
            factors.append(f"AgroClimate dry signal ({signal.recent_rainfall_mm:.1f} mm recent)")

        final_score = round(min(1.0, max(0.0, score)), 3)
        if final_score >= 0.70:
            level = VulnerabilityLevel.CRITICAL
        elif final_score >= 0.45:
            level = VulnerabilityLevel.HIGH
        elif final_score >= 0.20:
            level = VulnerabilityLevel.MODERATE
        else:
            level = VulnerabilityLevel.LOW

    centroid: dict[str, Any] | None = None
    if signal.coarse_lat is not None and signal.coarse_lon is not None:
        slat, slon = snap_to_coarse_grid(signal.coarse_lat, signal.coarse_lon)
        centroid = {"type": "Point", "coordinates": [slon, slat]}

    return RegionalFoodSecurityIndicator(
        region_code=region_code,
        country_code=cc,
        admin_region=admin,
        k_anonymity_threshold=k_threshold,
        k_anonymity_suppressed=False,
        suppression_reason=None,
        distinct_farms_count=signal.distinct_farms_count,
        field_count=signal.field_count,
        active_cycles_count=signal.active_cycles_count,
        harvested_cycles_count=signal.harvested_cycles_count,
        mean_yield_t_per_ha=(
            round(signal.mean_yield_t_per_ha, 3)
            if signal.mean_yield_t_per_ha is not None
            else None
        ),
        confirmed_diagnoses_count=signal.confirmed_diagnoses_count,
        unconfirmed_observations_count=signal.unconfirmed_observations_count,
        high_severity_diagnoses_count=signal.high_severity_diagnoses_count,
        pest_reports_30d=signal.pest_reports_30d,
        high_pest_risk_fields=signal.high_pest_risk_fields,
        mean_ndvi_scl_passed=(
            round(signal.mean_ndvi_scl_passed, 3)
            if signal.mean_ndvi_scl_passed is not None
            else None
        ),
        ndvi_anomaly_fields=signal.ndvi_anomaly_fields,
        mean_temp_c=round(signal.mean_temp_c, 2) if signal.mean_temp_c is not None else None,
        recent_rainfall_mm=(
            round(signal.recent_rainfall_mm, 2)
            if signal.recent_rainfall_mm is not None
            else None
        ),
        vulnerability_score=final_score,
        vulnerability_level=level,
        contributing_factors=factors,
        coarse_centroid=centroid,
        provenance_breakdown=provenance,
        contains_simulated=signal.contains_simulated,
    )


def sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection in exported CSV cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def indicator_to_dict(ind: RegionalFoodSecurityIndicator) -> dict[str, Any]:
    return {
        "region_code": ind.region_code,
        "country_code": ind.country_code,
        "admin_region": ind.admin_region,
        "k_anonymity_threshold": ind.k_anonymity_threshold,
        "k_anonymity_suppressed": ind.k_anonymity_suppressed,
        "suppression_reason": ind.suppression_reason,
        "distinct_farms_count": ind.distinct_farms_count,
        "field_count": ind.field_count,
        "active_cycles_count": ind.active_cycles_count,
        "harvested_cycles_count": ind.harvested_cycles_count,
        "mean_yield_t_per_ha": ind.mean_yield_t_per_ha,
        "confirmed_diagnoses_count": ind.confirmed_diagnoses_count,
        "unconfirmed_observations_count": ind.unconfirmed_observations_count,
        "high_severity_diagnoses_count": ind.high_severity_diagnoses_count,
        "pest_reports_30d": ind.pest_reports_30d,
        "high_pest_risk_fields": ind.high_pest_risk_fields,
        "mean_ndvi_scl_passed": ind.mean_ndvi_scl_passed,
        "ndvi_anomaly_fields": ind.ndvi_anomaly_fields,
        "mean_temp_c": ind.mean_temp_c,
        "recent_rainfall_mm": ind.recent_rainfall_mm,
        "vulnerability_score": ind.vulnerability_score,
        "vulnerability_level": ind.vulnerability_level.value,
        "contributing_factors": list(ind.contributing_factors),
        "coarse_centroid": ind.coarse_centroid,
        "provenance_breakdown": dict(ind.provenance_breakdown),
        "engine_version": ind.engine_version,
        "is_ml_model": ind.is_ml_model,
        "limitations": ind.limitations,
        "non_diagnostic_disclaimer": ind.non_diagnostic_disclaimer,
        "contains_simulated": ind.contains_simulated,
    }


def render_report_bytes(
    *,
    report_type: ReportType,
    report_format: ReportFormat,
    organization_id: str,
    generated_at: datetime,
    scope_filters: dict[str, Any],
    overview_summary: dict[str, Any],
    indicators: list[RegionalFoodSecurityIndicator],
    contains_simulated: bool,
) -> tuple[bytes, str, str]:
    """Serialize k-anonymized report bytes, MIME type, and file extension (zero PII)."""
    banner = SIMULATED_DATA_BANNER if contains_simulated else None

    if report_format == ReportFormat.CSV:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "region_code",
                "country_code",
                "admin_region",
                "k_anonymity_suppressed",
                "vulnerability_level",
                "vulnerability_score",
                "distinct_farms_count",
                "field_count",
                "confirmed_diagnoses_count",
                "unconfirmed_observations_count",
                "pest_reports_30d",
                "mean_ndvi_scl_passed",
                "ndvi_anomaly_fields",
                "vulnerability_provenance",
                "vegetation_provenance",
                "weather_provenance",
                "contains_simulated",
                "engine_version",
                "report_banner",
            ]
        )
        for ind in indicators:
            writer.writerow(
                [
                    sanitize_csv_cell(ind.region_code),
                    sanitize_csv_cell(ind.country_code),
                    sanitize_csv_cell(ind.admin_region),
                    sanitize_csv_cell(ind.k_anonymity_suppressed),
                    sanitize_csv_cell(ind.vulnerability_level.value),
                    sanitize_csv_cell(ind.vulnerability_score),
                    sanitize_csv_cell(ind.distinct_farms_count),
                    sanitize_csv_cell(ind.field_count),
                    sanitize_csv_cell(ind.confirmed_diagnoses_count),
                    sanitize_csv_cell(ind.unconfirmed_observations_count),
                    sanitize_csv_cell(ind.pest_reports_30d),
                    sanitize_csv_cell(ind.mean_ndvi_scl_passed),
                    sanitize_csv_cell(ind.ndvi_anomaly_fields),
                    sanitize_csv_cell(ind.provenance_breakdown.get("vulnerability_index", "")),
                    sanitize_csv_cell(ind.provenance_breakdown.get("vegetation_proxy", "")),
                    sanitize_csv_cell(ind.provenance_breakdown.get("weather", "")),
                    sanitize_csv_cell(ind.contains_simulated),
                    sanitize_csv_cell(ind.engine_version),
                    sanitize_csv_cell(banner or ""),
                ]
            )
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", "csv"

    if report_format == ReportFormat.GEOJSON:
        features = [
            {
                "type": "Feature",
                "geometry": ind.coarse_centroid,
                "properties": {
                    k: v
                    for k, v in indicator_to_dict(ind).items()
                    if k != "coarse_centroid"
                },
            }
            for ind in indicators
            if not ind.k_anonymity_suppressed and ind.coarse_centroid is not None
        ]
        fc = {
            "type": "FeatureCollection",
            "metadata": {
                "report_type": report_type.value,
                "organization_id": organization_id,
                "generated_at": generated_at.isoformat(),
                "contains_simulated": contains_simulated,
                "simulated_data_banner": banner,
                "limitations": FOODSECURITY_LIMITATIONS,
                "non_diagnostic_disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
                "suppressed_regions_count": sum(
                    1 for i in indicators if i.k_anonymity_suppressed
                ),
            },
            "features": features,
        }
        return json.dumps(fc, indent=2).encode("utf-8"), "application/geo+json", "geojson"

    payload = {
        "report_type": report_type.value,
        "organization_id": organization_id,
        "generated_at": generated_at.isoformat(),
        "scope_filters": scope_filters,
        "contains_simulated": contains_simulated,
        "simulated_data_banner": banner,
        "engine_version": FOODSECURITY_ENGINE_VERSION,
        "is_ml_model": False,
        "limitations": FOODSECURITY_LIMITATIONS,
        "non_diagnostic_disclaimer": NON_DIAGNOSTIC_DISCLAIMER,
        "overview_summary": overview_summary,
        "regions": [indicator_to_dict(i) for i in indicators],
    }
    return json.dumps(payload, indent=2).encode("utf-8"), "application/json", "json"