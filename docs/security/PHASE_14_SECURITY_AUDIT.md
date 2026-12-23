# Phase 14 Security Audit Report (OWASP & Dependency Review)

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 14 — Production Hardening (`v0.9.0-rc.1` target)
**Date:** 2026-12-23
**Status:** Static audit clean (`0` findings across 206 files); open npm advisories explicitly disclosed below.

---

## 1. Automated Static Security Scan

Command executed:
```bash
services/api/.venv/Scripts/python.exe scripts/security_audit.py
```
Result: **`SECURITY_AUDIT_SCANNED_FILES=206 FINDINGS=0`** (exit `0`).

Rules checked across `services/`, `ml/`, `scripts/`, `packages/`, and `apps/`:
- Python: `eval(`, `exec(`, `shell=True`, `subprocess.Popen(`, `pickle.load/loads`, `yaml.load(`, hardcoded AWS keys (`AKIA...`), hardcoded RSA private keys.
- TypeScript/JavaScript: `dangerouslySetInnerHTML`, `.innerHTML =`, `eval(`, `new Function(`, hardcoded AWS/RSA keys.

---

## 2. Production Dependency Audit (`pnpm audit --prod`) — Remediated on 2026-12-23

> **Remediation Update (2026-12-23):** Both production/toolchain advisories below (`SEC-P14-01` and `SEC-P1-01`) were **remediated and verified**. `pnpm audit --prod` now reports **`No known vulnerabilities found`** (exit `0`). See [DEPENDENCY_SECURITY_REMEDIATION_REPORT.md](DEPENDENCY_SECURITY_REMEDIATION_REPORT.md) for exact commands, lockfile diffs, and regression evidence.
>
> **Remaining Dev-Only Advisories (`pnpm audit` full, exit `1`):** 6 pre-existing `devDependencies`-only advisories remain open for separate major-version review (`tinypool` `GHSA-5gmw-xhrv-c9v3`/`GHSA-85c8-ppgw-ccpr` critical, `parse5` `GHSA-wp8c-jm64-5g84` high, `vitest`/`@vitest/mocker` `GHSA-82fw-gwwq-j7x9`/`GHSA-qxg6-89mg-rqv8` moderate). None are bundled into production Next.js apps.

Original baseline (`2026-12-23`, pre-remediation `pnpm audit --prod`, exit `1`): **5 vulnerabilities found** (`1 critical | 2 high | 2 moderate`).

| Package | Severity | Vulnerable Range | Patched Version | Path / Root Cause | Disposition |
| --- | --- | --- | --- | --- | --- |
| `pnpm` | **CRITICAL** | `>=12.0.0 <12.10.0` | `>=12.10.0` | `packageManagerDependencies>pnpm` (`GHSA-jg5c-8mvg-5wph`) — previously pinned to `pnpm@12.8.1`. | **REMEDIATED (2026-12-23)** — Upgraded to exact `pnpm@12.30.1` in `package.json`, `pnpm-lock.yaml`, and `.github/workflows/ci.yml`. |
| `postcss` | **HIGH / MODERATE** | `<=8.5.22` | `>=8.5.23` | `next>postcss` (`GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849`, `GHSA-qx2v-qp2m-jg93`, `GHSA-fxqj-rqcc-2cmp`; `SEC-P1-01`). | **REMEDIATED (2026-12-23)** — Added `overrides: { postcss: "^8.5.23" }` in `pnpm-workspace.yaml` (pnpm v12 config home); all workspace resolutions unified at `postcss@8.5.35`. |

> **Honesty Disclosure:** Production `pnpm audit --prod` is now clean (`0` vulnerabilities), and static scan reports `0` findings across 209 files. Full `pnpm audit` still reports the 6 dev-only advisories listed above (Vitest/Tinypool/jsdom-parse5), and Python `pip-audit`/container scanning remain open before v1.0 GA.

---

## 3. OWASP Top 10 (2021) Hardening Checklist

| OWASP Risk | Control Implemented | Verification Evidence |
| --- | --- | --- |
| **A01 Broken Access Control** | Backend RBAC across 8 roles, org membership checks, MFA gates on privileged writes/grants, strict `404` on cross-tenant IDOR, `k=10` farm anonymity on `/institutions/*`. | Phases 3, 4, 6, 9, 10, 11, 12 tests (`78/78 pytest`). |
| **A02 Cryptographic Failures** | Argon2id password hashing, Fernet-encrypted TOTP secrets, HS256 JWT with issuer/audience/exp/jti, SHA-256 token & backup hashes, `Strict-Transport-Security` in staging/prod. | `test_auth.py`, `test_production_hardening.py`. |
| **A03 Injection** | SQLAlchemy parameterized ORM queries, CSV formula-injection neutralization (`sanitize_csv_cell`), strict Pydantic v2 validation, zero `eval`/`exec`/`shell=True`. | `scripts/security_audit.py` (`0` hits), `test_food_security_service.py`. |
| **A04 Insecure Design** | Honest `NOT_TRAINED` ML contract, two-stage AgroAdvisor chemical/POP/dosage guardrails, safe non-destructive `restore.sh` requiring `--confirm-restore`. | `test_agro_advisor_service.py`, `test_ml_pipeline.py`. |
| **A05 Security Misconfiguration** | Strict CORS (wildcard rejected), CSP (`default-src 'none'; frame-ancestors 'none'`), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store` on `/api/v1/auth/`, Nginx blocks external `/metrics`, secret length enforcement in staging/prod. | `test_config_security.py`, `test_production_hardening.py`. |
| **A06 Vulnerable Components** | Open `pnpm` & `postcss` findings documented above; Python dependencies unpinned-scan pending CI (`pip-audit` recommended in Phase 15 pre-release). | `pnpm audit --prod` above. |
| **A07 Auth & Session Failures** | Rotating refresh tokens with reuse revocation, timing-safe dummy Argon2id check, atomic Redis Lua `INCR`+`EXPIRE` rate limiter + Nginx `limit_req_zone`. | `test_auth.py`, `test_production_hardening.py`. |
| **A08 Software & Data Integrity** | SHA-256 manifests for offline KB packs, ONNX model artifacts, and database backups (tamper rejection verified). | `test_production_hardening.py`, `test_agro_advisor_service.py`. |
| **A09 Logging & Monitoring** | Structured JSON logs with `request_id`, immutable `audit_logs`, Prometheus `/metrics` with `X-Metrics-Token`, alert rules. | `test_production_hardening.py`, `infrastructure/monitoring/`. |
| **A10 SSRF / Upload Safety** | Fixed/validated provider URLs, magic-byte MIME inspection, 10 MB limit, 25 MP pixel cap, Pillow `Image.frombytes` EXIF/GPS stripping, `validate_object_key` traversal prevention. | `test_observations_and_uploads.py`, `test_storage_and_worker.py`. |
