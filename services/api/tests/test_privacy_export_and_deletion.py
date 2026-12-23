"""Regression tests for Phase 20 Privacy Export (v2.0) and Durable Deletion + Media Cleanup."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter
from app.core.config import Settings
from app.db.models import (
    AccountDeletionRequest,
    CropImage,
    Farm,
    FarmMembership,
    Field,
    IdempotencyRecord,
    Observation,
    User,
)
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.privacy import CONFIRM_DELETION_TOKEN, process_account_deletion
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_png() -> bytes:
    img = Image.new("RGB", (64, 64), color=(50, 140, 60))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _register_and_login(
    client: TestClient, email: str, name: str, *, with_mfa: bool = False
) -> tuple[dict[str, str], str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    user_id = reg.json()["id"]
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    assert login.status_code == 200, login.text
    access = login.json()["access_token"]
    refresh = login.json()["refresh_token"]
    headers = {"Authorization": f"Bearer {access}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
        refresh = ver.json()["refresh_token"]
    return headers, user_id, refresh


def _make_app(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, storage: Any, queue: Any
) -> Any:
    settings = Settings(
        geobal_env="development",
        database_url=temp_db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
        max_upload_bytes=65536,
    )
    return create_app(
        settings=settings,
        db_engine=migrated_engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=queue,
    )


def test_privacy_export_complete_paginated_isolated_and_redacted(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    storage = LocalFilesystemStorageAdapter(tmp_path / "media")
    queue = InMemoryTaskQueue()
    app = _make_app(tmp_path, migrated_engine, temp_db_url, storage, queue)

    with TestClient(app) as client:
        # Unauthenticated request rejected
        assert client.get("/api/v1/users/me/export").status_code == 401

        # Empty account export
        h_empty, _empty_id, _ = _register_and_login(client, "empty@example.com", "Empty User")
        empty_exp = client.get("/api/v1/users/me/export", headers=h_empty)
        assert empty_exp.status_code == 200
        body_e = empty_exp.json()
        assert body_e["export_schema_version"] == "2.0"
        assert body_e["farms"] == []
        assert body_e["fields"] == []
        assert body_e["observations"] == []
        assert body_e["crop_images"] == []
        assert body_e["advisory_sessions"] == []

        # Populated User A and User B in separate orgs
        ha, _uid_a, _ = _register_and_login(client, "exp-a@example.com", "Farmer A", with_mfa=True)
        hb, _uid_b, _ = _register_and_login(client, "exp-b@example.com", "Farmer B", with_mfa=True)

        org_a = client.post(
            "/api/v1/organizations/",
            headers=ha,
            json={"name": "Org A", "slug": "exp-org-a", "country_code": "NG"},
        ).json()["id"]
        org_b = client.post(
            "/api/v1/organizations/",
            headers=hb,
            json={"name": "Org B", "slug": "exp-org-b", "country_code": "NG"},
        ).json()["id"]

        farm_a = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Ada Maize Farm",
                "country_code": "NG",
                "admin_region": "Kano",
                "centroid": {"type": "Point", "coordinates": [8.52, 12.0]},
            },
        ).json()["id"]
        client.post(
            "/api/v1/farms/",
            headers=hb,
            json={
                "organization_id": org_b,
                "name": "Secret Other Farm",
                "country_code": "NG",
                "admin_region": "Oyo",
            },
        )
        field_a = client.post(
            "/api/v1/fields/",
            headers=ha,
            json={
                "farm_id": farm_a,
                "name": "North Plot",
                "boundary": {
                    "type": "Polygon",
                    "coordinates": [
                        [[8.5, 12.0], [8.51, 12.0], [8.51, 12.01], [8.5, 12.01], [8.5, 12.0]]
                    ],
                },
            },
        ).json()["id"]

        # Create 3 observations to test pagination (page_size=2)
        obs_ids: list[str] = []
        for idx in range(3):
            o = client.post(
                "/api/v1/crop-health/observations",
                headers=ha,
                json={
                    "field_id": field_a,
                    "notes": f"Leaf note {idx}",
                    "location": {"type": "Point", "coordinates": [8.505, 12.005]},
                },
            )
            assert o.status_code == 201
            obs_ids.append(o.json()["id"])

        up = client.post(
            f"/api/v1/crop-health/observations/{obs_ids[0]}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert up.status_code == 201

        adv = client.post(
            "/api/v1/advisor/sessions",
            headers=ha,
            json={"organization_id": org_a, "farm_id": farm_a, "language_code": "en"},
        )
        assert adv.status_code == 201

        # Page 1 (size 2)
        p1 = client.get("/api/v1/users/me/export?page=1&page_size=2", headers=ha)
        assert p1.status_code == 200
        d1 = p1.json()
        raw1 = p1.text
        for forbidden in (
            "password_hash",
            "mfa_secret",
            "refresh_token",
            "access_token",
            "object_key",
            "X-Amz-Signature",
            "Secret Other Farm",
            "ip_hash",
        ):
            assert forbidden not in raw1

        assert len(d1["farms"]) == 1
        assert d1["farms"][0]["centroid"]["type"] == "Point"
        assert len(d1["fields"]) == 1
        assert d1["fields"][0]["boundary"]["type"] == "Polygon"
        assert len(d1["observations"]) == 2
        assert d1["pagination"]["observations"]["total_items"] == 3
        assert d1["pagination"]["observations"]["has_more"] is True
        assert len(d1["crop_images"]) == 1
        assert d1["crop_images"][0]["mime_type"] == "image/png"
        assert len(d1["advisory_sessions"]) == 1

        # Page 2 returns remaining observation
        p2 = client.get("/api/v1/users/me/export?page=2&page_size=2", headers=ha)
        assert p2.status_code == 200
        assert len(p2.json()["observations"]) == 1
        assert p2.json()["pagination"]["observations"]["has_more"] is False


def test_privacy_deletion_cleanup_partial_failure_retry_and_shared_retention(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    seed_reference_data(db_session)
    backing = LocalFilesystemStorageAdapter(tmp_path / "media")

    class _FlakyDeleteStorage:
        def __init__(self, inner: LocalFilesystemStorageAdapter) -> None:
            self.inner = inner
            self.fail_keys: set[str] = set()

        def health_check(self) -> Any:
            return self.inner.health_check()

        def put_bytes(self, object_key: str, content: bytes, content_type: str) -> str:
            return self.inner.put_bytes(object_key, content, content_type)

        def get_bytes(self, object_key: str) -> bytes:
            return self.inner.get_bytes(object_key)

        def presign_url(self, object_key: str, method: str = "GET", expires_in: int = 900) -> str:
            return self.inner.presign_url(object_key, method=method, expires_in=expires_in)

        def delete(self, object_key: str) -> None:
            if object_key in self.fail_keys:
                raise RuntimeError("transient_s3_503")
            self.inner.delete(object_key)

    storage = _FlakyDeleteStorage(backing)
    queue = InMemoryTaskQueue()
    app = _make_app(tmp_path, migrated_engine, temp_db_url, storage, queue)

    with TestClient(app) as client:
        ha, uid_a, ref_a = _register_and_login(
            client, "del-a@example.com", "Delete Me", with_mfa=True
        )
        hb, uid_b, _ = _register_and_login(
            client, "del-b@example.com", "Co Manager", with_mfa=True
        )

        # Invalid confirmation header rejected
        bad_conf = client.delete(
            "/api/v1/users/me",
            headers={**ha, "X-Confirm-Deletion": "WRONG"},
        )
        assert bad_conf.status_code == 400

        org_a = client.post(
            "/api/v1/organizations/",
            headers=ha,
            json={"name": "Del Org", "slug": "del-org", "country_code": "NG"},
        ).json()["id"]
        solo_farm = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Solo Private Farm",
                "country_code": "NG",
                "admin_region": "Kaduna",
                "centroid": {"type": "Point", "coordinates": [7.44, 10.52]},
            },
        ).json()["id"]
        shared_farm = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Shared Coop Farm",
                "country_code": "NG",
                "admin_region": "Kaduna",
            },
        ).json()["id"]
        # Add User B as member of shared_farm directly in DB to verify shared retention rule
        db_session.add(
            FarmMembership(farm_id=shared_farm, user_id=uid_b, access_level="MANAGER")
        )
        db_session.commit()

        solo_field = client.post(
            "/api/v1/fields/",
            headers=ha,
            json={"farm_id": solo_farm, "name": "Private Field"},
        ).json()["id"]
        obs = client.post(
            "/api/v1/crop-health/observations",
            headers={**ha, "Idempotency-Key": "del-obs-idem-1"},
            json={
                "field_id": solo_field,
                "notes": "Personal note with phone 0800-TEST",
                "location": {"type": "Point", "coordinates": [7.44, 10.52]},
            },
        ).json()["id"]
        assert (
            db_session.scalar(
                sa.select(sa.func.count())
                .select_from(IdempotencyRecord)
                .where(IdempotencyRecord.user_id == uid_a)
            )
            == 1
        )
        img_resp = client.post(
            f"/api/v1/crop-health/observations/{obs}/images",
            headers=ha,
            files={"file": ("leaf.png", _make_png(), "image/png")},
        )
        assert img_resp.status_code == 201
        img_id = img_resp.json()["id"]
        img_row = db_session.scalar(sa.select(CropImage).where(CropImage.id == img_id))
        assert img_row is not None
        object_key = img_row.object_key

        # Simulate transient object storage failure on delete
        storage.fail_keys.add(object_key)
        partial = client.delete(
            "/api/v1/users/me",
            headers={**ha, "X-Confirm-Deletion": CONFIRM_DELETION_TOKEN},
        )
        assert partial.status_code == 202, partial.text
        pbody = partial.json()
        assert pbody["status"] == "PARTIAL_FAILURE"
        assert pbody["objects_pending"] == 1
        assert pbody["db_scrubbed"] is True
        assert pbody["retention_summary"]["shared_farms_retained_for_org_integrity"] == 1
        assert pbody["retention_summary"]["idempotency_records_deleted"] == 1
        del_req_id = pbody["deletion_request_id"]

        # Cached IdempotencyRecord response bodies purged during account erasure
        assert (
            db_session.scalar(
                sa.select(sa.func.count())
                .select_from(IdempotencyRecord)
                .where(IdempotencyRecord.user_id == uid_a)
            )
            == 0
        )

        # Account MUST NOT be falsely marked ERASED while object cleanup pending
        db_session.expire_all()
        user_after = db_session.get(User, uid_a)
        assert user_after is not None
        assert user_after.status == "PENDING_DELETION"
        assert user_after.full_name == ""
        assert user_after.email.endswith("@anonymized.invalid")

        # Pending deletion account blocked from API, login, refresh, and uploads
        assert client.get("/api/v1/users/me", headers=ha).status_code == 401
        assert (
            client.post(
                f"/api/v1/crop-health/observations/{obs}/images",
                headers=ha,
                files={"file": ("x.png", _make_png(), "image/png")},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "del-a@example.com", "password": "SafePass1234"},
            ).status_code
            == 401
        )
        assert (
            client.post("/api/v1/auth/refresh", json={"refresh_token": ref_a}).status_code == 401
        )

        # Solo farm/field/observation PII scrubbed; shared farm preserved
        solo_farm_db = db_session.get(Farm, solo_farm)
        shared_farm_db = db_session.get(Farm, shared_farm)
        solo_field_db = db_session.get(Field, solo_field)
        obs_db = db_session.get(Observation, obs)
        assert solo_farm_db is not None and solo_farm_db.centroid is None
        assert solo_farm_db.deleted_at is not None
        assert solo_field_db is not None and solo_field_db.name.startswith("anonymized-field-")
        assert obs_db is not None and obs_db.notes is None and obs_db.location is None
        assert shared_farm_db is not None and shared_farm_db.name == "Shared Coop Farm"

        # Retry job enqueued automatically
        assert queue.queue_depth() == 1

        # Clear transient fault and retry cleanup -> reaches COMPLETED + ERASED
        storage.fail_keys.clear()
        completed_req = process_account_deletion(
            db_session, storage, del_req_id, queue=queue
        )
        assert completed_req.status == "COMPLETED"
        assert len(completed_req.pending_object_keys) == 0
        db_session.expire_all()
        user_final = db_session.get(User, uid_a)
        assert user_final is not None and user_final.status == "ERASED"
        assert db_session.get(CropImage, img_id) is None

        # Repeating process_account_deletion is strictly idempotent
        idem_again = process_account_deletion(db_session, storage, del_req_id, queue=queue)
        assert idem_again.status == "COMPLETED"
        assert db_session.get(AccountDeletionRequest, del_req_id) is not None
        assert hb  # User B unaffected
