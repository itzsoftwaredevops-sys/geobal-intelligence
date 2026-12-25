# Phase 22 Track B7 — Privacy Data Inventory & Classification

**Project:** GEOBAL INTELLIGENCE
**Phase:** 22 Track B7 — Stage 2
**Date:** `2026-12-25`
**Basis:** Direct inspection of all 42 SQLAlchemy ORM tables across `services/api/app/db/models/*.py`, plus object storage, Redis, logs, and backups. **Not legal advice** — final personal-data classification requires counsel review (`LEG-001`).

---

## 17-Category Data Inventory

| # | Data Category | Model / Storage Location | Personal Data Possible? | Evidenced Purpose | Access Control | Deletion Behavior (`DELETE /me`) | Export (`GET /me/export`) | Backup Behavior | Legal / Owner Decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Identity & Account | `users`, `sessions`, `roles`, `permissions`, `role_permissions` | **Yes** (email, name, phone, MFA secret, password hash) | Auth, profile, RBAC | Bearer JWT, MFA on admin, org RBAC | Anonymized (`deleted-<id>@anonymized.invalid`), `mfa_secret`/hash wiped, sessions revoked | Profile summary (no secrets/hash) | Remains in historical encrypted dumps until expiry | `LEG-001`, `DR-003` |
| B | Organization & Membership | `organizations`, `memberships`, `farm_memberships` | **Yes** (membership links) | Multi-tenant isolation | Org RBAC | Retained (`User.status` blocks login; shared farms preserved) | `memberships` exported; `farm_memberships` excluded | Same | `LEG-001`, `DR-003` |
| C | Farm Profiles & Boundaries | `farms`, `fields` | **Yes** (owner GPS centroid/polygon) | Precision agri management | Org + farm scope | Solo: anonymized + `centroid`/`boundary` nulled; shared: retained | Exported (`centroid`, `boundary` GeoJSON) | Same | `LEG-001`, `DR-003` |
| D | Crop Observations & Images | `observations`, `crop_images`, S3 media | **Yes** (photos, GPS, notes) | Crop disease assessment | Org + owner scope | `notes`/`location` nulled; S3 blob deleted + `CropImage` row removed (`PARTIAL_FAILURE` on error) | Exported (metadata only; no `object_key`/binary) | Same + S3 versioning TBD | `LEG-001`, `INF-001`, `DR-003` |
| E | Diagnostic & Advisory | `diagnoses`, `field_reports`, `expert_reviews`, `advisory_sessions`, `predictions`, `recommendations`, `risk_assessments`, `alerts` | **Yes** (free-text chat, review notes) | Agronomic advisory & alerts | Org + user scope | `advisory_sessions.messages` cleared; others retained linked to anonymized user/org | `advisory_sessions` exported; others excluded | Same | `LEG-001`, `DR-003` |
| F | Geospatial & Environmental | `weather_observations`, `satellite_observations`, `vegetation_indices`, `environmental_records`, `crop_calendars`, `crops` | **Indirect** (coarse grid / field links) | Weather/satellite monitoring | Org scope (weather coords rounded) | Retained (non-PII reference/aggregates) | Excluded | Same | `LEG-001` |
| G | Monitoring & Agronomy | `crop_cycles`, `growth_records`, `pest_reports`, `field_activities` | **Indirect** (field-linked activity) | Crop-growth & pest tracking | Org scope | Retained on anonymized/shared farm | Excluded | Same | `LEG-001` |
| H | Consent & Preferences | `users.preferred_language`, `data_access_grants` (org-to-org only) | **Yes** (`data_access_grants` actor/purpose) | Localization & org sharing | Self / MFA org admin | **No individual consent table exists** | `preferred_language` exported | Same | **`LEG-002`** |
| I | Audit Events | `audit_logs` | **Indirect** (`actor_user_id`, `ip_hash`, metadata) | Security/compliance forensics | Global admin MFA | Retained append-only (defensively redacted) | `action`, `resource_type`, `created_at` (no `ip_hash`) | Same | `LEG-001`, `DR-003` |
| J | Export Artifacts | `reports` (+ S3 object), inline `GET /me/export` JSON | **Yes** (if org-scoped; regional food-security uses k-anonymity) | Authorized exports | Org RBAC, presign `300s`, `no-store` on `/me/export` | `reports` retained at org level; `/me/export` is inline (not stored) | N/A | `reports` in DB + S3 | `LEG-001`, `DR-003` |
| K | Deletion Requests | `account_deletion_requests` | **Indirect** (`user_id`, `pending_object_keys`) | Durable erasure workflow | Internal worker/DB | Retained (`COMPLETED`/`FAILED`) | Excluded | Same | `DR-003`, `LEG-001` |
| L | Worker & Queue Payloads | Redis `geobal:jobs`, `geobal:processing`, `geobal:processing:meta`, `geobal:dlq` | **Possible** (`deletion_request_id`, IDs; errors redacted) | Async execution | Internal Redis | Ephemeral; expires on ACK / restart (`--save ""`) | Excluded | Not persisted in Compose | `DR-004` |
| M | Cached & Idempotency Records | Redis cache/rate limits, DB `idempotency_records` | **Yes** (`idempotency_records` cached bodies) | Deduplication & rate limits | Scoped by `user_id` | **`idempotency_records` deleted on erasure**; Redis ephemeral | Excluded | PG dumps contain active records | `DR-003`, `DR-004` |
| N | Object-Storage Metadata | S3 `x-amz-meta-*`, `Content-Type` | **Low** (UUID keys, SHA-256, mime) | Integrity/ops | Private bucket | Deleted with object (pending `INF-001`) | Excluded | Depends on `INF-001` | `INF-001` |
| O | Backup Artifacts | Local `.dump.enc`, `.sha256`, `.meta.json` | **Yes** (encrypted snapshot of PG) | Disaster recovery | `umask 077` / `0600` | **Not modified in place**; manual expiry pending `DR-003` | Excluded | Off-host pending `INF-001` | `DR-003`, `DR-005` |
| P | AI / ML Artifacts | `datasets`, `dataset_versions`, `training_experiments`, `model_versions`, `evaluation_runs`, `inference_records` | **Low** (no trained prod models yet) | ML governance (`NOT_TRAINED`) | Admin / research | Retained (metadata only; no models trained) | Excluded | Same | `AI-001`–`AI-004`, `LEG-001` |
| Q | Logs & Observability | Structured JSON stdout, Prometheus `/metrics` | **Minimized** (URLs/URIs/keys/PII scrubbed) | Operations | Internal log sink | Append-only external sink (outside app) | Excluded | External sink policy TBD | `DR-003`, `LEG-001` |
