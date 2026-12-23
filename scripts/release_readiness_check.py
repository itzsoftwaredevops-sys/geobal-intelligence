"""Programmatic Phase 15 release-readiness audit (never claims unverified GA readiness)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
API_ROOT = REPO_ROOT / "services" / "api"

REQUIRED_DOCS: tuple[str, ...] = (
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "docs/product/PRD.md",
    "docs/product/SRS.md",
    "docs/product/ROADMAP.md",
    "docs/architecture/SYSTEM_ARCHITECTURE.md",
    "docs/architecture/DATABASE_ARCHITECTURE.md",
    "docs/architecture/API_ARCHITECTURE.md",
    "docs/architecture/GEOSPATIAL_ARCHITECTURE.md",
    "docs/security/SECURITY_ARCHITECTURE.md",
    "docs/security/PRIVACY_POLICY_REQUIREMENTS.md",
    "docs/security/RISK_REGISTER.md",
    "docs/security/PHASE_14_SECURITY_AUDIT.md",
    "docs/research/ML_STRATEGY.md",
    "docs/research/DATASET_DOCUMENTATION.md",
    "docs/research/MODEL_EVALUATION.md",
    "docs/research/FARMER_FIELD_VALIDATION_PROTOCOL.md",
    "docs/research/EXPERT_VALIDATION_CHECKLIST.md",
    "docs/operations/OPERATIONAL_RUNBOOK.md",
    "docs/releases/RELEASE_POLICY.md",
    "docs/releases/PILOT_DEPLOYMENT_PLAN.md",
    "docs/releases/INSTITUTIONAL_DEMO_GUIDE.md",
    "docs/releases/V1_GO_NO_GO_CHECKLIST.md",
    "docs/releases/V0_9_0_RC1_RELEASE_NOTES.md",
    *(f"docs/phases/PHASE_{i}_CLOSURE_REPORT.md" for i in range(16)),
)

REQUIRED_API_DOMAINS: tuple[str, ...] = (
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


def _run_static_security_audit() -> tuple[int, int]:
    spec = importlib.util.spec_from_file_location(
        "geobal_security_audit", REPO_ROOT / "scripts" / "security_audit.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load scripts/security_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    scanned, findings = mod.scan_repository(REPO_ROOT)
    return int(scanned), len(findings)


def main() -> int:
    missing_docs = [doc for doc in REQUIRED_DOCS if not (REPO_ROOT / doc).is_file()]

    sys.path.insert(0, str(API_ROOT))
    sys.path.insert(0, str(REPO_ROOT))
    from app.adapters.cache import InMemoryCacheAdapter
    from app.adapters.queue import InMemoryTaskQueue
    from app.adapters.storage import LocalFilesystemStorageAdapter
    from app.core.config import Settings
    from app.db.session import create_db_engine
    from app.main import create_app

    engine = create_db_engine("sqlite:///:memory:")
    app = create_app(
        settings=Settings(
            geobal_env="development",
            database_url="sqlite:///:memory:",
            storage_backend="local",
            redis_url="memory://readiness",
        ),
        db_engine=engine,
        cache=InMemoryCacheAdapter(),
        storage=LocalFilesystemStorageAdapter(REPO_ROOT / ".local_storage_check"),
        queue=InMemoryTaskQueue(),
    )
    try:
        openapi_paths = set(app.openapi().get("paths", {}).keys())
        missing_domains = [
            dom for dom in REQUIRED_API_DOMAINS if not any(p.startswith(dom) for p in openapi_paths)
        ]
        cropvision_status = app.state.inference_backend.predict(
            b"not-an-image", crop_code="maize"
        ).status
        llm_configured = bool(app.state.advisor_explanation_adapter.is_configured)
    finally:
        engine.dispose()
        tmp_dir = REPO_ROOT / ".local_storage_check"
        if tmp_dir.exists() and not any(tmp_dir.iterdir()):
            tmp_dir.rmdir()

    scanned_files, security_findings = _run_static_security_audit()

    print("=== GEOBAL RELEASE READINESS AUDIT ===")
    print(
        f"[LOCAL_VERIFIED] Required docs present: "
        f"{len(REQUIRED_DOCS) - len(missing_docs)}/{len(REQUIRED_DOCS)}"
    )
    if missing_docs:
        for d in missing_docs:
            print(f"  MISSING_DOC: {d}")
    print(
        f"[LOCAL_VERIFIED] API v1 domains in OpenAPI: "
        f"{len(REQUIRED_API_DOMAINS) - len(missing_domains)}/{len(REQUIRED_API_DOMAINS)}"
    )
    if missing_domains:
        for dom in missing_domains:
            print(f"  MISSING_DOMAIN: {dom}")
    print(f"[LOCAL_VERIFIED] CropVision default honest status: {cropvision_status}")
    print(f"[LOCAL_VERIFIED] AgroAdvisor default LLM configured: {llm_configured}")
    print(
        f"[LOCAL_VERIFIED] Static security scan: "
        f"{scanned_files} files, {security_findings} findings"
    )
    print("[EXTERNAL_OR_OWNER_GATED] Live PostGIS CI green after base.py fix (pending push/CI)")
    print("[EXTERNAL_OR_OWNER_GATED] npm advisories (pnpm >=12.10.0, postcss >=8.5.23) open")
    print("[EXTERNAL_OR_OWNER_GATED] Live PG/PostGIS backup drill, Redis Lua & staging load test")
    print("[EXTERNAL_OR_OWNER_GATED] Real Android/Chrome PWA QA, pilot validation & legal sign-off")
    print("[EXTERNAL_OR_OWNER_GATED] v1.0.0 GA verdict: NO-GO until external gates complete")

    ok = (
        not missing_docs
        and not missing_domains
        and cropvision_status == "NOT_TRAINED"
        and not llm_configured
        and security_findings == 0
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
