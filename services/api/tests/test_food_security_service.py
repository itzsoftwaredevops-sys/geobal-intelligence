"""Unit tests for FoodSecurity k-anonymity, coarse gridding, vulnerability & CSV safety."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from app.core.schemas import ReportFormat, ReportType, VulnerabilityLevel
from app.services.food_security import (
    SIMULATED_DATA_BANNER,
    RegionSignalInput,
    compute_regional_vulnerability,
    render_report_bytes,
    sanitize_csv_cell,
    snap_to_coarse_grid,
)


def test_k_anonymity_boundary_and_coarse_grid_snapping() -> None:
    slat, slon = snap_to_coarse_grid(10.5234, 7.4321, step_deg=0.5)
    assert slat == 10.75
    assert slon == 7.25

    suppressed = compute_regional_vulnerability(
        RegionSignalInput(
            country_code="NG",
            admin_region="SmallDistrict",
            distinct_farms_count=9,
            field_count=12,
            active_cycles_count=8,
            harvested_cycles_count=1,
            confirmed_diagnoses_count=4,
            high_severity_diagnoses_count=2,
            pest_reports_30d=5,
            mean_ndvi_scl_passed=0.29,
            ndvi_anomaly_fields=3,
            coarse_lat=10.5234,
            coarse_lon=7.4321,
        ),
        k_threshold=10,
    )
    assert suppressed.k_anonymity_suppressed is True
    assert suppressed.vulnerability_level == VulnerabilityLevel.SUPPRESSED
    assert suppressed.distinct_farms_count is None
    assert suppressed.field_count is None
    assert suppressed.confirmed_diagnoses_count is None
    assert suppressed.vulnerability_score is None
    assert suppressed.coarse_centroid is None

    released = compute_regional_vulnerability(
        RegionSignalInput(
            country_code="NG",
            admin_region="LargeDistrict",
            distinct_farms_count=10,
            field_count=10,
            active_cycles_count=10,
            harvested_cycles_count=0,
            confirmed_diagnoses_count=3,
            high_severity_diagnoses_count=3,
            pest_reports_30d=4,
            high_pest_risk_fields=5,
            mean_ndvi_scl_passed=0.31,
            ndvi_anomaly_fields=6,
            mean_temp_c=36.5,
            recent_rainfall_mm=1.2,
            weather_data_type="FORECAST",
            coarse_lat=10.5234,
            coarse_lon=7.4321,
        ),
        k_threshold=10,
    )
    assert released.k_anonymity_suppressed is False
    assert released.is_ml_model is False
    assert released.vulnerability_score is not None and released.vulnerability_score >= 0.70
    assert released.vulnerability_level == VulnerabilityLevel.CRITICAL
    assert released.coarse_centroid == {"type": "Point", "coordinates": [7.25, 10.75]}
    assert released.provenance_breakdown["observations"] == "OBSERVED"
    assert released.provenance_breakdown["vulnerability_index"] == "MODEL_ESTIMATE"
    assert released.provenance_breakdown["weather"] == "FORECAST"
    assert any("ANOMALY_NOT_DISEASE_CONFIRMATION" in f for f in released.contributing_factors)


def test_csv_injection_neutralization_and_report_serializers() -> None:
    assert sanitize_csv_cell("=HYPERLINK('http://evil')") == "'=HYPERLINK('http://evil')"
    assert sanitize_csv_cell("+cmd|'/C calc'") == "'+cmd|'/C calc'"
    assert sanitize_csv_cell("-1+1") == "'-1+1"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("Kaduna") == "Kaduna"

    ind = compute_regional_vulnerability(
        RegionSignalInput(
            country_code="NG",
            admin_region="=EvilRegion",
            distinct_farms_count=11,
            field_count=11,
            active_cycles_count=10,
            harvested_cycles_count=1,
            mean_ndvi_scl_passed=0.55,
            coarse_lat=11.0,
            coarse_lon=8.0,
            contains_simulated=True,
            all_simulated=True,
        ),
        k_threshold=10,
    )
    assert ind.provenance_breakdown["observations"] == "SIMULATED"
    assert ind.provenance_breakdown["vulnerability_index"] == "SIMULATED"

    sup = compute_regional_vulnerability(
        RegionSignalInput(
            country_code="NG",
            admin_region="HiddenRegion",
            distinct_farms_count=2,
            field_count=2,
            active_cycles_count=2,
            harvested_cycles_count=0,
            coarse_lat=9.0,
            coarse_lon=7.0,
        ),
        k_threshold=10,
    )
    now = datetime.now(UTC)

    csv_bytes, csv_mime, csv_ext = render_report_bytes(
        report_type=ReportType.REGIONAL_FOOD_SECURITY,
        report_format=ReportFormat.CSV,
        organization_id="00000000-0000-0000-0000-000000000001",
        generated_at=now,
        scope_filters={},
        overview_summary={},
        indicators=[ind, sup],
        contains_simulated=True,
    )
    assert csv_ext == "csv" and "text/csv" in csv_mime
    csv_text = csv_bytes.decode("utf-8")
    assert "NG:=EvilRegion,NG,'=EvilRegion" in csv_text
    assert SIMULATED_DATA_BANNER in csv_text

    gj_bytes, gj_mime, gj_ext = render_report_bytes(
        report_type=ReportType.REGIONAL_FOOD_SECURITY,
        report_format=ReportFormat.GEOJSON,
        organization_id="00000000-0000-0000-0000-000000000001",
        generated_at=now,
        scope_filters={},
        overview_summary={},
        indicators=[ind, sup],
        contains_simulated=True,
    )
    assert gj_ext == "geojson" and gj_mime == "application/geo+json"
    fc = json.loads(gj_bytes.decode("utf-8"))
    assert len(fc["features"]) == 1  # suppressed cell omitted from geometry
    assert fc["metadata"]["suppressed_regions_count"] == 1
    assert fc["metadata"]["simulated_data_banner"] == SIMULATED_DATA_BANNER

    j_bytes, j_mime, j_ext = render_report_bytes(
        report_type=ReportType.REGIONAL_FOOD_SECURITY,
        report_format=ReportFormat.JSON,
        organization_id="00000000-0000-0000-0000-000000000001",
        generated_at=now,
        scope_filters={},
        overview_summary={"total_distinct_farms": 13},
        indicators=[ind, sup],
        contains_simulated=True,
    )
    assert j_ext == "json" and j_mime == "application/json"
    body = json.loads(j_bytes.decode("utf-8"))
    assert body["contains_simulated"] is True
    assert body["is_ml_model"] is False