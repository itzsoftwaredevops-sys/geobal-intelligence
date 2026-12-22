"""PestRisk heuristic scoring engine, pest catalog, and backtest evaluation harness."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.schemas import ClimateRiskLevel, PestIncidenceLevel, ProvenanceClass
from app.services.plant_health import validate_recommendation_safety

PESTRISK_ENGINE_VERSION = "pestrisk-heuristic-v1.0"

PESTRISK_LIMITATIONS = (
    "Heuristic rule-based estimate only — NO trained PestRisk ML model is deployed "
    "(baseline status: NOT_TRAINED). Scores depend on scouting completeness and "
    "gridded weather accuracy; field verification by an agronomist or extension "
    "officer is required before any control intervention."
)

_INCIDENCE_WEIGHTS: dict[str, float] = {
    PestIncidenceLevel.LOW.value: 0.12,
    PestIncidenceLevel.MODERATE.value: 0.25,
    PestIncidenceLevel.HIGH.value: 0.38,
    PestIncidenceLevel.CRITICAL.value: 0.45,
}


@dataclass(frozen=True)
class PestProfile:
    pest_code: str
    common_name: str
    scientific_name: str
    applicable_crops: tuple[str, ...]
    susceptible_stages: tuple[str, ...]
    optimal_temp_min_c: float
    optimal_temp_max_c: float
    optimal_humidity_min_pct: float
    optimal_humidity_max_pct: float
    dry_spell_favored: bool
    scouting_guidance: str
    reference_note: str


@dataclass(frozen=True)
class PestReportSignal:
    incidence_level: str
    verified: bool


@dataclass(frozen=True)
class PestRiskCalculation:
    pest_code: str
    score: float
    risk_level: ClimateRiskLevel
    confidence: float
    contributing_factors: list[str]
    provenance_class: ProvenanceClass
    engine_version: str
    is_ml_model: bool
    limitations: str
    recommended_action: str


@dataclass(frozen=True)
class BacktestSample:
    predicted_score: float
    predicted_level: ClimateRiskLevel
    actual_outbreak: bool


@dataclass(frozen=True)
class BacktestReport:
    sample_count: int
    brier_score: float | None
    high_risk_precision: float | None
    high_risk_recall: float | None
    high_risk_f1: float | None
    note: str


PEST_PROFILES: tuple[PestProfile, ...] = (
    PestProfile(
        pest_code="FALL_ARMYWORM",
        common_name="Fall Armyworm",
        scientific_name="Spodoptera frugiperda",
        applicable_crops=("maize", "sorghum"),
        susceptible_stages=("EMERGENCE", "VEGETATIVE", "FLOWERING"),
        optimal_temp_min_c=22.0,
        optimal_temp_max_c=34.0,
        optimal_humidity_min_pct=45.0,
        optimal_humidity_max_pct=80.0,
        dry_spell_favored=True,
        scouting_guidance=(
            "Inspect whorls of 20 plants across a W-pattern transect for windowpane "
            "leaf feeding, frass, and larvae; hand-pick egg masses on small plots and "
            "consult extension before considering registered IPM options."
        ),
        reference_note="FAO Fall Armyworm IPM Guidance (Draft — Pending NARS Review)",
    ),
    PestProfile(
        pest_code="MAIZE_STEM_BORER",
        common_name="Maize Stem Borer",
        scientific_name="Busseola fusca",
        applicable_crops=("maize", "sorghum"),
        susceptible_stages=("VEGETATIVE", "FLOWERING"),
        optimal_temp_min_c=20.0,
        optimal_temp_max_c=32.0,
        optimal_humidity_min_pct=60.0,
        optimal_humidity_max_pct=90.0,
        dry_spell_favored=False,
        scouting_guidance=(
            "Check young funnels for shot-hole leaf damage and dead-hearts; practice "
            "post-harvest stalk destruction and push-pull or intercropping where suitable."
        ),
        reference_note="IITA Stem Borer Management Notes (Draft — Pending NARS Review)",
    ),
    PestProfile(
        pest_code="RICE_GALL_MIDGE",
        common_name="African Rice Gall Midge",
        scientific_name="Orseolia oryzivora",
        applicable_crops=("rice",),
        susceptible_stages=("ESTABLISHMENT", "TILLERING"),
        optimal_temp_min_c=22.0,
        optimal_temp_max_c=32.0,
        optimal_humidity_min_pct=75.0,
        optimal_humidity_max_pct=98.0,
        dry_spell_favored=False,
        scouting_guidance=(
            "Scout lowland rice plots for tubular 'silver shoot' galls during early "
            "tillering; remove grassy weed hosts around bunds and record incidence counts."
        ),
        reference_note="AfricaRice Gall Midge Scouting Notes (Draft — Pending NARS Review)",
    ),
    PestProfile(
        pest_code="RICE_STEM_BORER",
        common_name="Rice Stem Borer",
        scientific_name="Chilo zacconius",
        applicable_crops=("rice",),
        susceptible_stages=("TILLERING", "FLOWERING"),
        optimal_temp_min_c=24.0,
        optimal_temp_max_c=34.0,
        optimal_humidity_min_pct=65.0,
        optimal_humidity_max_pct=95.0,
        dry_spell_favored=False,
        scouting_guidance=(
            "Monitor tillers for dead-hearts and panicles for whiteheads; encourage "
            "natural enemies and manage stubble promptly after harvest."
        ),
        reference_note="AfricaRice IPM Reference (Draft — Pending NARS Review)",
    ),
    PestProfile(
        pest_code="SORGHUM_MIDGE",
        common_name="Sorghum Midge",
        scientific_name="Stenodiplosis sorghicola",
        applicable_crops=("sorghum",),
        susceptible_stages=("BOOTING",),
        optimal_temp_min_c=24.0,
        optimal_temp_max_c=35.0,
        optimal_humidity_min_pct=55.0,
        optimal_humidity_max_pct=85.0,
        dry_spell_favored=False,
        scouting_guidance=(
            "Inspect flowering heads early in the morning for tiny orange midges; "
            "synchronize planting dates across neighboring plots and control wild sorghum hosts."
        ),
        reference_note="ICRISAT Sorghum Pest Notes (Draft — Pending NARS Review)",
    ),
    PestProfile(
        pest_code="SORGHUM_SHOOT_FLY",
        common_name="Sorghum Shoot Fly",
        scientific_name="Atherigona soccata",
        applicable_crops=("sorghum",),
        susceptible_stages=("EMERGENCE", "VEGETATIVE"),
        optimal_temp_min_c=22.0,
        optimal_temp_max_c=33.0,
        optimal_humidity_min_pct=60.0,
        optimal_humidity_max_pct=90.0,
        dry_spell_favored=False,
        scouting_guidance=(
            "Check seedlings for white cigar-shaped eggs and withered central shoots "
            "(dead-hearts); sow early at recommended spacing and remove infested seedlings."
        ),
        reference_note="ICRISAT Sorghum Shoot Fly Notes (Draft — Pending NARS Review)",
    ),
)

_PROFILE_BY_CODE: dict[str, PestProfile] = {p.pest_code: p for p in PEST_PROFILES}


def list_pest_profiles(crop_code: str | None = None) -> list[PestProfile]:
    """Return curated pest profiles, optionally filtered by crop code."""
    if not crop_code:
        return list(PEST_PROFILES)
    norm = crop_code.strip().lower()
    return [p for p in PEST_PROFILES if norm in p.applicable_crops]


def get_pest_profile(pest_code: str) -> PestProfile | None:
    """Lookup canonical pest profile by uppercase code."""
    return _PROFILE_BY_CODE.get(pest_code.strip().upper())


def score_pest_risk(
    *,
    pest_profile: PestProfile | None,
    pest_code_fallback: str | None = None,
    crop_code: str | None = None,
    stage_code: str | None = None,
    mean_temp_c: float | None = None,
    mean_humidity_pct: float | None = None,
    recent_rainfall_mm: float | None = None,
    field_reports_30d: list[PestReportSignal] | None = None,
    regional_affected_fields_30d: int = 0,
) -> PestRiskCalculation:
    """Compute transparent additive heuristic pest risk score (0.0..1.0)."""
    reports = field_reports_30d or []
    factors: list[str] = []
    norm_crop = crop_code.strip().lower() if crop_code else None
    norm_stage = stage_code.strip().upper() if stage_code else None
    active_code = (
        pest_profile.pest_code
        if pest_profile is not None
        else (pest_code_fallback or "GENERAL_PEST").strip().upper()
    )

    # 1. Crop & growth-stage susceptibility (0.0..0.25)
    stage_score = 0.0
    if pest_profile is not None:
        if norm_stage and norm_stage in pest_profile.susceptible_stages:
            stage_score = 0.25
            factors.append(f"susceptible_stage:{norm_stage}")
        elif norm_crop and norm_crop in pest_profile.applicable_crops:
            stage_score = 0.10
            factors.append(f"susceptible_crop:{norm_crop}")
    elif norm_crop:
        stage_score = 0.05
        factors.append(f"general_crop_exposure:{norm_crop}")

    # 2. Environmental suitability (0.0..0.30)
    env_score = 0.0
    has_weather = False
    if pest_profile is not None:
        if mean_temp_c is not None:
            has_weather = True
            if pest_profile.optimal_temp_min_c <= mean_temp_c <= pest_profile.optimal_temp_max_c:
                env_score += 0.15
                factors.append(f"favorable_temp_c:{mean_temp_c:.1f}")
        if mean_humidity_pct is not None:
            has_weather = True
            if (
                pest_profile.optimal_humidity_min_pct
                <= mean_humidity_pct
                <= pest_profile.optimal_humidity_max_pct
            ):
                env_score += 0.10
                factors.append(f"favorable_humidity_pct:{mean_humidity_pct:.1f}")
        if recent_rainfall_mm is not None:
            has_weather = True
            if pest_profile.dry_spell_favored and recent_rainfall_mm < 10.0:
                env_score += 0.05
                factors.append(f"dry_spell_favored_rain_mm:{recent_rainfall_mm:.1f}")
            elif not pest_profile.dry_spell_favored and recent_rainfall_mm >= 20.0:
                env_score += 0.05
                factors.append(f"humid_rain_mm:{recent_rainfall_mm:.1f}")
    elif mean_temp_c is not None or mean_humidity_pct is not None or recent_rainfall_mm is not None:
        has_weather = True

    # 3. Occurrence & regional spread (0.0..0.45)
    max_report_score = 0.0
    has_verified = False
    for rep in reports:
        base_w = _INCIDENCE_WEIGHTS.get(rep.incidence_level.upper(), 0.12)
        ver_mult = 1.0 if rep.verified else 0.65
        weighted = base_w * ver_mult
        if weighted > max_report_score:
            max_report_score = weighted
        if rep.verified:
            has_verified = True
    if reports:
        factors.append(
            f"recent_field_reports:{len(reports)}"
            + ("(includes_verified)" if has_verified else "(unverified_only)")
        )

    cluster_bonus = 0.0
    if regional_affected_fields_30d >= 2:
        cluster_bonus = 0.10
        factors.append(f"regional_cluster_fields:{regional_affected_fields_30d}")

    occ_score = min(0.45, max_report_score + cluster_bonus)

    total = round(min(1.0, max(0.0, stage_score + env_score + occ_score)), 3)
    if total >= 0.75:
        level = ClimateRiskLevel.CRITICAL
    elif total >= 0.50:
        level = ClimateRiskLevel.HIGH
    elif total >= 0.25:
        level = ClimateRiskLevel.MODERATE
    else:
        level = ClimateRiskLevel.LOW

    # Honest heuristic confidence (capped at 0.75 — never disguised as calibrated ML probability).
    confidence = 0.25
    if has_weather:
        confidence += 0.20
    if norm_stage is not None:
        confidence += 0.15
    if has_verified:
        confidence += 0.15
    confidence = round(min(0.75, confidence), 2)

    recommended = (
        pest_profile.scouting_guidance
        if pest_profile is not None
        else (
            "Increase structured field scouting (20 plants per plot), photograph affected "
            "plants, and refer suspected outbreaks to a qualified agronomist."
        )
    )
    safety = validate_recommendation_safety(
        f"PestRisk Action {active_code}", recommended, source_type="RULE_ENGINE"
    )
    if not safety.passed:  # pragma: no cover - defensive invariant
        raise ValueError(f"PestRisk recommended action failed safety check: {safety.violations}")

    return PestRiskCalculation(
        pest_code=active_code,
        score=total,
        risk_level=level,
        confidence=confidence,
        contributing_factors=factors,
        provenance_class=ProvenanceClass.MODEL_ESTIMATE,
        engine_version=PESTRISK_ENGINE_VERSION,
        is_ml_model=False,
        limitations=PESTRISK_LIMITATIONS,
        recommended_action=recommended,
    )


def evaluate_pest_risk_backtest(samples: list[BacktestSample]) -> BacktestReport:
    """Compute honest Brier score and high-risk precision/recall/F1 on labeled fixture cases."""
    if not samples:
        return BacktestReport(
            sample_count=0,
            brier_score=None,
            high_risk_precision=None,
            high_risk_recall=None,
            high_risk_f1=None,
            note="No labeled backtest cases supplied.",
        )

    brier_sum = 0.0
    tp = fp = fn = 0
    for s in samples:
        y = 1.0 if s.actual_outbreak else 0.0
        brier_sum += (s.predicted_score - y) ** 2
        pred_pos = s.predicted_level in {ClimateRiskLevel.HIGH, ClimateRiskLevel.CRITICAL}
        if pred_pos and s.actual_outbreak:
            tp += 1
        elif pred_pos and not s.actual_outbreak:
            fp += 1
        elif not pred_pos and s.actual_outbreak:
            fn += 1

    precision = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
    f1 = (
        round((2.0 * precision * recall) / (precision + recall), 4)
        if (precision + recall) > 0
        else 0.0
    )
    return BacktestReport(
        sample_count=len(samples),
        brier_score=round(brier_sum / len(samples), 4),
        high_risk_precision=precision,
        high_risk_recall=recall,
        high_risk_f1=f1,
        note=(
            "Fixture/backtest heuristic evaluation only — not a live production validation claim."
        ),
    )
