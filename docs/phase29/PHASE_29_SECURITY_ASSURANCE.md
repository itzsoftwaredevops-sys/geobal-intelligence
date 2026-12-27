# Phase 29 — Security Assurance

**Governance Hold:** **`SEC-001` = ACTIVE** (unchanged; **no** risk acceptance or waiver granted)  
**Static Security Audit Baseline:** `SECURITY_AUDIT_SCANNED_FILES=270 FINDINGS=0` (historical Run `#66`; re-verified in Phase 29 local & CI checks)

---

## 1. Enforced Security Controls

| Domain | Control Summary | Verification Evidence |
| --- | --- | --- |
| **Authentication & Sessions** | Argon2id password hashing, JWT access tokens, rotating refresh tokens with reuse revocation, encrypted TOTP MFA support, memory-only frontend session store (`0` `localStorage`/`sessionStorage`/cookie token leaks). | Backend pytest + `BROWSER-02` |
| **Authorization & Tenant Isolation** | 8-role RBAC permission model, farm/org scoping, cross-tenant IDOR returning `404`/`403`, reviewer `POST /expert-reviews` authorization check. | Backend pytest + `BROWSER-08`/`14`/`15` |
| **Service Trust Boundary** | Fail-closed CropVision internal service authentication (`ISO-28`), standalone API config decoupled from `ml/`. | `CROPVISION_ISOLATED_ISO_28_VERIFIED=true`, `CV_R=10/10` |
| **Upload & Image Safety** | Client MIME allowlist (`image/jpeg`, `image/png`, `image/webp`) + Canvas re-encode; server 7-step magic-byte check, size limits, Pillow sanitization, decompression bounds, EXIF stripping. | `BROWSER-13` (client only) + backend pytest (API multipart) |
| **Resource Protection** | Atomic Redis Lua `INCR`+`EXPIRE` rate limiting & inference quota admission (`429 Retry-After`), fail-closed `503` on outage. | Live Redis 7 CI (`32/32`) + `IRP=12/12` |
| **AI & Advisory Safety** | Two-stage chemical/POP/WHO Class Ia/Ib/dosage guardrails, strict `POSSIBLE_SYMPTOM` vs `EXPERT_CONFIRMED` separation, honest `NOT_TRAINED` / `NOT_CONFIGURED` defaults. | Backend red-team pytest + `BROWSER-05` |
| **Privacy & Data Hygiene** | Self-service export & erasure endpoint purging DB rows and idempotency cache, `k=10` farm anonymity + `0.5°` gridding for institutional exports, CSV formula-injection neutralization, presigned URL redaction. | Backend pytest + privacy reconciliation docs |
| **Transport & Headers** | Hardened Nginx config (`CSP`, `HSTS`, `no-store`, proxy timeouts/body bounds). | `INFRA_PROXY_CI_VERIFIED=true` |

## 2. Explicit Security Hold (`SEC-001`) & Unclosed Items

- **`SEC-001` remains `ACTIVE`:** Known upstream-unfixed Python dependency advisory exposure (including Pillow `13.0.0` `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` and non-zero unwaived lockfile audits — see `PHASE_29_SUPPLY_CHAIN_ASSURANCE.md`).
- **No external penetration test, DAST scan, bug bounty, or production IAM/KMS audit has been performed.**
- **Zero secrets committed:** verified via `scripts/security_audit.py`. Production secret rotation, TLS termination, and HSM/KMS backing remain pre-deployment requirements.
