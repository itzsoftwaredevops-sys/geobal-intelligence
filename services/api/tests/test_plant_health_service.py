"""Unit tests for PlantHealth growth-stage context, nutrient indicators, safety & IPM drafts."""

from __future__ import annotations

from datetime import date, timedelta

import sqlalchemy as sa
from app.db.models import Crop, CropCycle, Farm, Field, Organization, User
from app.db.seed import seed_reference_data
from app.services.plant_health import (
    PLANTHEALTH_RULE_VERSION,
    generate_guidance_draft,
    get_clinical_disclaimer,
    list_nutrient_indicators,
    resolve_growth_stage_context,
    validate_recommendation_safety,
)
from sqlalchemy.orm import Session


def test_growth_stage_context_resolution(db_session: Session) -> None:
    seed_reference_data(db_session)
    maize = db_session.scalar(sa.select(Crop).where(Crop.code == "maize"))
    assert maize is not None

    org = Organization(
        name="PH Test Org", slug="ph-test-org", org_type="COOPERATIVE", country_code="NG"
    )
    user = User(
        email="ph-stage@example.invalid",
        full_name="Stage Tester",
        password_hash="not-used",  # noqa: S106
    )
    db_session.add_all([org, user])
    db_session.flush()
    farm = Farm(
        organization_id=org.id,
        owner_user_id=user.id,
        name="Stage Farm",
        country_code="NG",
        admin_region="Kano",
    )
    db_session.add(farm)
    db_session.flush()
    field = Field(organization_id=org.id, farm_id=farm.id, name="Block A")
    db_session.add(field)
    db_session.flush()

    planting = date(2026, 6, 1)
    cycle = CropCycle(
        organization_id=org.id,
        field_id=field.id,
        crop_id=maize.id,
        planting_date=planting,
        status="ACTIVE",
    )
    db_session.add(cycle)
    db_session.flush()

    # No cycle linked -> stage is None, no invented stage.
    no_cycle = resolve_growth_stage_context(db_session, maize, "NG", None, planting)
    assert no_cycle.stage_code is None
    assert no_cycle.days_after_planting is None

    # Pre-planting reference date
    pre = resolve_growth_stage_context(db_session, maize, "NG", cycle, planting - timedelta(days=3))
    assert pre.stage_code is None
    assert pre.days_after_planting == -3

    # Day 25 -> VEGETATIVE in draft NG maize calendar (11-55 DAP)
    veg = resolve_growth_stage_context(
        db_session, maize, "NG", cycle, planting + timedelta(days=25)
    )
    assert veg.stage_code == "VEGETATIVE"
    assert veg.stage_name == "Vegetative (V1-VT)"
    assert veg.days_after_planting == 25
    assert veg.calendar_attribution is not None and "Draft" in veg.calendar_attribution

    # Out of range day 200 -> stage is None
    oor = resolve_growth_stage_context(
        db_session, maize, "NG", cycle, planting + timedelta(days=200)
    )
    assert oor.stage_code is None
    assert oor.days_after_planting == 200


def test_nutrient_indicators_filter_and_disclaimers() -> None:
    all_maize = list_nutrient_indicators(crop_code="maize")
    assert len(all_maize) >= 4
    assert all("NOT a confirmed diagnosis" in m.indicator.disclaimer for m in all_maize)

    matched = list_nutrient_indicators(
        crop_code="maize",
        symptom_text="V-shaped yellow chlorosis on older lower leaves",
    )
    assert len(matched) >= 1
    assert matched[0].indicator.indicator_code == "NITROGEN_DEFICIENCY_CANDIDATE"
    assert "yellow" in matched[0].matched_keywords
    assert "v-shaped" in matched[0].matched_keywords

    unknown_crop = list_nutrient_indicators(crop_code="nonexistent")
    assert unknown_crop == []


def test_recommendation_safety_guardrail() -> None:
    # Banned WHO Class Ia/Ib chemicals blocked ALWAYS, even for EXPERT_AUTHORED.
    for chemical in ("paraquat", "carbofuran", "monocrotophos"):
        res = validate_recommendation_safety(
            "Field Spray Note",
            f"Apply {chemical} to control weeds.",
            source_type="EXPERT_AUTHORED",
        )
        assert res.passed is False
        assert f"BANNED_HAZARDOUS_SUBSTANCE:{chemical}" in res.violations

    # Unverified numeric dosage rates blocked for automated / KB sources.
    for body in (
        "Mix fungicide at 50 ml/L and apply to leaves.",
        "Spray herbicide at 2 kg per hectare.",
        "Apply 500 ppm insecticide solution twice weekly.",
    ):
        res = validate_recommendation_safety("Draft Advice", body, source_type="RULE_ENGINE")
        assert res.passed is False
        assert "UNVERIFIED_CHEMICAL_DOSAGE" in res.violations

    # Safe IPM & sanitation guidance passes.
    safe = validate_recommendation_safety(
        "IPM Maize Scouting",
        "Walk a W-pattern transect inspecting 20 plants and remove infected debris.",
        source_type="RULE_ENGINE",
    )
    assert safe.passed is True
    assert safe.violations == []


def test_localized_guidance_drafts_and_disclaimers() -> None:
    for locale in ("en", "ha", "yo", "ig", "fr"):
        draft = generate_guidance_draft(
            crop_code="maize",
            condition_code="POSSIBLE_LEAF_BLIGHT",
            severity_level="HIGH",
            assessment_status="POSSIBLE_SYMPTOM",
            nutrient_deficiency_flag=True,
            language_code=locale,
        )
        assert draft.rule_version == PLANTHEALTH_RULE_VERSION
        assert draft.language_code == locale
        assert draft.requires_expert_review is True
        assert draft.safety_checked is True
        assert "soil or leaf-tissue testing" in draft.body.lower()
        assert "do not apply chemical pesticides" in draft.body.lower()
        if locale != "en":
            assert "NARS" in draft.body

    confirmed = generate_guidance_draft(
        crop_code="rice",
        condition_code="RICE_BLAST",
        severity_level="MODERATE",
        assessment_status="EXPERT_CONFIRMED",
        nutrient_deficiency_flag=False,
        language_code="en",
    )
    assert confirmed.requires_expert_review is False

    assert "NOT a confirmed diagnosis" in get_clinical_disclaimer("POSSIBLE_SYMPTOM")
    assert "Confirmed by an authorized agronomist" in get_clinical_disclaimer("EXPERT_CONFIRMED")
    assert "rejected after expert review" in get_clinical_disclaimer("REJECTED")
