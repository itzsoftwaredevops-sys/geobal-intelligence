"""API tests for /api/v1/diagnoses & /api/v1/plant-health RBAC, review queue, safety & IDOR."""

from __future__ import annotations

from datetime import date, timedelta

import pyotp
import sqlalchemy as sa
from app.core.schemas import UserRole
from app.db.models import AuditLog, Membership, Role, User
from app.db.seed import seed_reference_data
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _register_and_login(
    client: TestClient, email: str, name: str, *, with_mfa: bool = False
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        assert ver.status_code == 200, ver.text
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    return headers


def _add_org_member(
    engine: Engine, user_email: str, org_id: str, role_enum: UserRole
) -> None:
    import uuid

    with Session(engine) as db:
        user = db.scalar(sa.select(User).where(User.email == user_email))
        role = db.scalar(sa.select(Role).where(Role.name == role_enum.value))
        assert user is not None and role is not None
        db.add(
            Membership(
                user_id=user.id,
                organization_id=uuid.UUID(org_id),
                role_id=role.id,
                status="ACTIVE",
            )
        )
        db.commit()


def test_plant_health_end_to_end_rbac_queue_safety_and_idor(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)

    # Org A setup: admin, farmer, extension officer, agronomist.
    h_admin_a = _register_and_login(
        test_client, "ph-admin-a@example.com", "Admin A", with_mfa=True
    )
    org_a = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_a,
        json={
            "name": "Coop A",
            "slug": "coop-a-ph",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    )
    assert org_a.status_code == 201, org_a.text
    org_a_id = org_a.json()["id"]

    h_farmer_a = _register_and_login(test_client, "ph-farmer-a@example.com", "Farmer A")
    _add_org_member(migrated_engine, "ph-farmer-a@example.com", org_a_id, UserRole.FARMER)

    h_ext_a = _register_and_login(test_client, "ph-ext-a@example.com", "Ext Officer A")
    _add_org_member(
        migrated_engine, "ph-ext-a@example.com", org_a_id, UserRole.EXTENSION_OFFICER
    )

    h_agro_a = _register_and_login(test_client, "ph-agro-a@example.com", "Agronomist A")
    _add_org_member(migrated_engine, "ph-agro-a@example.com", org_a_id, UserRole.AGRONOMIST)

    # Org B setup for strict cross-tenant IDOR checks.
    h_admin_b = _register_and_login(
        test_client, "ph-admin-b@example.com", "Admin B", with_mfa=True
    )
    org_b = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_b,
        json={
            "name": "Coop B",
            "slug": "coop-b-ph",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    )
    assert org_b.status_code == 201, org_b.text

    # Farmer A creates farm, field, active maize crop cycle (planted 25 days ago -> VEGETATIVE).
    farm = test_client.post(
        "/api/v1/farms/",
        headers=h_farmer_a,
        json={
            "organization_id": org_a_id,
            "name": "Kaduna East Farm",
            "country_code": "NG",
            "admin_region": "Kaduna",
        },
    )
    assert farm.status_code == 201
    farm_id = farm.json()["id"]

    field = test_client.post(
        "/api/v1/fields/",
        headers=h_farmer_a,
        json={"farm_id": farm_id, "name": "North Maize Plot"},
    )
    assert field.status_code == 201
    field_id = field.json()["id"]

    planting_date = (date.today() - timedelta(days=25)).isoformat()
    cycle = test_client.post(
        "/api/v1/crops/cycles",
        headers=h_farmer_a,
        json={
            "field_id": field_id,
            "crop_code": "maize",
            "planting_date": planting_date,
        },
    )
    assert cycle.status_code == 201
    cycle_id = cycle.json()["id"]

    obs = test_client.post(
        "/api/v1/crop-health/observations",
        headers=h_farmer_a,
        json={
            "field_id": field_id,
            "crop_cycle_id": cycle_id,
            "notes": "Yellow V-shaped chlorosis on older lower leaves",
        },
    )
    assert obs.status_code == 201
    obs_id = obs.json()["id"]

    # Direct EXPERT_CONFIRMED or REJECTED via POST /diagnoses is strictly rejected (400).
    for forbidden_status in ("EXPERT_CONFIRMED", "REJECTED"):
        bad = test_client.post(
            "/api/v1/diagnoses/",
            headers=h_farmer_a,
            json={"observation_id": obs_id, "assessment_status": forbidden_status},
        )
        assert bad.status_code == 400

    # Farmer creates a MODERATE POSSIBLE_SYMPTOM diagnosis with auto draft IPM guidance.
    diag1 = test_client.post(
        "/api/v1/diagnoses/",
        headers=h_farmer_a,
        json={
            "observation_id": obs_id,
            "assessment_status": "POSSIBLE_SYMPTOM",
            "condition_code": "POSSIBLE_LEAF_BLIGHT",
            "severity_level": "MODERATE",
            "nutrient_deficiency_flag": True,
            "generate_draft_guidance": True,
            "language_code": "ha",
        },
    )
    assert diag1.status_code == 201
    d1 = diag1.json()
    d1_id = d1["id"]
    assert d1["is_expert_confirmed"] is False
    assert "NOT a confirmed diagnosis" in d1["clinical_disclaimer"]
    assert d1["growth_stage"]["stage_code"] == "VEGETATIVE"
    assert len(d1["recommendations"]) == 1
    assert d1["recommendations"][0]["requires_expert_review"] is True
    assert d1["recommendations"][0]["safety_checked"] is True
    assert d1["recommendations"][0]["is_approved"] is False
    draft_rec_id = d1["recommendations"][0]["id"]

    # PATCH cannot bypass expert review to mark EXPERT_CONFIRMED.
    patch_bad = test_client.patch(
        f"/api/v1/diagnoses/{d1_id}",
        headers=h_farmer_a,
        json={"assessment_status": "EXPERT_CONFIRMED"},
    )
    assert patch_bad.status_code == 400

    # Create a second CRITICAL diagnosis to verify review-queue severity ordering.
    diag2 = test_client.post(
        "/api/v1/diagnoses/",
        headers=h_farmer_a,
        json={
            "observation_id": obs_id,
            "assessment_status": "AI_SCREENING",
            "condition_code": "SUSPECTED_STEM_BORER",
            "severity_level": "CRITICAL",
            "generate_draft_guidance": False,
        },
    )
    assert diag2.status_code == 201
    d2_id = diag2.json()["id"]

    # RBAC on review queue: Farmer -> 403; Extension Officer -> 200 (CRITICAL before MODERATE).
    assert test_client.get("/api/v1/diagnoses/review-queue", headers=h_farmer_a).status_code == 403
    queue_ext = test_client.get("/api/v1/diagnoses/review-queue", headers=h_ext_a)
    assert queue_ext.status_code == 200
    q_items = queue_ext.json()["data"]
    assert len(q_items) == 2
    assert q_items[0]["id"] == d2_id
    assert q_items[0]["severity_level"] == "CRITICAL"
    assert q_items[1]["id"] == d1_id

    # RBAC on expert review & approval: Farmer, Ext Officer, Org Admin all receive 403.
    review_payload = {
        "decision": "RECLASSIFY",
        "confirmed_condition_code": "NITROGEN_DEFICIENCY",
        "severity_override": "MODERATE",
        "notes": "Consistent lower-leaf V-shaped chlorosis; no fungal lesions.",
    }
    for headers in (h_farmer_a, h_ext_a, h_admin_a):
        assert (
            test_client.post(
                f"/api/v1/diagnoses/{d1_id}/expert-reviews",
                headers=headers,
                json=review_payload,
            ).status_code
            == 403
        )
        assert (
            test_client.post(
                f"/api/v1/plant-health/recommendations/{draft_rec_id}/approve",
                headers=headers,
            ).status_code
            == 403
        )

    # Agronomist submits NEEDS_MORE_DATA -> UNCERTAIN, then RECLASSIFY -> EXPERT_CONFIRMED.
    r1 = test_client.post(
        f"/api/v1/diagnoses/{d1_id}/expert-reviews",
        headers=h_agro_a,
        json={"decision": "NEEDS_MORE_DATA", "notes": "Request closer leaf underside photo."},
    )
    assert r1.status_code == 201
    assert (
        test_client.get(f"/api/v1/diagnoses/{d1_id}", headers=h_agro_a).json()["assessment_status"]
        == "UNCERTAIN"
    )

    r2 = test_client.post(
        f"/api/v1/diagnoses/{d1_id}/expert-reviews",
        headers=h_agro_a,
        json=review_payload,
    )
    assert r2.status_code == 201

    detail = test_client.get(f"/api/v1/diagnoses/{d1_id}", headers=h_agro_a).json()
    assert detail["assessment_status"] == "EXPERT_CONFIRMED"
    assert detail["is_expert_confirmed"] is True
    assert detail["condition_code"] == "NITROGEN_DEFICIENCY"
    assert len(detail["expert_reviews"]) == 2
    assert any(rec["is_approved"] for rec in detail["recommendations"])

    # Once EXPERT_CONFIRMED, direct PATCH is blocked (400).
    assert (
        test_client.patch(
            f"/api/v1/diagnoses/{d1_id}",
            headers=h_agro_a,
            json={"severity_level": "LOW"},
        ).status_code
        == 400
    )

    # Agronomist approves the original draft recommendation.
    approved = test_client.post(
        f"/api/v1/plant-health/recommendations/{draft_rec_id}/approve",
        headers=h_agro_a,
    )
    assert approved.status_code == 200
    assert approved.json()["is_approved"] is True
    assert approved.json()["requires_expert_review"] is False

    # Safety guardrails reject banned chemical & unverified dosage on POST /recommendations.
    banned_rec = test_client.post(
        "/api/v1/plant-health/recommendations",
        headers=h_agro_a,
        json={
            "field_id": field_id,
            "source_type": "EXPERT_AUTHORED",
            "title": "Unsafe chemical note",
            "body": "Apply paraquat across rows immediately.",
        },
    )
    assert banned_rec.status_code == 400

    dosage_rec = test_client.post(
        "/api/v1/plant-health/recommendations",
        headers=h_ext_a,
        json={
            "field_id": field_id,
            "source_type": "KNOWLEDGE_BASE",
            "title": "Automated spray draft",
            "body": "Mix fungicide at 25 ml/L and spray whole field.",
        },
    )
    assert dosage_rec.status_code == 400

    # Extension officer logs a field report; agronomist checks summary & history.
    report = test_client.post(
        "/api/v1/plant-health/field-reports",
        headers=h_ext_a,
        json={
            "field_id": field_id,
            "report_type": "SCOUTING",
            "summary": "Confirmed lower-leaf yellowing concentrated near sandy edge.",
            "structured_findings": {"affected_pct": 18},
        },
    )
    assert report.status_code == 201

    summary = test_client.get(f"/api/v1/plant-health/fields/{field_id}/summary", headers=h_agro_a)
    assert summary.status_code == 200
    s_body = summary.json()
    assert s_body["total_diagnoses"] == 2
    assert s_body["unconfirmed_count"] == 1
    assert s_body["expert_confirmed_count"] == 1
    assert s_body["nutrient_deficiency_flagged_count"] == 1
    assert s_body["recent_field_reports_count"] == 1
    assert s_body["severity_breakdown"]["CRITICAL"] == 1
    assert s_body["severity_breakdown"]["MODERATE"] == 1
    assert s_body["active_growth_stage"]["stage_code"] == "VEGETATIVE"

    history = test_client.get(f"/api/v1/plant-health/fields/{field_id}/history", headers=h_farmer_a)
    assert history.status_code == 200
    h_entries = history.json()["data"]
    assert len(h_entries) == 3
    assert {e["entry_type"] for e in h_entries} == {"DIAGNOSIS", "FIELD_REPORT"}

    # Nutrient indicators endpoint returns Nitrogen match with non-diagnostic disclaimer.
    nut = test_client.get(
        "/api/v1/plant-health/nutrient-indicators",
        headers=h_farmer_a,
        params={"crop_code": "maize", "symptom_text": "yellow v-shaped lower leaves"},
    )
    assert nut.status_code == 200
    assert nut.json()[0]["indicator_code"] == "NITROGEN_DEFICIENCY_CANDIDATE"
    assert "NOT a confirmed diagnosis" in nut.json()[0]["disclaimer"]

    # Cross-tenant IDOR: Org B Admin receives 404 on every Org A PlantHealth/Diagnosis endpoint.
    assert test_client.get(f"/api/v1/diagnoses/{d1_id}", headers=h_admin_b).status_code == 404
    assert (
        test_client.get(f"/api/v1/diagnoses/{d1_id}/expert-reviews", headers=h_admin_b).status_code
        == 404
    )
    assert (
        test_client.get(
            "/api/v1/diagnoses/review-queue",
            headers=h_admin_b,
            params={"organization_id": org_a_id},
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/plant-health/fields/{field_id}/summary", headers=h_admin_b
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/plant-health/fields/{field_id}/history", headers=h_admin_b
        ).status_code
        == 404
    )
    assert (
        test_client.post(
            "/api/v1/plant-health/field-reports",
            headers=h_admin_b,
            json={"field_id": field_id, "report_type": "SCOUTING", "summary": "IDOR probe"},
        ).status_code
        == 404
    )
    assert (
        test_client.post(
            f"/api/v1/plant-health/recommendations/{draft_rec_id}/approve",
            headers=h_admin_b,
        ).status_code
        == 404
    )

    # Confirm audit log entries recorded for key governance transitions.
    with Session(migrated_engine) as db:
        actions = set(db.scalars(sa.select(AuditLog.action)).all())
        assert "diagnoses.create" in actions
        assert "diagnoses.expert_review" in actions
        assert "recommendations.approve" in actions
        assert "field_reports.create" in actions
