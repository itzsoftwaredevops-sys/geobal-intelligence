"""Tests for self-service profile, privacy export, PII erasure, and cross-tenant user lookup."""

from __future__ import annotations

import sqlalchemy as sa
from app.db.models import User
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _make_user(
    client: TestClient, email: str, password: str = "SafePass1234"  # noqa: S107
) -> dict[str, object]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": "Ada Grower"},
    )
    assert reg.status_code == 201
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return dict(login.json())


def test_profile_update_export_and_erasure(test_client: TestClient, db_session: Session) -> None:
    tokens = _make_user(test_client, "privacy@example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    user_id = str(dict(tokens["user"])["id"])  # type: ignore[arg-type]

    me = test_client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "privacy@example.com"

    upd = test_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"full_name": "Ada Updated", "preferred_language": "yo"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Ada Updated"
    assert upd.json()["preferred_language"] == "yo"

    bad_locale = test_client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"preferred_language": "zz"},
    )
    assert bad_locale.status_code == 422

    export = test_client.get("/api/v1/users/me/export", headers=headers)
    assert export.status_code == 200
    export_text = export.text
    assert "password_hash" not in export_text
    assert "mfa_secret" not in export_text
    assert export.json()["user"]["full_name"] == "Ada Updated"

    erased = test_client.delete("/api/v1/users/me", headers=headers)
    assert erased.status_code == 200

    # Session revoked and PII anonymized
    assert test_client.get("/api/v1/users/me", headers=headers).status_code == 401
    row = db_session.scalar(sa.select(User).where(User.id == user_id))
    assert row is not None
    assert row.status == "ERASED"
    assert row.full_name == ""
    assert row.email.endswith("@anonymized.invalid")
