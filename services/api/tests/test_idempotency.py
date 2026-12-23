"""Regression tests for Phase 20 server-side Idempotency-Key deduplication."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyotp
import pytest
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.models import Farm, IdempotencyRecord
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_fingerprint,
    fail_idempotency,
)
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _png_bytes(color: tuple[int, int, int] = (40, 140, 50)) -> bytes:
    img = Image.new("RGB", (48, 48), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _setup_user_org(client: TestClient, email: str, slug: str) -> tuple[dict[str, str], str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": slug},
    )
    user_id = reg.json()["id"]
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
    ver = client.post(
        "/api/v1/auth/mfa/verify",
        headers=headers,
        json={"totp_code": pyotp.TOTP(secret).now()},
    )
    headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    org_id = client.post(
        "/api/v1/organizations/",
        headers=headers,
        json={"name": slug, "slug": slug, "country_code": "NG"},
    ).json()["id"]
    return headers, org_id, user_id


def test_idempotency_replay_conflict_isolation_and_image_upload(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
        max_upload_bytes=65536,
    )
    app = create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=LocalFilesystemStorageAdapter(tmp_path / "media"),
        queue=InMemoryTaskQueue(),
    )

    with TestClient(app) as client:
        ha, org_a, _uid_a = _setup_user_org(client, "idem-a@example.com", "idem-org-a")
        hb, org_b, _uid_b = _setup_user_org(client, "idem-b@example.com", "idem-org-b")

        # Invalid Idempotency-Key rejected cleanly
        bad = client.post(
            "/api/v1/farms/",
            headers={**ha, "Idempotency-Key": "bad key with spaces"},
            json={
                "organization_id": org_a,
                "name": "Bad Key Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        )
        assert bad.status_code == 400

        # Farm creation: first -> 201, identical retry -> 200 same ID, different payload -> 409
        farm_payload = {
            "organization_id": org_a,
            "name": "Idem Farm",
            "country_code": "NG",
            "admin_region": "Kano",
        }
        f1 = client.post(
            "/api/v1/farms/",
            headers={**ha, "Idempotency-Key": "k-farm-1"},
            json=farm_payload,
        )
        assert f1.status_code == 201, f1.text
        farm_id = f1.json()["id"]

        f2 = client.post(
            "/api/v1/farms/",
            headers={**ha, "Idempotency-Key": "k-farm-1"},
            json=farm_payload,
        )
        assert f2.status_code == 200
        assert f2.json()["id"] == farm_id

        f_diff = client.post(
            "/api/v1/farms/",
            headers={**ha, "Idempotency-Key": "k-farm-1"},
            json={**farm_payload, "name": "Different Name"},
        )
        assert f_diff.status_code == 409

        # Different user/org can safely reuse same key string
        fb = client.post(
            "/api/v1/farms/",
            headers={**hb, "Idempotency-Key": "k-farm-1"},
            json={
                "organization_id": org_b,
                "name": "Org B Farm",
                "country_code": "NG",
                "admin_region": "Oyo",
            },
        )
        assert fb.status_code == 201
        assert fb.json()["id"] != farm_id

        # Field & Advisory session idempotency
        field_payload = {"farm_id": farm_id, "name": "Plot Alpha"}
        fld1 = client.post(
            "/api/v1/fields/", headers={**ha, "Idempotency-Key": "k-field-1"}, json=field_payload
        )
        fld2 = client.post(
            "/api/v1/fields/", headers={**ha, "Idempotency-Key": "k-field-1"}, json=field_payload
        )
        assert fld1.status_code == 201 and fld2.status_code == 200
        assert fld1.json()["id"] == fld2.json()["id"]
        field_id = fld1.json()["id"]

        adv_payload = {"organization_id": org_a, "farm_id": farm_id, "language_code": "en"}
        s1 = client.post(
            "/api/v1/advisor/sessions",
            headers={**ha, "Idempotency-Key": "k-adv-1"},
            json=adv_payload,
        )
        s2 = client.post(
            "/api/v1/advisor/sessions",
            headers={**ha, "Idempotency-Key": "k-adv-1"},
            json=adv_payload,
        )
        assert s1.status_code == 201 and s2.status_code == 200
        assert s1.json()["id"] == s2.json()["id"]

        # Observation + Image upload idempotency (same bytes replay, diff bytes 409)
        obs = client.post(
            "/api/v1/crop-health/observations",
            headers={**ha, "Idempotency-Key": "k-obs-1"},
            json={"field_id": field_id, "notes": "Rust spots"},
        )
        assert obs.status_code == 201
        obs_id = obs.json()["id"]

        png1 = _png_bytes((40, 140, 50))
        u1 = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers={**ha, "Idempotency-Key": "k-img-1"},
            files={"file": ("a.png", png1, "image/png")},
        )
        u2 = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers={**ha, "Idempotency-Key": "k-img-1"},
            files={"file": ("a.png", png1, "image/png")},
        )
        assert u1.status_code == 201 and u2.status_code == 200
        assert u1.json()["id"] == u2.json()["id"]

        u_diff = client.post(
            f"/api/v1/crop-health/observations/{obs_id}/images",
            headers={**ha, "Idempotency-Key": "k-img-1"},
            files={"file": ("b.png", _png_bytes((200, 10, 10)), "image/png")},
        )
        assert u_diff.status_code == 409

        # Metrics include replay and conflict counters
        metrics_text = client.get("/metrics").text
        assert "geobal_idempotency_replays_total" in metrics_text
        assert "geobal_idempotency_conflicts_total" in metrics_text

        # Only 2 farms exist total (no duplicates created by retries)
        assert db_session.scalar(sa.select(sa.func.count()).select_from(Farm)) == 2


def test_idempotency_in_progress_conflict_expiry_and_failure_cleanup(
    migrated_engine: Engine, db_session: Session
) -> None:
    _ = migrated_engine
    from app.db.models import User

    user = User(email="svc-idem@example.invalid", password_hash="hashed")  # noqa: S106
    db_session.add(user)
    db_session.commit()

    fp = compute_request_fingerprint({"name": "Alpha"})
    # 1. Active IN_PROGRESS record blocks concurrent duplicate with 409
    first = begin_idempotency(
        db_session,
        key="race-key-1",
        user_id=user.id,
        organization_id=None,
        method="POST",
        route_path="/api/v1/farms/",
        fingerprint=fp,
    )
    assert first.record is not None
    db_session.commit()

    with pytest.raises(HTTPException) as exc:
        begin_idempotency(
            db_session,
            key="race-key-1",
            user_id=user.id,
            organization_id=None,
            method="POST",
            route_path="/api/v1/farms/",
            fingerprint=fp,
        )
    assert exc.value.status_code == 409

    # 2. Failed request releases slot so retry is not permanently poisoned
    fail_idempotency(db_session, first.record)
    retry = begin_idempotency(
        db_session,
        key="race-key-1",
        user_id=user.id,
        organization_id=None,
        method="POST",
        route_path="/api/v1/farms/",
        fingerprint=fp,
    )
    assert retry.record is not None
    complete_idempotency(retry.record, status_code=201, response_body={"ok": True})
    db_session.commit()

    # 3. Expired key can be cleanly reused
    rec = db_session.scalar(
        sa.select(IdempotencyRecord).where(IdempotencyRecord.idempotency_key == "race-key-1")
    )
    assert rec is not None
    rec.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()

    after_expiry = begin_idempotency(
        db_session,
        key="race-key-1",
        user_id=user.id,
        organization_id=None,
        method="POST",
        route_path="/api/v1/farms/",
        fingerprint=compute_request_fingerprint({"name": "NewPayloadAfterExpiry"}),
    )
    assert after_expiry.record is not None and not after_expiry.is_replay
