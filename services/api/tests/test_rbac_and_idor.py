"""Security tests for backend RBAC, MFA gating, privilege escalation, IDOR, and grants."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pyotp
from app.db.seed import seed_reference_data
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _create_user_and_login(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SafePass1234", "full_name": email.split("@")[0]},
    )
    assert reg.status_code == 201, reg.text
    user_id = str(reg.json()["id"])
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "SafePass1234"})
    assert login.status_code == 200, login.text
    return user_id, {"Authorization": f"Bearer {login.json()['access_token']}"}


def _enable_mfa(client: TestClient, headers: dict[str, str]) -> dict[str, str]:
    setup = client.post("/api/v1/auth/mfa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    verified = client.post(
        "/api/v1/auth/mfa/verify",
        headers=headers,
        json={"totp_code": pyotp.TOTP(secret).now()},
    )
    assert verified.status_code == 200
    return {"Authorization": f"Bearer {verified.json()['access_token']}"}


def test_cross_tenant_idor_returns_404_and_mfa_gate_enforced(
    test_client: TestClient, db_session: Session
) -> None:
    seed_reference_data(db_session)

    _a_id, a_headers_no_mfa = _create_user_and_login(test_client, "admin-a@example.com")
    b_id, b_headers_no_mfa = _create_user_and_login(test_client, "admin-b@example.com")
    farmer_id, farmer_headers = _create_user_and_login(test_client, "farmer-a@example.com")

    org_a = test_client.post(
        "/api/v1/organizations/",
        headers=a_headers_no_mfa,
        json={"name": "Coop Alpha", "slug": "coop-alpha", "country_code": "NG"},
    )
    assert org_a.status_code == 201
    org_a_id = org_a.json()["id"]

    org_b = test_client.post(
        "/api/v1/organizations/",
        headers=b_headers_no_mfa,
        json={"name": "Coop Beta", "slug": "coop-beta", "country_code": "GH"},
    )
    assert org_b.status_code == 201
    org_b_id = org_b.json()["id"]

    # Privileged admin write without MFA must return 403 MFA_REQUIRED
    no_mfa_patch = test_client.patch(
        f"/api/v1/organizations/{org_a_id}",
        headers=a_headers_no_mfa,
        json={"name": "Coop Alpha Renamed"},
    )
    assert no_mfa_patch.status_code == 403
    assert "MFA_REQUIRED" in no_mfa_patch.json()["error"]["message"]

    # Enable MFA for both admins
    a_headers = _enable_mfa(test_client, a_headers_no_mfa)
    b_headers = _enable_mfa(test_client, b_headers_no_mfa)

    # Admin A can now update Org A and invite farmer A
    ok_patch = test_client.patch(
        f"/api/v1/organizations/{org_a_id}",
        headers=a_headers,
        json={"name": "Coop Alpha Updated"},
    )
    assert ok_patch.status_code == 200

    # Privilege escalation blocked: ORG_ADMIN cannot assign GLOBAL_ADMIN or COUNTRY_ADMIN
    for restricted in ("GLOBAL_ADMIN", "COUNTRY_ADMIN"):
        esc = test_client.post(
            f"/api/v1/organizations/{org_a_id}/invitations",
            headers=a_headers,
            json={"email": "farmer-a@example.com", "role": restricted},
        )
        assert esc.status_code == 403

    invite = test_client.post(
        f"/api/v1/organizations/{org_a_id}/invitations",
        headers=a_headers,
        json={"email": "farmer-a@example.com", "role": "FARMER"},
    )
    assert invite.status_code == 201
    farmer_membership_id = invite.json()["id"]

    # FARMER inside Org A gets 403 on admin endpoints (not 404 since they belong to Org A)
    assert (
        test_client.get(
            f"/api/v1/organizations/{org_a_id}/audit-logs", headers=farmer_headers
        ).status_code
        == 403
    )
    assert (
        test_client.patch(
            f"/api/v1/organizations/{org_a_id}",
            headers=farmer_headers,
            json={"name": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        test_client.get(f"/api/v1/users/{b_id}", headers=farmer_headers).status_code == 404
    )

    # Admin A probing Org B resources MUST receive 404 every time (IDOR defense)
    assert (
        test_client.get(f"/api/v1/organizations/{org_b_id}", headers=a_headers).status_code == 404
    )
    assert (
        test_client.patch(
            f"/api/v1/organizations/{org_b_id}",
            headers=a_headers,
            json={"name": "Cross Tenant"},
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/organizations/{org_b_id}/memberships", headers=a_headers
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            f"/api/v1/organizations/{org_b_id}/audit-logs", headers=a_headers
        ).status_code
        == 404
    )
    assert test_client.get(f"/api/v1/users/{b_id}", headers=a_headers).status_code == 404
    # Admin A CAN read farmer A who shares Org A
    assert test_client.get(f"/api/v1/users/{farmer_id}", headers=a_headers).status_code == 200

    # Admin B cannot modify Org A's membership using Org B's URL path
    cross_mem = test_client.patch(
        f"/api/v1/organizations/{org_b_id}/memberships/{farmer_membership_id}",
        headers=b_headers,
        json={"status": "REVOKED"},
    )
    assert cross_mem.status_code == 404

    # Data access grant lifecycle + cross-tenant revoke check
    future = (datetime.now(UTC) + timedelta(days=30)).isoformat()
    grant = test_client.post(
        f"/api/v1/organizations/{org_a_id}/data-access-grants",
        headers=a_headers,
        json={
            "grantee_org_id": org_b_id,
            "scope": "AGGREGATED_ONLY",
            "purpose": "Seasonal regional surveillance collaboration",
            "expires_at": future,
        },
    )
    assert grant.status_code == 201
    grant_id = grant.json()["id"]

    # Org B (grantee) sees the grant in its list, but cannot revoke Org A's grant
    list_b = test_client.get(
        f"/api/v1/organizations/{org_b_id}/data-access-grants", headers=b_headers
    )
    assert list_b.status_code == 200
    assert any(g["id"] == grant_id for g in list_b.json())
    assert (
        test_client.post(
            f"/api/v1/organizations/{org_b_id}/data-access-grants/{grant_id}/revoke",
            headers=b_headers,
        ).status_code
        == 404
    )

    revoked = test_client.post(
        f"/api/v1/organizations/{org_a_id}/data-access-grants/{grant_id}/revoke",
        headers=a_headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked_at"] is not None

    # Audit logs recorded for Org A
    logs = test_client.get(f"/api/v1/organizations/{org_a_id}/audit-logs", headers=a_headers)
    assert logs.status_code == 200
    actions = {item["action"] for item in logs.json()["data"]}
    assert {
        "organizations.create",
        "organizations.update",
        "memberships.create",
        "data_access_grants.create",
        "data_access_grants.revoke",
    }.issubset(actions)
