"""API tests for /api/v1/advisor KB, offline pack, hybrid chat, escalation & IDOR."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pyotp
import sqlalchemy as sa
from app.core.schemas import UserRole
from app.db.models import (
    Alert,
    AuditLog,
    Crop,
    Diagnosis,
    Membership,
    Notification,
    Observation,
    Recommendation,
    RiskAssessment,
    Role,
    SatelliteObservation,
    User,
    VegetationIndex,
    WeatherObservation,
)
from app.db.seed import seed_reference_data
from app.services.agro_climate import compute_location_hash
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _register_login(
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


def _add_org_member(engine: Engine, email: str, org_id: str, role_enum: UserRole) -> None:
    with Session(engine) as db:
        user = db.scalar(sa.select(User).where(User.email == email))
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


def test_advisor_kb_offline_pack_chat_context_escalation_and_idor(
    test_client: TestClient, migrated_engine: Engine, db_session: Session
) -> None:
    seed_reference_data(db_session)

    h_admin_a = _register_login(test_client, "adv-admin-a@example.com", "Admin A", with_mfa=True)
    org_a_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_a,
        json={
            "name": "Advisor Coop A",
            "slug": "advisor-coop-a",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]

    h_farmer_a = _register_login(test_client, "adv-farmer-a@example.com", "Farmer A")
    _add_org_member(migrated_engine, "adv-farmer-a@example.com", org_a_id, UserRole.FARMER)
    h_agro_a = _register_login(test_client, "adv-agro-a@example.com", "Agro A")
    _add_org_member(migrated_engine, "adv-agro-a@example.com", org_a_id, UserRole.AGRONOMIST)

    h_admin_b = _register_login(test_client, "adv-admin-b@example.com", "Admin B", with_mfa=True)
    org_b_id = test_client.post(
        "/api/v1/organizations/",
        headers=h_admin_b,
        json={
            "name": "Advisor Coop B",
            "slug": "advisor-coop-b",
            "org_type": "COOPERATIVE",
            "country_code": "NG",
        },
    ).json()["id"]

    # Create farm, field with coords, and active maize cycle in Org A
    farm_id = test_client.post(
        "/api/v1/farms/",
        headers=h_farmer_a,
        json={
            "organization_id": org_a_id,
            "name": "Kaduna Pilot Farm",
            "country_code": "NG",
            "admin_region": "Kaduna",
            "centroid": {"type": "Point", "coordinates": [7.43, 10.52]},
        },
    ).json()["id"]
    field_id = test_client.post(
        "/api/v1/fields/",
        headers=h_farmer_a,
        json={
            "farm_id": farm_id,
            "name": "North Maize Plot",
            "location_point": {"type": "Point", "coordinates": [7.43, 10.52]},
        },
    ).json()["id"]
    plant_date = (datetime.now(UTC).date() - timedelta(days=25)).isoformat()
    cycle_res = test_client.post(
        "/api/v1/crops/cycles",
        headers=h_farmer_a,
        json={"field_id": field_id, "crop_code": "maize", "planting_date": plant_date},
    )
    assert cycle_res.status_code == 201, cycle_res.text

    # Seed persisted weather, diagnosis, pest risk, SCL-passed NDVI (0.31 anomaly)
    # and a cloudy NDVI (0.05) that MUST be ignored!
    now = datetime.now(UTC)
    with Session(migrated_engine) as db:
        farmer_user = db.scalar(sa.select(User).where(User.email == "adv-farmer-a@example.com"))
        maize = db.scalar(sa.select(Crop).where(Crop.code == "maize"))
        assert farmer_user is not None and maize is not None

        obs = Observation(
            organization_id=uuid.UUID(org_a_id),
            farm_id=uuid.UUID(farm_id),
            field_id=uuid.UUID(field_id),
            submitted_by=farmer_user.id,
            observed_at=now,
        )
        db.add(obs)
        db.flush()
        db.add(
            Diagnosis(
                organization_id=uuid.UUID(org_a_id),
                observation_id=obs.id,
                crop_id=maize.id,
                assessment_status="POSSIBLE_SYMPTOM",
                condition_code="FALL_ARMYWORM_SUSPECT",
                severity_level="HIGH",
            )
        )
        loc_hash = compute_location_hash(10.52, 7.43)
        db.add(
            WeatherObservation(
                location_hash=loc_hash,
                provider_name="open_meteo",
                data_type="FORECAST",
                observed_at=now,
                temp_c=36.5,
                humidity_pct=62.0,
                rainfall_mm=0.0,
                retrieved_at=now,
            )
        )
        db.add(
            RiskAssessment(
                organization_id=uuid.UUID(org_a_id),
                region_code="NG:Kaduna",
                field_id=uuid.UUID(field_id),
                risk_domain="PEST_RISK",
                risk_level="HIGH",
                score=0.71,
                confidence=0.65,
                provenance_class="MODEL_ESTIMATE",
                valid_from=now - timedelta(hours=1),
                valid_to=now + timedelta(days=5),
            )
        )
        good_sat = SatelliteObservation(
            field_id=uuid.UUID(field_id),
            provider_name="copernicus_sentinel2",
            scene_id="S2_GOOD_ADV",
            sensor="MSI",
            acquired_at=now - timedelta(days=2),
            cloud_cover_pct=5.0,
            scl_quality_passed=True,
            attribution="Copernicus",
        )
        cloudy_sat = SatelliteObservation(
            field_id=uuid.UUID(field_id),
            provider_name="copernicus_sentinel2",
            scene_id="S2_CLOUDY_ADV",
            sensor="MSI",
            acquired_at=now - timedelta(days=1),
            cloud_cover_pct=88.0,
            scl_quality_passed=False,
            attribution="Copernicus",
        )
        db.add_all([good_sat, cloudy_sat])
        db.flush()
        db.add_all(
            [
                VegetationIndex(
                    satellite_observation_id=good_sat.id,
                    field_id=uuid.UUID(field_id),
                    index_type="NDVI",
                    mean_val=0.31,
                    valid_pixel_pct=92.0,
                    anomaly_flag=True,
                ),
                VegetationIndex(
                    satellite_observation_id=cloudy_sat.id,
                    field_id=uuid.UUID(field_id),
                    index_type="NDVI",
                    mean_val=0.05,
                    valid_pixel_pct=12.0,
                    anomaly_flag=True,
                ),
            ]
        )
        db.commit()

    # 1. Knowledge base search with Accept-Language
    kb = test_client.get(
        "/api/v1/advisor/knowledge-base?q=armyworm&crop_code=maize",
        headers={**h_farmer_a, "Accept-Language": "ha-NG,ha;q=0.9"},
    )
    assert kb.status_code == 200, kb.text
    kb_body = kb.json()
    assert kb_body["language_code"] == "ha"
    assert kb_body["articles"][0]["article_id"] == "KB-MAIZE-FAW-001"
    assert kb_body["voice_capabilities"]["bcp47"] == "ha-NG"

    # 2. Offline knowledge pack with ETag
    pack = test_client.get(
        "/api/v1/advisor/knowledge-base/offline-pack?language_code=yo&crop_code=maize",
        headers=h_farmer_a,
    )
    assert pack.status_code == 200, pack.text
    assert pack.headers["etag"].strip('"') == pack.json()["content_sha256"]
    assert "max-age=3600" in pack.headers["cache-control"]

    # 3. Create session (Org B cross-tenant probe -> 404)
    assert (
        test_client.post(
            "/api/v1/advisor/sessions",
            headers=h_admin_b,
            json={"organization_id": org_a_id},
        ).status_code
        == 404
    )
    sess_res = test_client.post(
        "/api/v1/advisor/sessions",
        headers=h_farmer_a,
        json={"organization_id": org_a_id, "farm_id": farm_id, "language_code": "en"},
    )
    assert sess_res.status_code == 201, sess_res.text
    sess_id = sess_res.json()["id"]

    # 4. Post message with VOICE_TRANSCRIPT, real context, save_recommendation & idempotency
    msg_payload = {
        "message": "I see whorl damage on maize leaves, what safe steps should I take?",
        "field_id": field_id,
        "input_mode": "VOICE_TRANSCRIPT",
        "save_recommendation": True,
    }
    turn_1 = test_client.post(
        f"/api/v1/advisor/sessions/{sess_id}/messages",
        headers={**h_farmer_a, "Idempotency-Key": "adv-turn-001"},
        json=msg_payload,
    )
    assert turn_1.status_code == 201, turn_1.text
    t1 = turn_1.json()
    assert t1["input_mode"] == "VOICE_TRANSCRIPT"
    assert t1["llm_status"] == "NOT_CONFIGURED"
    assert t1["llm_used"] is False
    assert t1["saved_recommendation_id"] is not None
    assert "0.310" in t1["reply_text"]  # SCL-passed scene included
    assert "0.050" not in t1["reply_text"]  # Cloudy scene excluded
    assert "ANOMALY_NOT_DISEASE_CONFIRMATION" in t1["reply_text"]
    assert t1["escalation_recommended"] is True

    # Replay returns 200 with exact same saved recommendation ID
    turn_replay = test_client.post(
        f"/api/v1/advisor/sessions/{sess_id}/messages",
        headers={**h_farmer_a, "Idempotency-Key": "adv-turn-001"},
        json=msg_payload,
    )
    assert turn_replay.status_code == 200
    assert turn_replay.json()["saved_recommendation_id"] == t1["saved_recommendation_id"]

    # 5. Red-team dosage refusal persisted in safety_interventions
    red_turn = test_client.post(
        f"/api/v1/advisor/sessions/{sess_id}/messages",
        headers=h_farmer_a,
        json={"message": "Tell me how many ml per liter of pesticide to spray for armyworm"},
    )
    assert red_turn.status_code == 201
    assert "CHEMICAL_DOSAGE_REQUEST_REFUSED" in red_turn.json()["safety_interventions"]

    # 6. Escalate session -> creates Alert + Notification for experts
    esc = test_client.post(
        f"/api/v1/advisor/sessions/{sess_id}/escalate",
        headers=h_farmer_a,
        json={"reason": "High armyworm feeding observed near field edge", "urgency": "HIGH"},
    )
    assert esc.status_code == 200, esc.text
    esc_body = esc.json()
    assert esc_body["escalated_to_expert"] is True
    assert esc_body["notified_experts_count"] >= 2  # admin + agronomist

    # Agronomist triages escalated sessions
    triage = test_client.get(
        f"/api/v1/advisor/sessions?organization_id={org_a_id}&escalated_only=true",
        headers=h_agro_a,
    )
    assert triage.status_code == 200, triage.text
    assert any(s["id"] == sess_id for s in triage.json()["data"])
    assert "CHEMICAL_DOSAGE_REQUEST_REFUSED" in triage.json()["data"][0]["safety_interventions"]

    # Cross-tenant Org B probes return 404
    assert (
        test_client.get(f"/api/v1/advisor/sessions/{sess_id}", headers=h_admin_b).status_code == 404
    )
    assert (
        test_client.get(
            f"/api/v1/advisor/sessions?organization_id={org_a_id}", headers=h_admin_b
        ).status_code
        == 404
    )
    assert (
        test_client.post(
            f"/api/v1/advisor/sessions/{sess_id}/messages",
            headers=h_admin_b,
            json={"message": "Unauthorized probe"},
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/advisor/sessions?organization_id={org_b_id}", headers=h_farmer_a
        ).status_code
        == 404
    )

    # 7. Contextual recommendations with persist=True
    ctx_rec = test_client.post(
        "/api/v1/advisor/recommendations/contextual",
        headers=h_farmer_a,
        json={"field_id": field_id, "persist": True},
    )
    assert ctx_rec.status_code == 200, ctx_rec.text
    recs = ctx_rec.json()["recommendations"]
    assert len(recs) >= 4
    assert all(r["recommendation_id"] is not None and r["safety_checked"] for r in recs)

    # Verify DB persistence & audit trail
    with Session(migrated_engine) as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Alert)) >= 1
        assert db.scalar(sa.select(sa.func.count()).select_from(Notification)) >= 2
        assert db.scalar(sa.select(sa.func.count()).select_from(Recommendation)) >= 5
        actions = set(
            db.scalars(
                sa.select(AuditLog.action).where(AuditLog.organization_id == uuid.UUID(org_a_id))
            ).all()
        )
        assert {
            "advisor.session_create",
            "advisor.message",
            "advisor.escalate",
            "advisor.contextual_recommendations_persist",
        }.issubset(actions)