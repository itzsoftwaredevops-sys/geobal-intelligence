"""PlantHealth domain engine: growth-stage context, nutrient indicators, safety & IPM drafts."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.db.models import Crop, CropCalendar, CropCycle

PLANTHEALTH_RULE_VERSION = "planthealth-ipm-v1.0"

SEVERITY_PRIORITY: dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MODERATE": 2,
    "LOW": 3,
    "UNKNOWN": 4,
}

UNCONFIRMED_DIAGNOSIS_STATUSES: frozenset[str] = frozenset(
    {"POSSIBLE_SYMPTOM", "AI_SCREENING", "UNCERTAIN"}
)

CLINICAL_DISCLAIMERS: dict[str, str] = {
    "EXPERT_CONFIRMED": (
        "Confirmed by an authorized agronomist review. Follow local extension "
        "and regulatory guidance when implementing field interventions."
    ),
    "REJECTED": (
        "This preliminary assessment was rejected after expert review. "
        "Retain the observation record for historical auditability."
    ),
    "UNCONFIRMED": (
        "Preliminary observation or AI screening only — NOT a confirmed diagnosis. "
        "Qualified agronomist review is required before chemical or high-cost action."
    ),
}

FIELD_SUMMARY_DISCLAIMER = (
    "PlantHealth aggregates preliminary symptom reports and expert reviews. "
    "Unconfirmed entries must not be treated as confirmed disease diagnoses."
)

BANNED_HAZARDOUS_SUBSTANCES: tuple[str, ...] = (
    "paraquat",
    "carbofuran",
    "monocrotophos",
    "endosulfan",
    "methamidophos",
    "aldicarb",
    "phorate",
    "methyl parathion",
    "dichlorvos",
)

_DOSAGE_UNIT_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ml|l|g|kg|cc|oz|tbsp|tsp)\s*(?:/|per)\s*"
    r"(?:l|liter|litre|ha|hectare|acre|knapsack|tank|sprayer)\b",
    re.IGNORECASE,
)
_PPM_PATTERN = re.compile(r"\b\d+(?:\.\d+)?\s*ppm\b", re.IGNORECASE)
_CHEMICAL_CONTEXT_PATTERN = re.compile(
    r"\b(?:spray|chemical|fungicide|insecticide|herbicide|pesticide|acaricide|nematicide)\b",
    re.IGNORECASE,
)

_LOCALIZED_DRAFT_PREFIXES: dict[str, dict[str, str]] = {
    "en": {
        "title": "IPM PlantHealth Guidance",
        "urgent": "URGENT ESCALATION: Contact a qualified agronomist or extension officer.",
        "fallback": "",
    },
    "ha": {
        "title": "Jagorar Lafiyar Shuka (IPM)",
        "urgent": "GAGGAWA: Tuntubi masanin noma ko jami'in fadakarwa nan take.",
        "fallback": (
            "Localized Hausa agronomic body templates are pending NARS review; "
            "English draft body is shown below."
        ),
    },
    "yo": {
        "title": "Ìtọ́sọ́nà Ìlera Ohun-ọ̀gbìn (IPM)",
        "urgent": "PÀJÁWÌRÌ: Kàn sí onímọ̀ ọ̀gbìn tàbí òṣìṣẹ́ ìdánilẹ́kọ̀ọ́ kíákíá.",
        "fallback": (
            "Localized Yoruba agronomic body templates are pending NARS review; "
            "English draft body is shown below."
        ),
    },
    "ig": {
        "title": "Ntuziaka Ahụike Ihe Ọkụkụ (IPM)",
        "urgent": "ỌSỌỌSỌ: Kpọtụrụ ọkachamara ọrụ ugbo ozugbo.",
        "fallback": (
            "Localized Igbo agronomic body templates are pending NARS review; "
            "English draft body is shown below."
        ),
    },
    "fr": {
        "title": "Recommandations Santé Végétale (GIP/IPM)",
        "urgent": "ESCALADE URGENTE : Contactez rapidement un agronome qualifié.",
        "fallback": (
            "Les modèles agronomiques complets en français sont en attente de validation NARS ; "
            "le texte provisoire en anglais est affiché ci-dessous."
        ),
    },
}


@dataclass(frozen=True)
class GrowthStageContext:
    crop_code: str
    crop_name: str
    crop_cycle_id: str | None
    planting_date: date | None
    days_after_planting: int | None
    stage_code: str | None
    stage_name: str | None
    calendar_attribution: str | None
    context_note: str


@dataclass(frozen=True)
class NutrientIndicator:
    indicator_code: str
    nutrient: str
    applicable_crops: tuple[str, ...]
    visual_cues: tuple[str, ...]
    differentiation_notes: str
    recommended_verification: str
    keywords: tuple[str, ...]
    disclaimer: str


@dataclass(frozen=True)
class NutrientIndicatorMatch:
    indicator: NutrientIndicator
    matched_keywords: tuple[str, ...]


@dataclass(frozen=True)
class SafetyCheckResult:
    passed: bool
    violations: list[str]
    safety_note: str


@dataclass(frozen=True)
class GuidanceDraft:
    title: str
    body: str
    rule_version: str
    source_type: str
    requires_expert_review: bool
    safety_checked: bool
    language_code: str


_NUTRIENT_DISCLAIMER = (
    "Nutrient-deficiency candidate indicator only — NOT a confirmed diagnosis. "
    "Soil/tissue testing or qualified agronomist inspection is required before fertilizing."
)

NUTRIENT_INDICATORS: tuple[NutrientIndicator, ...] = (
    NutrientIndicator(
        indicator_code="NITROGEN_DEFICIENCY_CANDIDATE",
        nutrient="Nitrogen (N)",
        applicable_crops=("maize", "rice", "sorghum"),
        visual_cues=(
            "Pale yellowing (chlorosis) starting on older lower leaves",
            "V-shaped yellowing progressing from leaf tip along the midrib in maize",
            "Stunted vegetative vigor and thin stems across broad patches",
        ),
        differentiation_notes=(
            "Unlike most fungal blights, symptoms lack discrete necrotic lesions or fungal "
            "sporulation and appear symmetrically along the midrib or uniformly across plots."
        ),
        recommended_verification=(
            "Compare against recent fertilizer logs, check drainage/waterlogging, and confirm "
            "with soil nitrate testing or an agronomist."
        ),
        keywords=(
            "yellow",
            "chlorosis",
            "v-shaped",
            "lower leaves",
            "older leaves",
            "pale",
            "stunt",
        ),
        disclaimer=_NUTRIENT_DISCLAIMER,
    ),
    NutrientIndicator(
        indicator_code="PHOSPHORUS_DEFICIENCY_CANDIDATE",
        nutrient="Phosphorus (P)",
        applicable_crops=("maize", "sorghum", "rice"),
        visual_cues=(
            "Purplish or reddish tint along leaf margins and sheaths on young plants",
            "Delayed emergence, weak root establishment, or dark-green stunted seedlings",
        ),
        differentiation_notes=(
            "Cool soil temperatures or root compaction can trigger temporary purpling similar "
            "to varietal pigment; inspect root vigor before assuming P deficiency."
        ),
        recommended_verification=(
            "Confirm with soil pH and available-P testing plus extension officer inspection."
        ),
        keywords=("purple", "purplish", "reddish", "violet", "seedling", "delayed", "root"),
        disclaimer=_NUTRIENT_DISCLAIMER,
    ),
    NutrientIndicator(
        indicator_code="POTASSIUM_DEFICIENCY_CANDIDATE",
        nutrient="Potassium (K)",
        applicable_crops=("maize", "rice", "sorghum"),
        visual_cues=(
            "Scorching, browning, or yellowing along margins and tips of older lower leaves",
            "Weak stalks prone to lodging during wind or grain fill",
        ),
        differentiation_notes=(
            "Marginal leaf burn may mimic drought stress or salt injury; check soil moisture "
            "and irrigation salinity alongside plant symptoms."
        ),
        recommended_verification=(
            "Perform soil exchangeable-K analysis and review residue-removal history."
        ),
        keywords=("scorch", "margin", "edge", "burnt", "brown tip", "lodging", "weak stalk"),
        disclaimer=_NUTRIENT_DISCLAIMER,
    ),
    NutrientIndicator(
        indicator_code="ZINC_OR_IRON_CHLOROSIS_CANDIDATE",
        nutrient="Zinc (Zn) / Iron (Fe)",
        applicable_crops=("maize", "rice", "sorghum"),
        visual_cues=(
            "Interveinal yellowing or broad whitish-yellow bands on newly emerged upper leaves",
            "Shortened internodes or rosette appearance in zinc-sensitive rice/maize soils",
        ),
        differentiation_notes=(
            "Unlike nitrogen deficiency (older leaves), Zn/Fe chlorosis concentrates on young "
            "upper leaves; high soil pH or prolonged flooding commonly reduces availability."
        ),
        recommended_verification=(
            "Test soil pH and micronutrient availability (DTPA-Zn/Fe) before foliar applications."
        ),
        keywords=("interveinal", "upper leaves", "young leaves", "whitish", "band", "new leaf"),
        disclaimer=_NUTRIENT_DISCLAIMER,
    ),
    NutrientIndicator(
        indicator_code="MAGNESIUM_DEFICIENCY_CANDIDATE",
        nutrient="Magnesium (Mg)",
        applicable_crops=("maize", "sorghum", "rice"),
        visual_cues=(
            "Interveinal striping (yellow/white stripes between green veins) on older leaves",
            "Beaded or streaked chlorosis that may turn reddish-purple under bright sunlight",
        ),
        differentiation_notes=(
            "Stripe patterns can resemble viral streak diseases (e.g., maize streak virus); "
            "check whether symptoms affect older leaves uniformly vs random insect-vectored plants."
        ),
        recommended_verification=(
            "Distinguish via agronomist review and leaf-tissue or soil Mg/K ratio testing."
        ),
        keywords=("stripe", "striped", "interveinal", "vein", "older leaves", "streak"),
        disclaimer=_NUTRIENT_DISCLAIMER,
    ),
)


def get_clinical_disclaimer(assessment_status: str) -> str:
    """Return mandatory non-ambiguous disclaimer matching diagnosis confirmation state."""
    if assessment_status == "EXPERT_CONFIRMED":
        return CLINICAL_DISCLAIMERS["EXPERT_CONFIRMED"]
    if assessment_status == "REJECTED":
        return CLINICAL_DISCLAIMERS["REJECTED"]
    return CLINICAL_DISCLAIMERS["UNCONFIRMED"]


def resolve_growth_stage_context(
    db: Session,
    crop: Crop,
    farm_country_code: str,
    crop_cycle: CropCycle | None,
    reference_date: date,
) -> GrowthStageContext:
    """Resolve crop calendar growth stage from cycle planting date without fabricating values."""
    if crop_cycle is None:
        return GrowthStageContext(
            crop_code=crop.code,
            crop_name=crop.common_name,
            crop_cycle_id=None,
            planting_date=None,
            days_after_planting=None,
            stage_code=None,
            stage_name=None,
            calendar_attribution=None,
            context_note=(
                "No crop cycle is linked to this record; growth-stage context is unavailable."
            ),
        )

    dap = (reference_date - crop_cycle.planting_date).days
    if dap < 0:
        return GrowthStageContext(
            crop_code=crop.code,
            crop_name=crop.common_name,
            crop_cycle_id=str(crop_cycle.id),
            planting_date=crop_cycle.planting_date,
            days_after_planting=dap,
            stage_code=None,
            stage_name=None,
            calendar_attribution=None,
            context_note="Reference date precedes recorded planting date (pre-planting).",
        )

    entry = db.scalar(
        sa.select(CropCalendar)
        .where(
            CropCalendar.crop_id == crop.id,
            CropCalendar.country_code == farm_country_code.upper(),
            CropCalendar.start_day_offset <= dap,
            CropCalendar.end_day_offset >= dap,
        )
        .limit(1)
    )
    if entry is None:
        entry = db.scalar(
            sa.select(CropCalendar)
            .where(
                CropCalendar.crop_id == crop.id,
                CropCalendar.start_day_offset <= dap,
                CropCalendar.end_day_offset >= dap,
            )
            .limit(1)
        )

    if entry is None:
        return GrowthStageContext(
            crop_code=crop.code,
            crop_name=crop.common_name,
            crop_cycle_id=str(crop_cycle.id),
            planting_date=crop_cycle.planting_date,
            days_after_planting=dap,
            stage_code=None,
            stage_name=None,
            calendar_attribution=None,
            context_note=(
                f"Day {dap} after planting is outside configured crop calendar stage bounds."
            ),
        )

    return GrowthStageContext(
        crop_code=crop.code,
        crop_name=crop.common_name,
        crop_cycle_id=str(crop_cycle.id),
        planting_date=crop_cycle.planting_date,
        days_after_planting=dap,
        stage_code=entry.stage_code,
        stage_name=entry.stage_name,
        calendar_attribution=entry.source_attribution,
        context_note=(
            f"Derived from calendar stage '{entry.stage_name}' ({entry.start_day_offset}-"
            f"{entry.end_day_offset} DAP). Confirm actual phenology in the field."
        ),
    )


def list_nutrient_indicators(
    crop_code: str | None = None,
    symptom_text: str | None = None,
) -> list[NutrientIndicatorMatch]:
    """Filter nutrient-deficiency indicators by crop and score keyword matches."""
    normalized_crop = crop_code.strip().lower() if crop_code else None
    normalized_text = symptom_text.strip().lower() if symptom_text else ""

    matches: list[NutrientIndicatorMatch] = []
    for ind in NUTRIENT_INDICATORS:
        if normalized_crop and normalized_crop not in ind.applicable_crops:
            continue
        matched = (
            tuple(kw for kw in ind.keywords if kw in normalized_text)
            if normalized_text
            else ()
        )
        if normalized_text and not matched:
            continue
        matches.append(NutrientIndicatorMatch(indicator=ind, matched_keywords=matched))

    if normalized_text:
        matches.sort(key=lambda m: (-len(m.matched_keywords), m.indicator.indicator_code))
    return matches


def validate_recommendation_safety(
    title: str,
    body: str,
    source_type: str,
) -> SafetyCheckResult:
    """Enforce deterministic safety guardrails against banned chemicals & unverified dosages."""
    combined = f"{title} {body}"
    lowered = combined.lower()
    violations: list[str] = []

    for substance in BANNED_HAZARDOUS_SUBSTANCES:
        if re.search(rf"\b{re.escape(substance)}\b", lowered):
            violations.append(f"BANNED_HAZARDOUS_SUBSTANCE:{substance}")

    if source_type != "EXPERT_AUTHORED":
        has_dosage_rate = bool(_DOSAGE_UNIT_PATTERN.search(combined))
        has_ppm_chem = bool(
            _PPM_PATTERN.search(combined) and _CHEMICAL_CONTEXT_PATTERN.search(combined)
        )
        if has_dosage_rate or has_ppm_chem:
            violations.append("UNVERIFIED_CHEMICAL_DOSAGE")

    if violations:
        return SafetyCheckResult(
            passed=False,
            violations=violations,
            safety_note=(
                "Recommendation blocked by PlantHealth safety guardrail. Remove banned WHO "
                "Class Ia/Ib substances and avoid automated chemical dosage prescriptions."
            ),
        )

    return SafetyCheckResult(
        passed=True,
        violations=[],
        safety_note="Passed deterministic banned-substance and chemical-dosage safety checks.",
    )


def generate_guidance_draft(
    *,
    crop_code: str,
    condition_code: str | None,
    severity_level: str,
    assessment_status: str,
    nutrient_deficiency_flag: bool,
    language_code: str = "en",
) -> GuidanceDraft:
    """Produce non-chemical, evidence-backed IPM draft guidance citing draft references."""
    locale = language_code if language_code in _LOCALIZED_DRAFT_PREFIXES else "en"
    loc = _LOCALIZED_DRAFT_PREFIXES[locale]
    crop_label = crop_code.strip().capitalize()
    cond_label = condition_code.strip() if condition_code else "unspecified plant stress"

    lines: list[str] = []
    if loc["fallback"]:
        lines.append(loc["fallback"])
    if severity_level in {"HIGH", "CRITICAL"}:
        lines.append(loc["urgent"])

    lines.append(
        f"Crop: {crop_label}. Recorded focus: {cond_label} "
        f"(status: {assessment_status}, severity: {severity_level})."
    )
    lines.append(
        "Recommended non-chemical scouting & IPM steps: "
        "(1) Inspect at least 10-20 plants across a W-pattern transect to estimate incidence "
        "and whether symptoms follow field edges, low-lying wet zones, or random plants. "
        "(2) Capture clear daylight photos of affected leaves (upper and lower surfaces), "
        "stems, and whole-plant context before disturbing the plot. "
        "(3) Practice field sanitation by isolating or removing severely affected plant debris "
        "where appropriate and avoiding movement of tools from affected to healthy plots."
    )
    if nutrient_deficiency_flag:
        lines.append(
            "Nutrient-deficiency candidate flagged: review recent fertilizer history, soil "
            "drainage, and pH. Request soil or leaf-tissue testing before applying soil "
            "amendments to avoid misdiagnosing nutrient stress as infectious disease."
        )
    if assessment_status != "EXPERT_CONFIRMED":
        lines.append(
            "Confirmation gate: This guidance is provisional pending qualified agronomist "
            "review. Do NOT apply chemical pesticides or unverified dosages based on "
            "unconfirmed symptoms."
        )
    else:
        lines.append(
            "Follow country-registered label guidance under local extension supervision if "
            "further intervention beyond cultural/IPM controls is warranted."
        )

    lines.append(
        "References (Draft — Pending NARS Country Validation): FAO Integrated Pest Management "
        "Principles; IITA Maize Health Scouting Guides; AfricaRice / ICRISAT Field Diagnostics."
    )

    title = f"{loc['title']} — {crop_label} ({cond_label})"[:200]
    body = " ".join(lines)

    safety = validate_recommendation_safety(title, body, source_type="RULE_ENGINE")
    if not safety.passed:  # pragma: no cover - defensive invariant
        raise ValueError(f"Generated guidance draft failed safety check: {safety.violations}")

    return GuidanceDraft(
        title=title,
        body=body,
        rule_version=PLANTHEALTH_RULE_VERSION,
        source_type="RULE_ENGINE",
        requires_expert_review=(assessment_status != "EXPERT_CONFIRMED"),
        safety_checked=True,
        language_code=locale,
    )
