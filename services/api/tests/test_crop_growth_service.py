"""Unit tests for CropGrowth stage alignment, yield calculation, and anomaly detection."""

from __future__ import annotations

from datetime import date, timedelta

from app.core.schemas import ProvenanceClass
from app.services.crop_growth import (
    CalendarStageSlice,
    GrowthRecordSlice,
    SatelliteNdviSlice,
    compute_yield_t_per_ha,
    detect_growth_anomalies,
    evaluate_stage_alignment,
)
from app.services.geo_agro import DISCLAIMER_CODE

_MAIZE_CAL = [
    CalendarStageSlice("EMERGENCE", "Emergence", 0, 10),
    CalendarStageSlice("VEGETATIVE", "Vegetative", 11, 55),
    CalendarStageSlice("FLOWERING", "Tasseling & Silking", 56, 75),
    CalendarStageSlice("GRAIN_FILL", "Grain Fill & Harvest", 76, 115),
]


def test_stage_alignment_and_yield_helper() -> None:
    assert evaluate_stage_alignment(_MAIZE_CAL, "VEGETATIVE", "VEGETATIVE") == ("ALIGNED", 0)
    assert evaluate_stage_alignment(_MAIZE_CAL, "FLOWERING", "VEGETATIVE") == ("DELAYED", -1)
    assert evaluate_stage_alignment(_MAIZE_CAL, "GRAIN_FILL", "VEGETATIVE") == ("DELAYED", -2)
    assert evaluate_stage_alignment(_MAIZE_CAL, "VEGETATIVE", "FLOWERING") == ("AHEAD", 1)
    assert evaluate_stage_alignment(_MAIZE_CAL, "VEGETATIVE", None) == (
        "NO_FIELD_STAGE_RECORDED",
        None,
    )

    assert compute_yield_t_per_ha(4500.0, 2.0) == 2.25
    assert compute_yield_t_per_ha(None, 2.0) is None
    assert compute_yield_t_per_ha(4500.0, 0.0) is None


def test_detect_growth_anomalies_normal_vs_multi_source_anomalies() -> None:
    planting = date(2026, 6, 1)

    normal = detect_growth_anomalies(
        crop_code="maize",
        cycle_status="ACTIVE",
        planting_date=planting,
        expected_harvest_date=planting + timedelta(days=115),
        reference_date=planting + timedelta(days=40),
        calendar_stages=_MAIZE_CAL,
        field_growth_records=[
            GrowthRecordSlice("VEGETATIVE", planting + timedelta(days=38), 38, 65.0, "FARMER")
        ],
        ndvi_points=[SatelliteNdviSlice(planting + timedelta(days=36), 0.72, False, 90.0)],
    )
    assert normal.overall_status == "NORMAL"
    assert normal.stage_alignment_status == "ALIGNED"
    assert normal.anomalies == []

    # Delayed by 2 stages, stunted height, satellite drop + low NDVI, overdue harvest
    flagged = detect_growth_anomalies(
        crop_code="maize",
        cycle_status="ACTIVE",
        planting_date=planting,
        expected_harvest_date=planting + timedelta(days=115),
        reference_date=planting + timedelta(days=140),
        calendar_stages=_MAIZE_CAL,
        field_growth_records=[
            GrowthRecordSlice("VEGETATIVE", planting + timedelta(days=80), 80, 24.0, "FARMER")
        ],
        ndvi_points=[SatelliteNdviSlice(planting + timedelta(days=75), 0.28, True, 85.0)],
    )
    assert flagged.overall_status == "ANOMALY_DETECTED"
    codes = {a.code: a for a in flagged.anomalies}
    assert codes["STAGE_DELAY"].provenance_class == ProvenanceClass.OBSERVED
    assert codes["STAGE_DELAY"].severity == "HIGH"
    assert codes["HEIGHT_BELOW_EXPECTED_RANGE"].source_kind == "FIELD_OBSERVED"
    assert codes["VEGETATION_DROP_PROXY"].source_kind == "SATELLITE_PROXY"
    assert codes["VEGETATION_DROP_PROXY"].provenance_class == ProvenanceClass.MODEL_ESTIMATE
    assert codes["VEGETATION_DROP_PROXY"].disclaimer_code == DISCLAIMER_CODE
    assert codes["SATELLITE_VIGOR_LOW"].disclaimer_code == DISCLAIMER_CODE
    assert codes["HARVEST_OVERDUE"].source_kind == "CALENDAR_REFERENCE"
