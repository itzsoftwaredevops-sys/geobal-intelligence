# Phase 22 Track B7 — Privacy Export Assessment (`GET /api/v1/users/me/export`)

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stage 3
**Date:** `2026-12-25`
**Implementation:** [users.py](../../services/api/app/api/users.py), [privacy.py](../../services/api/app/services/privacy.py) (`export_schema_version = "2.0"`)
**Status:** Locally verified (with documented coverage gaps; legal completeness requires `LEG-001`).

---

## 1. Lifecycle Security & Hardening Review

- **Auth & ownership:** Strictly bound to `auth.user` via `get_auth_context` (no arbitrary `user_id` parameter — eliminates IDOR).
- **Caching protection (added in B7):** `GET /api/v1/users/me/export` now sets **`Cache-Control: no-store`** to prevent browser/proxy caching of personal exports.
- **Pagination:** Bounded `page >= 1`, `page_size` `1..100` (default `50`), avoiding unbounded memory usage on large accounts.
- **Format & schema:** Machine-readable JSON with `export_schema_version: "2.0"`, UTC ISO-8601 timestamps, GeoJSON geometries (`ewkt_to_geojson`).
- **Redaction:** Excludes `password_hash`, `mfa_secret_encrypted`, tokens, `object_key`, presigned URLs, and `ip_hash`.
- **Audit logging:** Emits `users.export_self` with only `page`, `page_size`, and `schema_version` (zero exported content or PII).
- **Inline vs stored artifact:** `/me/export` returns inline JSON (no persistent export blob requiring separate cleanup/expiration). Regional `/api/v1/reports` exports use org RBAC, `k`-anonymity threshold, and short-lived presigned URLs (`300s` default, `60..900s`).
- **Known gap:** Export is synchronous/paginated (no async ZIP bundle including binary crop images yet).

## 2. Export Coverage Matrix

| Data Category | Present in Source | Exported in v2.0 | Exclusion / Scope Reason | Verified Locally? |
| --- | --- | --- | --- | --- |
| User profile (`users`) | Yes | **Yes** (`UserSummary`) | Secrets (`password_hash`, `mfa_secret_encrypted`) excluded | Yes |
| Org memberships (`memberships`) | Yes | **Yes** (`memberships`) | Scoped strictly to `user_id` | Yes |
| Farm memberships (`farm_memberships`) | Yes | No | Not yet traversed in `build_user_export()` — candidate v2.1 gap | Noted |
| Owned farms (`farms`) | Yes | **Yes** (GeoJSON `centroid`) | Scoped to `owner_user_id == user.id` | Yes |
| Fields on owned farms (`fields`) | Yes | **Yes** (GeoJSON `boundary`/`location_point`) | Scoped to owned farms | Yes |
| Observations (`observations`) | Yes | **Yes** (GeoJSON `location`) | Scoped to `submitted_by == user.id` | Yes |
| Crop image metadata (`crop_images`) | Yes | **Yes** (metadata + SHA-256) | `object_key`, binary file & signed URL intentionally omitted | Yes |
| Advisory sessions (`advisory_sessions`) | Yes | **Yes** (`messages`, `cited_sources`) | Scoped to `user_id` | Yes |
| Recent audit actions (`audit_logs`) | Yes | **Yes** (`action`, `resource_type`, `created_at`) | `ip_hash` and `metadata_json` omitted for minimization | Yes |
| Notifications (`notifications`) | Yes | No | Not yet included in `build_user_export()` | Noted |
| Agronomic monitoring (`crop_cycles`, `growth_records`, `pest_reports`, `field_activities`, `field_reports`, `diagnoses`) | Yes | No | Org/field-scoped operational data; inclusion policy requires `LEG-001` | Noted |
| Deletion requests (`account_deletion_requests`) | Yes | No | Workflow metadata only (account blocked once `PENDING_DELETION`) | Noted |
| Auth sessions (`sessions`) | Yes | No | Security tokens/revocation state excluded | Yes |
| Idempotency cache (`idempotency_records`) | Yes | No | Internal HTTP deduplication cache | Yes |
| Consent records | **Not implemented** | No | No individual consent table exists (`LEG-002`) | Noted |
| Backups / Redis / logs | Yes | No | Infrastructure/operational state excluded | Yes |
