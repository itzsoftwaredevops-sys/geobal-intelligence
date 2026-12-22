"""Unit tests for PestRisk catalog, heuristic scoring, provenance, safety & backtest harness."""

from __future__ import annotations

from app.core.schemas import ClimateRiskLevel, ProvenanceClass
from app.services.pest_risk import (
    PESTRISK_ENGINE_VERSION,
    BacktestSample,
    PestReportSignal,
    evaluate_pest_risk_backtest,
    get_pest_profile,
    list_pest_profiles,
    score_pest_risk,
)
from app.services.plant_health import validate_recommendation_safety


def test_pest_catalog_coverage_and_safety() -> None:
    all_profiles = list_pest_profiles()
    assert len(all_profiles) == 6
    for crop in ("maize", "rice", "sorghum"):
        assert len(list_pest_profiles(crop_code=crop)) >= 2
    for profile in all_profiles:
        check = validate_recommendation_safety(
            profile.common_name, profile.scouting_guidance, source_type="RULE_ENGINE"
        )
        assert check.passed is True


def test_heuristic_scoring_low_vs_critical_and_honest_confidence() -> None:
    faw = get_pest_profile("FALL_ARMYWORM")
    assert faw is not None

    low = score_pest_risk(
        pest_profile=faw,
        crop_code="rice",
        stage_code="MATURITY",
        mean_temp_c=None,
        mean_humidity_pct=None,
        recent_rainfall_mm=None,
        field_reports_30d=[],
        regional_affected_fields_30d=0,
    )
    assert low.risk_level == ClimateRiskLevel.LOW
    assert low.score == 0.0
    assert low.confidence <= 0.40
    assert low.is_ml_model is False
    assert low.provenance_class == ProvenanceClass.MODEL_ESTIMATE
    assert low.engine_version == PESTRISK_ENGINE_VERSION
    assert "NOT_TRAINED" in low.limitations

    critical = score_pest_risk(
        pest_profile=faw,
        crop_code="maize",
        stage_code="VEGETATIVE",
        mean_temp_c=28.0,
        mean_humidity_pct=65.0,
        recent_rainfall_mm=4.0,
        field_reports_30d=[PestReportSignal(incidence_level="HIGH", verified=True)],
        regional_affected_fields_30d=3,
    )
    assert critical.risk_level == ClimateRiskLevel.CRITICAL
    assert critical.score >= 0.75
    assert critical.confidence == 0.75
    assert "susceptible_stage:VEGETATIVE" in critical.contributing_factors
    assert "regional_cluster_fields:3" in critical.contributing_factors


def test_pest_risk_backtest_evaluation_harness() -> None:
    samples = [
        BacktestSample(0.82, ClimateRiskLevel.CRITICAL, True),
        BacktestSample(0.65, ClimateRiskLevel.HIGH, True),
        BacktestSample(0.55, ClimateRiskLevel.HIGH, False),
        BacktestSample(0.15, ClimateRiskLevel.LOW, False),
    ]
    report = evaluate_pest_risk_backtest(samples)
    assert report.sample_count == 4
    assert report.brier_score is not None and 0.0 <= report.brier_score <= 1.0
    assert report.high_risk_recall == 1.0
    assert report.high_risk_precision == round(2 / 3, 4)
    assert "not a live production validation claim" in report.note.lower()

    empty = evaluate_pest_risk_backtest([])
    assert empty.sample_count == 0
    assert empty.brier_score is None
