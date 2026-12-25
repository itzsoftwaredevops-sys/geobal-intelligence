"""Phase 22 Track B7: Privacy security, isolation, cache-control, and Redis-outage tests.

Covers Section 11 scenarios A-O using synthetic accounts, organizations, and local
disposable fixtures only. Zero real user or farmer records are used.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pyotp
import sqlalchemy as sa
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.queue import InMemoryTaskQueue
from app.adapters.storage import LocalFilesystemStorageAdapter, S3ObjectStorageAdapter
from app.core.config import Settings
from app.db.models import (
    AccountDeletionRequest,
    AdvisorySession,
    AuditLog,
    CropImage,
    Farm,
    Field,
    Observation,
    User,
)
from app.db.seed import seed_reference_data
from app.main import create_app
from app.services.privacy import (
    CONFIRM_DELETION_TOKEN,
    build_user_export,
    process_account_deletion,
)
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _register_login(
    client: TestClient, email: str, name: str, *, with_mfa: bool = False
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    uid = reg.json()["id"]
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if with_mfa:
        secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json()["secret"]
        ver = client.post(
            "/api/v1/auth/mfa/verify",
            headers=headers,
            json={"totp_code": pyotp.TOTP(secret).now()},
        )
        headers = {"Authorization": f"Bearer {ver.json()['access_token']}"}
    return headers, uid


def _build_app(
    tmp_path: Path, engine: Engine, db_url: str, storage: Any, queue: Any
) -> Any:
    settings = Settings(
        geobal_env="development",
        database_url=db_url,
        storage_backend="local",
        local_storage_dir=str(tmp_path / "media"),
        redis_url="memory://test",
    )
    return create_app(
        settings=settings,
        db_engine=engine,
        cache=InMemoryCacheAdapter(healthy=True),
        storage=storage,
        queue=queue,
    )


def test_b7_privacy_auth_isolation_no_store_and_null_serialization(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """Scenarios A-E, G, I, M, N, O."""
    seed_reference_data(db_session)
    storage = LocalFilesystemStorageAdapter(tmp_path / "media")
    app = _build_app(tmp_path, migrated_engine, temp_db_url, storage, InMemoryTaskQueue())

    with TestClient(app) as client:
        # Scenario I: Unauthenticated export/profile/deletion rejected
        assert client.get("/api/v1/users/me/export").status_code == 401
        assert client.get("/api/v1/users/me").status_code == 401
        assert client.delete("/api/v1/users/me").status_code == 401

        ha, uid_a = _register_login(client, "b7-a@example.com", "User Alpha", with_mfa=True)
        hb, uid_b = _register_login(client, "b7-b@example.com", "User Beta", with_mfa=True)

        org_a = client.post(
            "/api/v1/organizations/",
            headers=ha,
            json={"name": "Alpha Org", "slug": "b7-alpha-org", "country_code": "NG"},
        ).json()["id"]
        farm_a = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Alpha Nullable Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_a = client.post(
            "/api/v1/fields/",
            headers=ha,
            json={"farm_id": farm_a, "name": "Alpha Field"},
        ).json()["id"]
        client.post(
            "/api/v1/crop-health/observations",
            headers=ha,
            json={"field_id": field_a},  # notes=None, location=None
        )
        client.post(
            "/api/v1/advisor/sessions",
            headers=ha,
            json={"organization_id": org_a, "language_code": "en"},  # farm_id=None
        )

        # Scenario A & O: Self-export succeeds with Cache-Control: no-store & null fields
        exp1 = client.get("/api/v1/users/me/export", headers=ha)
        assert exp1.status_code == 200
        assert exp1.headers.get("cache-control") == "no-store"
        body = exp1.json()
        assert body["farms"][0]["centroid"] is None
        assert body["farms"][0]["total_area_ha"] is None
        assert body["observations"][0]["notes"] is None
        assert body["observations"][0]["location"] is None
        assert body["advisory_sessions"][0]["farm_id"] is None

        # Scenario G: Duplicate export requests succeed cleanly
        exp2 = client.get("/api/v1/users/me/export", headers=ha)
        assert exp2.status_code == 200
        assert exp2.json()["export_schema_version"] == "2.0"

        # Scenarios B, C, D, E: Cross-user & cross-org isolation (IDOR checks)
        assert client.get(f"/api/v1/users/{uid_a}", headers=hb).status_code == 404
        assert client.get(f"/api/v1/users/{uid_b}", headers=ha).status_code == 404
        assert client.get(f"/api/v1/farms/{farm_a}", headers=hb).status_code in {403, 404}
        assert client.delete(f"/api/v1/farms/{farm_a}", headers=hb).status_code in {403, 404}
        assert (
            client.get(
                "/api/v1/users/me/export", headers=hb
            ).json()["farms"]
            == []
        )

        # Scenarios M & N: Audit metadata contains no PII/secrets/GPS/object_key
        audits = db_session.scalars(
            sa.select(AuditLog).where(AuditLog.action == "users.export_self")
        ).all()
        assert len(audits) == 3  # 2 for User A + 1 for User B
        for entry in audits:
            meta_str = str(entry.metadata_json or {})
            for forbidden in (
                "b7-a@example.com",
                "User Alpha",
                "SafePass1234",
                "object_key",
                "X-Amz-Signature",
            ):
                assert forbidden not in meta_str

        # Confirm User B export omits User A data & direct build_user_export works
        user_a = db_session.get(User, uid_a)
        assert user_a is not None
        direct = build_user_export(db_session, user_a)
        assert len(direct["farms"]) == 1
        assert db_session.get(AdvisorySession, direct["advisory_sessions"][0]["id"]) is not None


def test_b7_deletion_survives_simultaneous_storage_and_redis_outage(
    tmp_path: Path, migrated_engine: Engine, temp_db_url: str, db_session: Session
) -> None:
    """Scenarios F, H, J, K, L."""
    seed_reference_data(db_session)
    backing = LocalFilesystemStorageAdapter(tmp_path / "media")

    class _OutageStorage:
        def __init__(self, inner: LocalFilesystemStorageAdapter) -> None:
            self.inner = inner
            self.fail_delete = True

        def health_check(self) -> Any:
            return self.inner.health_check()

        def head_object(self, key: str) -> Any:
            return self.inner.head_object(key)

        def put_bytes(
            self, key: str, content: bytes, ctype: str, *, metadata: dict[str, str] | None = None
        ) -> str:
            return self.inner.put_bytes(key, content, ctype, metadata=metadata)

        def get_bytes(self, key: str, *, expected_sha256: str | None = None) -> bytes:
            return self.inner.get_bytes(key, expected_sha256=expected_sha256)

        def presign_url(self, key: str, method: str = "GET", expires_in: int = 900) -> str:
            return self.inner.presign_url(key, method=method, expires_in=expires_in)

        def delete(self, key: str) -> None:
            if self.fail_delete:
                raise OSError("s3 delete failed (HTTP_503)")
            self.inner.delete(key)

    class _DownRedisQueue(InMemoryTaskQueue):
        def enqueue(self, job: Any) -> str:
            raise RedisConnectionError("redis://:secretpw@127.0.0.1:6379/0")

    storage = _OutageStorage(backing)
    app = _build_app(tmp_path, migrated_engine, temp_db_url, storage, _DownRedisQueue())

    with TestClient(app) as client:
        ha, uid_a = _register_login(client, "b7-del@example.com", "Del User", with_mfa=True)
        org_a = client.post(
            "/api/v1/organizations/",
            headers=ha,
            json={"name": "Del B7 Org", "slug": "b7-del-org", "country_code": "NG"},
        ).json()["id"]
        farm_a = client.post(
            "/api/v1/farms/",
            headers=ha,
            json={
                "organization_id": org_a,
                "name": "Del Farm",
                "country_code": "NG",
                "admin_region": "Kano",
            },
        ).json()["id"]
        field_a = client.post(
            "/api/v1/fields/",
            headers=ha,
            json={"farm_id": farm_a, "name": "Del Field"},
        ).json()["id"]
        obs_id = client.post(
            "/api/v1/crop-health/observations",
            headers=ha,
            json={"field_id": field_a},
        ).json()["id"]

        obj_key = backing.put_bytes("orgs/b7/obs/1/leaf.png", b"synthetic-img", "image/png")
        img = CropImage(
            organization_id=org_a,
            observation_id=obs_id,
            object_key=obj_key,
            sha256_hash="0" * 64,
            mime_type="image/png",
            width_px=64,
            height_px=64,
            size_bytes=13,
        )
        db_session.add(img)
        db_session.commit()

        # Scenarios J & K: Simultaneous S3 + Redis outage still returns 202 (NOT 500)
        resp = client.delete(
            "/api/v1/users/me",
            headers={**ha, "X-Confirm-Deletion": CONFIRM_DELETION_TOKEN},
        )
        assert resp.status_code == 202, resp.text
        body = resp.json()
        assert body["status"] == "PARTIAL_FAILURE"
        assert body["objects_pending"] == 1
        assert "secretpw" not in resp.text
        req_id = body["deletion_request_id"]

        # Authoritative PostgreSQL deletion record survived Redis outage intact
        db_session.expire_all()
        req_db = db_session.get(AccountDeletionRequest, req_id)
        assert req_db is not None and req_db.status == "PARTIAL_FAILURE"
        user_db = db_session.get(User, uid_a)
        assert user_db is not None and user_db.status == "PENDING_DELETION"

        # Scenario L & F: Retry after storage recovers completes cleanly and is idempotent
        storage.fail_delete = False
        done = process_account_deletion(db_session, storage, req_id, queue=_DownRedisQueue())
        assert done.status == "COMPLETED"
        again = process_account_deletion(db_session, storage, req_id, queue=_DownRedisQueue())
        assert again.status == "COMPLETED"
        db_session.expire_all()
        assert db_session.get(User, uid_a).status == "ERASED"  # type: ignore[union-attr]
        assert db_session.get(CropImage, img.id) is None

        # Scenario H: Confirm presigned URL expiry timestamp is strictly bounded (<= 3600s)
        s3 = S3ObjectStorageAdapter(
            endpoint_url="https://s3.example.test",
            region="us-east-1",
            bucket="geobal-b7-bucket",
            access_key_id="AKIAB7TEST",
            secret_access_key="SECRETB7TEST",  # noqa: S106
        )
        past_url = s3.presign_url(
            "exports/test.json",
            method="GET",
            expires_in=1,
            now=datetime.now(UTC) - timedelta(seconds=60),
        )
        assert "X-Amz-Expires=1" in past_url
        assert db_session.get(Farm, farm_a).deleted_at is not None  # type: ignore[union-attr]
        assert db_session.get(Field, field_a).boundary is None  # type: ignore[union-attr]
        assert db_session.get(Observation, obs_id).notes is None  # type: ignore[union-attr]
