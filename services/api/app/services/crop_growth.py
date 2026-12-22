"""CropGrowth phenology alignment, yield helper, and growth-anomaly detection engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.core.schemas import ProvenanceClass
from app.services.geo_agro import DISCLAIMER_CODE, NON_DIAGNOSTIC_DISCLAIMER

SourceKind = Literal["FIELD_OBSERVED", "SATELLITE_PROXY", "CALENDAR_REFERENCE"]

PHENOLOGY_DISCLAIMER = (
    "Field-logged growth stages (FARMER / EXTENSION_OFFICER / AGRONOMIST) represent direct "
    "observations (OBSERVED). Crop-calendar milestones and satellite vegetation indices are "
    "reference estimates or remote-sensing proxies (MODEL_ESTIMATE) and do not substitute "
    "for direct field phenology inspection."
)

# Draft conservative minimum plant height envelopes (pending country NARS calibration).
DRAFT_HEIGHT_MIN_CM: dict[tuple[str, str], tuple[int, float]] = {
    ("maize", "VEGETATIVE"): (30, 30.0),
    ("maize", "FLOWERING"): (56, 90.0),
    ("rice", "TILLERING"): (35, 20.0),
    ("rice", "FLOWERING"): (61, 45.0),
    ("sorghum", "VEGETATIVE"): (30, 25.0),
    ("sorghum", "BOOTING"): (56, 70.0),
}

ACTIVE_CANOPY_STAGES: frozenset[str] = frozenset(
    {"VEGETATIVE", "FLOWERING", "TILLERING", "BOOTING"}
)
EXPECTED_PEAK_NDVI_MIN = 0.35


@dataclass(frozen=True)
class CalendarStageSlice:
    stage_code: str
    stage_name: str
    start_day_offset: int
    end_day_offset: int


@dataclass(frozen=True)
class GrowthRecordSlice:
    stage_code: str
    observed_date: date
    days_after_planting: int
    observed_height_cm: float | None
    source: str


@dataclass(frozen=True)
class SatelliteNdviSlice:
    acquired_date: date
    ndvi_mean: float
    anomaly_flag: bool
    valid_pixel_pct: float


@dataclass(frozen=True)
class DetectedGrowthAnomaly:
    code: str
    severity: Literal["LOW", "MODERATE", "HIGH"]
    source_kind: SourceKind
    provenance_class: ProvenanceClass
    title: str
    detail: str
    disclaimer_code: str | None = None


@dataclass(frozen=True)
class GrowthAnomalyReport:
    overall_status: Literal["NORMAL", "WATCH", "ANOMALY_DETECTED"]
    stage_alignment_status: str
    anomalies: list[DetectedGrowthAnomaly]
    phenology_disclaimer: str
    non_diagnostic_disclaimer: str


def compute_yield_t_per_ha(yield_kg: float | None, area_ha: float | None) -> float | None:
    """Return tonnes per hectare when both yield and positive field area are available."""
    if yield_kg is None or area_ha is None or area_ha <= 0:
        return None
    return round((yield_kg / 1000.0) / area_ha, 3)


def _expected_stage_for_dap(
    calendar_stages: list[CalendarStageSlice], dap: int
) -> CalendarStageSlice | None:
    for st in calendar_stages:
        if st.start_day_offset <= dap <= st.end_day_offset:
            return st
    return None


def evaluate_stage_alignment(
    calendar_stages: list[CalendarStageSlice],
    expected_stage_code: str | None,
    latest_observed_stage_code: str | None,
) -> tuple[str, int | None]:
    """Compare observed stage ordinal position against expected calendar stage."""
    if not latest_observed_stage_code:
        return "NO_FIELD_STAGE_RECORDED", None
    if not calendar_stages or not expected_stage_code:
        return "NO_CALENDAR_MATCH", None

    ordered = sorted(calendar_stages, key=lambda s: s.start_day_offset)
    idx_by_code = {s.stage_code.upper(): i for i, s in enumerate(ordered)}
    exp_idx = idx_by_code.get(expected_stage_code.upper())
    obs_idx = idx_by_code.get(latest_observed_stage_code.upper())
    if exp_idx is None or obs_idx is None:
        return "NO_CALENDAR_MATCH", None

    offset = obs_idx - exp_idx
    if offset < 0:
        return "DELAYED", offset
    if offset > 0:
        return "AHEAD", offset
    return "ALIGNED", 0


def detect_growth_anomalies(
    *,
    crop_code: str,
    cycle_status: str,
    planting_date: date,
    expected_harvest_date: date | None,
    reference_date: date,
    calendar_stages: list[CalendarStageSlice],
    field_growth_records: list[GrowthRecordSlice],
    ndvi_points: list[SatelliteNdviSlice],
) -> GrowthAnomalyReport:
    """Detect phenology delays, low height, satellite vigor drops, and overdue harvest."""
    norm_crop = crop_code.strip().lower()
    ordered_cal = sorted(calendar_stages, key=lambda s: s.start_day_offset)
    ordered_field = sorted(field_growth_records, key=lambda r: r.observed_date)
    ordered_ndvi = sorted(ndvi_points, key=lambda n: n.acquired_date)

    anomalies: list[DetectedGrowthAnomaly] = []

    ref_dap = (reference_date - planting_date).days
    ref_expected_stage = _expected_stage_for_dap(ordered_cal, ref_dap)
    latest_field = ordered_field[-1] if ordered_field else None

    if latest_field is not None:
        obs_expected = _expected_stage_for_dap(ordered_cal, latest_field.days_after_planting)
        alignment_status, stage_offset = evaluate_stage_alignment(
            ordered_cal,
            obs_expected.stage_code if obs_expected else None,
            latest_field.stage_code,
        )
    else:
        alignment_status, stage_offset = evaluate_stage_alignment(
            ordered_cal,
            ref_expected_stage.stage_code if ref_expected_stage else None,
            None,
        )

    # 1. Stage delay (FIELD_OBSERVED / OBSERVED)
    if (
        latest_field is not None
        and alignment_status == "DELAYED"
        and stage_offset is not None
    ):
        sev: Literal["LOW", "MODERATE", "HIGH"] = "HIGH" if stage_offset <= -2 else "MODERATE"
        anomalies.append(
            DetectedGrowthAnomaly(
                code="STAGE_DELAY",
                severity=sev,
                source_kind="FIELD_OBSERVED",
                provenance_class=ProvenanceClass.OBSERVED,
                title="Crop Development Stage Lagging Calendar",
                detail=(
                    f"Latest field-observed stage '{latest_field.stage_code}' at "
                    f"{latest_field.days_after_planting} DAP lags expected calendar stage "
                    f"by {abs(stage_offset)} stage(s). Check moisture, fertility, or "
                    "planting date accuracy."
                ),
            )
        )

    # 2. Height below conservative draft envelope (FIELD_OBSERVED / OBSERVED)
    height_records = [r for r in ordered_field if r.observed_height_cm is not None]
    if height_records:
        latest_h = height_records[-1]
        key = (norm_crop, latest_h.stage_code.upper())
        envelope = DRAFT_HEIGHT_MIN_CM.get(key)
        if envelope is not None and latest_h.observed_height_cm is not None:
            min_dap, min_cm = envelope
            if latest_h.days_after_planting >= min_dap and latest_h.observed_height_cm < min_cm:
                anomalies.append(
                    DetectedGrowthAnomaly(
                        code="HEIGHT_BELOW_EXPECTED_RANGE",
                        severity="MODERATE",
                        source_kind="FIELD_OBSERVED",
                        provenance_class=ProvenanceClass.OBSERVED,
                        title="Observed Plant Height Below Draft Range",
                        detail=(
                            f"Recorded height ({latest_h.observed_height_cm:.1f} cm at "
                            f"{latest_h.days_after_planting} DAP) is below draft baseline "
                            f"({min_cm:.1f} cm for {norm_crop} {latest_h.stage_code}). "
                            "Draft threshold pending NARS variety calibration."
                        ),
                    )
                )

    # 3. Satellite vegetation proxy checks (SATELLITE_PROXY / MODEL_ESTIMATE)
    if ordered_ndvi:
        dropped_points = [n for n in ordered_ndvi if n.anomaly_flag]
        if dropped_points:
            worst = min(dropped_points, key=lambda n: n.ndvi_mean)
            anomalies.append(
                DetectedGrowthAnomaly(
                    code="VEGETATION_DROP_PROXY",
                    severity="HIGH",
                    source_kind="SATELLITE_PROXY",
                    provenance_class=ProvenanceClass.MODEL_ESTIMATE,
                    title="Satellite Vegetation Drop Proxy Detected",
                    detail=(
                        f"SCL-masked Sentinel-2 NDVI flagged a temporal drop "
                        f"(NDVI={worst.ndvi_mean:.3f} on {worst.acquired_date.isoformat()}). "
                        "Remote-sensing proxy only — NOT disease confirmation."
                    ),
                    disclaimer_code=DISCLAIMER_CODE,
                )
            )
        latest_ndvi = ordered_ndvi[-1]
        ndvi_dap = (latest_ndvi.acquired_date - planting_date).days
        ndvi_stage = _expected_stage_for_dap(ordered_cal, ndvi_dap)
        stage_for_check = (
            latest_field.stage_code.upper()
            if latest_field is not None
            else (ndvi_stage.stage_code.upper() if ndvi_stage else None)
        )
        if (
            stage_for_check in ACTIVE_CANOPY_STAGES
            and latest_ndvi.ndvi_mean < EXPECTED_PEAK_NDVI_MIN
        ):
            anomalies.append(
                DetectedGrowthAnomaly(
                    code="SATELLITE_VIGOR_LOW",
                    severity="MODERATE",
                    source_kind="SATELLITE_PROXY",
                    provenance_class=ProvenanceClass.MODEL_ESTIMATE,
                    title="Low Satellite Canopy Vigor Proxy",
                    detail=(
                        f"Latest valid NDVI ({latest_ndvi.ndvi_mean:.3f} on "
                        f"{latest_ndvi.acquired_date.isoformat()}) is below "
                        f"{EXPECTED_PEAK_NDVI_MIN:.2f} "
                        f"during active canopy stage ({stage_for_check}). "
                        "Verify in field; proxy never confirms disease."
                    ),
                    disclaimer_code=DISCLAIMER_CODE,
                )
            )

    # 4. Harvest overdue (CALENDAR_REFERENCE / MODEL_ESTIMATE)
    if cycle_status == "ACTIVE":
        target_harvest: date | None = expected_harvest_date
        if target_harvest is None and ordered_cal:
            max_end = max(s.end_day_offset for s in ordered_cal)
            target_harvest = planting_date + timedelta(days=max_end)
        if target_harvest is not None and reference_date >= target_harvest + timedelta(days=14):
            overdue_days = (reference_date - target_harvest).days
            anomalies.append(
                DetectedGrowthAnomaly(
                    code="HARVEST_OVERDUE",
                    severity="LOW",
                    source_kind="CALENDAR_REFERENCE",
                    provenance_class=ProvenanceClass.MODEL_ESTIMATE,
                    title="Active Crop Cycle Past Expected Harvest",
                    detail=(
                        f"Cycle remains ACTIVE {overdue_days} day(s) past expected harvest "
                        f"({target_harvest.isoformat()}). Update harvest status or confirm "
                        "extended maturity."
                    ),
                )
            )

    if any(a.severity == "HIGH" for a in anomalies):
        overall: Literal["NORMAL", "WATCH", "ANOMALY_DETECTED"] = "ANOMALY_DETECTED"
    elif anomalies:
        overall = "WATCH"
    else:
        overall = "NORMAL"

    return GrowthAnomalyReport(
        overall_status=overall,
        stage_alignment_status=alignment_status,
        anomalies=anomalies,
        phenology_disclaimer=PHENOLOGY_DISCLAIMER,
        non_diagnostic_disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
    )
