"""Phase 15 release-readiness tests: 18/18 API domains, Phase 15 meta, and demo isolation."""

from __future__ import annotations

from fastapi.testclient import TestClient

EXPECTED_18_DOMAINS = (
    "/api/v1/auth",
    "/api/v1/users",
    "/api/v1/organizations",
    "/api/v1/farms",
    "/api/v1/fields",
    "/api/v1/crops",
    "/api/v1/crop-health",
    "/api/v1/diagnoses",
    "/api/v1/plant-health",
    "/api/v1/climate",
    "/api/v1/geo",
    "/api/v1/pest-risk",
    "/api/v1/crop-growth",
    "/api/v1/advisor",
    "/api/v1/alerts",
    "/api/v1/reports",
    "/api/v1/institutions",
    "/api/v1/ml",
)


def test_all_18_api_domains_registered_and_honest_defaults(test_client: TestClient) -> None:
    meta = test_client.get("/api/v1/meta")
    assert meta.status_code == 200
    body = meta.json()
    assert body["phase"] == "Phase 15 — Pilot & Release Readiness"
    assert body["cropvision_default_status"] == "NOT_TRAINED"

    openapi = test_client.get("/api/v1/openapi.json")
    assert openapi.status_code == 200
    paths = set(openapi.json().get("paths", {}).keys())
    for prefix in EXPECTED_18_DOMAINS:
        assert any(p.startswith(prefix) for p in paths), f"Missing OpenAPI routes for {prefix}"
