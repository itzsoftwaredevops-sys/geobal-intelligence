# Security Architecture

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Standards Alignment:** OWASP Top 10 (2021) & OWASP ASVS Level 2 Principles
**Last Updated:** 2026-12-22

---

## 1. Threat Model Summary

Primary high-value assets to protect:
1. **Farmer Identities & Credentials** (`users`, contact details, Argon2id hashes, sessions).
2. **Exact Farm / Field GPS Polygons** (`farms`, `fields`, `observations` coordinates).
3. **Private Uploaded Photographs** (S3 objects potentially revealing farm identity or embedded EXIF GPS).
4. **Multi-Tenant Organization Records** (cooperative member rosters, diagnoses, reports).
5. **Scientific & Advisory Integrity** (preventing model tampering, fake diagnoses, or unsafe chemical guidance).

Key threat actors: unauthenticated external attackers, malicious authenticated tenants (IDOR / privilege escalation), compromised mobile devices, abusive automated scrapers, and prompt-injection attempts targeting `AgroAdvisor`.

---

## 2. Authentication & Session Security

- **Password Hashing:** `Argon2id` with calibrated memory/time cost parameters (never MD5/SHA/bcrypt-legacy).
- **Token Architecture:**
  - Short-lived signed **JWT access tokens** (15-minute TTL, strict `aud`/`iss`/`exp` validation, asymmetric RS256/EdDSA or rotated HMAC secret from env).
  - **Opaque rotating refresh tokens** stored in `HttpOnly; Secure; SameSite=Lax` cookies (hashed in PostgreSQL `sessions` table with family revocation on reuse detection).
- **MFA Enforcement:** Mandatory TOTP MFA for privileged roles (`ORGANIZATION_ADMIN`, `COUNTRY_ADMIN`, `GLOBAL_ADMIN`) and sensitive actions (`ml:promote`, cross-org `data_access_grants`).
- **Brute-Force Protection:** Redis rate limits + exponential backoff on `/auth/login`, `/auth/mfa/verify`, and `/auth/password-reset`.
- **No Account Enumeration:** Password recovery and login errors return generic, non-disclosing messages.

---

## 3. Authorization & Multi-Tenant Isolation

- **Backend Enforcement Only:** Every endpoint declares explicit permission dependencies. Frontend route guards are purely UX conveniences.
- **Tenant Scoping:** Every tenant-owned repository query requires `organization_id` resolved from the verified user membership (never trusted from request body/query alone).
- **IDOR Defense:** Cross-tenant UUID lookups return `404 Not Found`. Mandatory automated IDOR and cross-tenant integration tests run in Phase 3+.
- **Explicit Sharing:** Cross-organization institutional access requires an active, unexpired `data_access_grants` record logged in `audit_logs`.

---

## 4. Secure Image Upload & Processing Pipeline

Every uploaded crop photograph passes strictly ordered controls before persistence:
1. Authenticated user + org scope + rate-limit check.
2. Hard body-size limit enforced at reverse proxy and FastAPI (`≤ 10 MB` raw max).
3. Extension allowlist + **magic-byte MIME inspection** (allow only validated `image/jpeg`, `image/png`, `image/webp`; reject SVGs, HTML, PDFs, executables).
4. Pixel dimension / decompression-bomb protection (`MAX_IMAGE_PIXELS` cap in Pillow).
5. Server-side image decode & re-encode into clean raster bytes — **stripping EXIF/GPS/polyglot payloads**.
6. Generate random UUID `object_key` (never trust client filenames) under private S3 prefix (`orgs/{org_id}/obs/{obs_id}/{uuid}.jpg`).
7. Serve reads solely via short-lived (≤ 15 min) presigned S3 URLs generated after RBAC verification.

---

## 5. Application, API & Infrastructure Hardening

- **Injection Prevention:** SQLAlchemy 2.0 bound parameters everywhere; strict Pydantic v2 validation; zero `eval`/`exec`/shell string concatenation.
- **XSS & CSRF:** React auto-escaping, strict Content Security Policy (CSP), `HttpOnly` cookie flags, CSRF tokens or strict origin/SameSite validation for cookie-based flows.
- **CORS:** Explicit allowlist of application origins from environment variables — never `*` with credentials.
- **Security Headers:** `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, `Permissions-Policy`.
- **LLM / Prompt-Injection Defenses (`AgroAdvisor`):** Separate system policy from untrusted user/document text, restrict LLM to explanation/translation over retrieved JSON chunks, enforce post-generation rule check blocking pesticide dosage fabrication.
- **Secrets Management:** Zero secrets in Git, Dockerfiles, or client bundles; `.env.example` holds placeholder names only; CI runs `gitleaks`.
- **Supply Chain:** Lockfiles (`pnpm-lock.yaml`, pinned Python requirements), `pip-audit`, `pnpm audit --prod`, `bandit`, and Trivy image scans in CI (Phase 2+).
- **Audit Logging:** Append-only `audit_logs` capturing auth events, permission changes, data access grants, exports, expert reviews, and ML promotions (never logging passwords, tokens, raw cookies, or full PII payloads).
