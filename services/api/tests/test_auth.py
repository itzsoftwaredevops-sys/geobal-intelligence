"""Tests for registration, Argon2id, JWT, refresh reuse detection, reset, MFA, and rate limits."""

from __future__ import annotations

import pyotp
import sqlalchemy as sa
from app.core.security import hash_token
from app.db.models import AuditLog, User
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _register_and_login(
    client: TestClient,
    email: str,
    password: str = "SafePass1234",  # noqa: S107
    preferred_language: str = "en",
) -> dict[str, object]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": "Test Farmer",
            "preferred_language": preferred_language,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return dict(login.json())


def test_register_uses_argon2id_and_rejects_duplicate(
    test_client: TestClient, db_session: Session
) -> None:
    res = test_client.post(
        "/api/v1/auth/register",
        json={
            "email": "Grower@Example.com",
            "password": "StrongPassword99",
            "preferred_language": "ha",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == "grower@example.com"
    assert "password_hash" not in body

    user = db_session.scalar(sa.select(User).where(User.email == "grower@example.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")

    dup = test_client.post(
        "/api/v1/auth/register",
        json={"email": "grower@example.com", "password": "StrongPassword99"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"


def test_login_refresh_rotation_and_reuse_attack_revokes_all(
    test_client: TestClient, db_session: Session
) -> None:
    tokens = _register_and_login(test_client, "rotate@example.com")
    refresh_1 = str(tokens["refresh_token"])
    access_1 = str(tokens["access_token"])

    # Normal rotation issues a new refresh token
    ref = test_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert ref.status_code == 200
    refresh_2 = ref.json()["refresh_token"]
    access_2 = ref.json()["access_token"]
    assert refresh_2 != refresh_1

    # Reusing already-rotated refresh_1 triggers reuse defense and revokes ALL sessions
    reuse = test_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert reuse.status_code == 401
    assert "reuse" in reuse.json()["error"]["message"].lower()

    # Subsequent use of refresh_2 and access_2 must now fail
    assert (
        test_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2}).status_code
        == 401
    )
    assert (
        test_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access_1}"}
        ).status_code
        == 401
    )
    assert (
        test_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {access_2}"}
        ).status_code
        == 401
    )

    reuse_audit = db_session.scalar(
        sa.select(AuditLog).where(AuditLog.action == "auth.refresh_reuse_detected")
    )
    assert reuse_audit is not None


def test_mfa_setup_verify_and_login_enforcement(test_client: TestClient) -> None:
    tokens = _register_and_login(test_client, "admin-mfa@example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert tokens["mfa_verified"] is False

    setup = test_client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["provisioning_uri"].startswith("otpauth://totp/")

    bad = test_client.post("/api/v1/auth/mfa/verify", headers=headers, json={"totp_code": "000000"})
    assert bad.status_code == 401

    totp_code = pyotp.TOTP(secret).now()
    verified = test_client.post(
        "/api/v1/auth/mfa/verify", headers=headers, json={"totp_code": totp_code}
    )
    assert verified.status_code == 200
    assert verified.json()["mfa_verified"] is True

    # Subsequent login requires TOTP code
    no_code = test_client.post(
        "/api/v1/auth/login",
        json={"email": "admin-mfa@example.com", "password": "SafePass1234"},
    )
    assert no_code.status_code == 401
    assert "MFA_CODE_REQUIRED" in no_code.json()["error"]["message"]

    with_code = test_client.post(
        "/api/v1/auth/login",
        json={
            "email": "admin-mfa@example.com",
            "password": "SafePass1234",
            "totp_code": pyotp.TOTP(secret).now(),
        },
    )
    assert with_code.status_code == 200
    assert with_code.json()["mfa_verified"] is True


def test_password_reset_non_enumerating_and_revokes_sessions(
    test_client: TestClient, db_session: Session
) -> None:
    tokens = _register_and_login(test_client, "reset@example.com")
    old_access = str(tokens["access_token"])

    r_existing = test_client.post(
        "/api/v1/auth/password-reset", json={"email": "reset@example.com"}
    )
    r_missing = test_client.post(
        "/api/v1/auth/password-reset", json={"email": "missing@example.com"}
    )
    assert r_existing.status_code == 202
    assert r_missing.status_code == 202
    assert r_existing.json() == r_missing.json()

    # Simulate email delivery by storing a known reset token digest in cache for reset@example.com
    user = db_session.scalar(sa.select(User).where(User.email == "reset@example.com"))
    assert user is not None
    known_reset = "test-reset-token-1234567890-abcdef"
    test_client.app.state.cache.set(  # type: ignore[attr-defined]
        f"pwreset:{hash_token(known_reset)}", str(user.id), ttl_seconds=600
    )

    confirm = test_client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": known_reset, "new_password": "NewSafePassword42"},
    )
    assert confirm.status_code == 200

    # Old access token's session is revoked; old password rejected; new password accepted
    assert (
        test_client.get(
            "/api/v1/users/me", headers={"Authorization": f"Bearer {old_access}"}
        ).status_code
        == 401
    )
    assert (
        test_client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "SafePass1234"},
        ).status_code
        == 401
    )
    assert (
        test_client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "NewSafePassword42"},
        ).status_code
        == 200
    )


def test_login_rate_limiting_returns_429(test_client: TestClient) -> None:
    last_status = 0
    for _ in range(12):
        res = test_client.post(
            "/api/v1/auth/login",
            json={"email": "brute@example.com", "password": "WrongPassword1"},
        )
        last_status = res.status_code
        if last_status == 429:
            assert "retry-after" in {k.lower() for k in res.headers}
            break
    assert last_status == 429


def test_logout_revokes_session(test_client: TestClient) -> None:
    tokens = _register_and_login(test_client, "logout@example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    out = test_client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert out.status_code == 200
    assert test_client.get("/api/v1/users/me", headers=headers).status_code == 401
