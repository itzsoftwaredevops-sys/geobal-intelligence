# API Architecture (`/api/v1`)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Protocol:** REST over HTTPS + OpenAPI 3.1 + WebSocket event channel
**Base Path:** `/api/v1`
**Last Updated:** 2026-12-22

---

## 1. API Conventions & Envelopes

### 1.1 Standard Headers
- `Authorization: Bearer <access_jwt>` (short-lived, e.g., 15 min)
- `X-Request-ID`: propagated or generated UUID echoed in every response and error body.
- `Idempotency-Key`: required on offline-capable `POST` mutations (e.g., `/observations`, `/pest-reports`, `/growth-records`) so queued retries never duplicate records.
- `Accept-Language`: `en` | `ha` | `yo` | `ig` | `fr` (defaults to user preference or `en`).

### 1.2 Standard Response & Error Format

Paginated list response:
```json
{
  "data": [],
  "meta": {
    "page": 1,
    "page_size": 25,
    "total_items": 0,
    "total_pages": 0,
    "request_id": "0195f1a2-0000-7000-8000-000000000001",
    "contains_simulated": false
  }
}
```

Consistent error envelope (all `4xx`/`5xx`):
```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested field could not be found in your organization scope.",
    "details": [],
    "request_id": "0195f1a2-0000-7000-8000-000000000002",
    "timestamp": "2026-12-22T17:00:00Z"
  }
}
```

Cross-tenant probes return `404 Not Found` (not `403` with entity metadata) when disclosing existence would leak another organization's resource identifiers.

---

## 2. Explicit CropVision Inference Status Contract

`POST /api/v1/crop-health/analyze` and `GET /api/v1/ml/inference/{id}` **must** return one of four explicit status enums:

| Status | Meaning | Required Client Behavior |
| --- | --- | --- |
| `PREDICTED` | Validated model produced calibrated score above threshold. | Display as **AI screening output** (never confirmed diagnosis) with model version, confidence, and option for expert review. |
| `UNCERTAIN_HUMAN_REVIEW_REQUIRED` | Low confidence, ambiguous classes, or out-of-distribution flag. | Show uncertainty warning; prompt recapture or agronomist review. |
| `NOT_TRAINED` | No validated trained model artifact is registered for this crop/task. | Explicitly state model is not yet trained; do **not** show fake percentages or labels. |
| `MODEL_UNAVAILABLE` | Inference service timed out, unreachable, or degraded. | Offer retry / offline queue / human extension referral. |

---

## 3. Endpoint Catalog (All 18 Required API Domains)

| Domain Prefix | Representative Endpoints | Key Behaviors & Auth |
| --- | --- | --- |
| `/api/v1/auth` | `POST /register`, `POST /login`, `POST /refresh`, `POST /logout`, `POST /password-reset`, `POST /mfa/setup`, `POST /mfa/verify` | Argon2id verification, HttpOnly refresh cookie rotation, MFA required for privileged roles. |
| `/api/v1/users` | `GET /me`, `PATCH /me`, `DELETE /me` (erasure request), `GET /me/export`, `GET /{id}` (org/admin scoped) | Self-service localization, privacy export, erasure request. |
| `/api/v1/organizations` | `POST /`, `GET /`, `GET /{org_id}`, `PATCH /{org_id}`, `GET /{org_id}/memberships`, `POST /{org_id}/invitations`, `GET /{org_id}/audit-logs` | Strict tenant isolation; admin-only writes. |
| `/api/v1/farms` | `GET /`, `POST /`, `GET /{farm_id}`, `PATCH /{farm_id}`, `DELETE /{farm_id}`, `POST /{farm_id}/members` | Scoped to owner, `farm_memberships`, or org role. |
| `/api/v1/fields` | `GET /`, `POST /`, `GET /{field_id}`, `PATCH /{field_id}`, `POST /{field_id}/validate-geometry` | Validates GeoJSON polygons via PostGIS; returns geodesic area (ha). |
| `/api/v1/crops` | `GET /catalog`, `GET /calendars`, `GET /cycles`, `POST /cycles`, `PATCH /cycles/{cycle_id}`, `POST /activities` | Initial catalog: Maize, Rice, Sorghum + configurable country calendars. |
| `/api/v1/crop-health` | `POST /observations`, `GET /observations`, `GET /observations/{id}`, `POST /observations/{id}/images`, `POST /analyze` | Magic-byte image validation, private S3 storage, CropVision status contract. |
| `/api/v1/diagnoses` | `GET /`, `GET /{id}`, `POST /{id}/expert-reviews`, `GET /review-queue` | Strictly separates `POSSIBLE_SYMPTOM` / `AI_SCREENING` from `EXPERT_CONFIRMED`. |
| `/api/v1/plant-health` | `GET /fields/{field_id}/summary`, `GET /fields/{field_id}/history`, `GET /nutrient-indicators` | Combined growth-stage, symptom, severity, and recommendation timeline. |
| `/api/v1/climate` | `GET /forecast`, `GET /history`, `GET /indicators`, `GET /fields/{field_id}/summary` | Includes `provider`, `retrieved_at`, `is_cached`, `is_stale`, `attribution`. |
| `/api/v1/geo` | `GET /fields/{field_id}/satellite-observations`, `GET /fields/{field_id}/vegetation-indices`, `POST /fields/{field_id}/sync`, `GET /layers/ndvi` | Returns cloud cover, `scl_quality_passed`, and mandatory non-diagnostic anomaly disclaimer. |
| `/api/v1/pest-risk` | `GET /reports`, `POST /reports`, `GET /risk-assessments`, `GET /regional-risk` | Provenance, confidence, and limitations required on every risk score. |
| `/api/v1/crop-growth` | `GET /cycles/{cycle_id}/timeline`, `POST /growth-records`, `GET /cycles/{cycle_id}/anomalies` | Links farmer observations with vegetation index trends. |
| `/api/v1/advisor` | `POST /sessions`, `GET /sessions/{id}`, `POST /sessions/{id}/messages`, `GET /knowledge-base`, `POST /sessions/{id}/escalate` | Hybrid rules + retrieval + safety filter; refuses invented pesticide dosages. |
| `/api/v1/alerts` | `GET /`, `PATCH /{id}/acknowledge`, `GET /subscriptions`, `PATCH /subscriptions` | Farm, organization, and regional alerts with severity & expiry. |
| `/api/v1/reports` | `GET /`, `POST /generate`, `GET /{id}/download`, `GET /{id}/status` | Async export job; `contains_simulated` flag mandatory; short-lived presigned URL. |
| `/api/v1/institutions` | `GET /overview`, `GET /regional-indicators`, `GET /vulnerability-map`, `GET /data-access-grants`, `POST /data-access-grants` | k-anonymized aggregation; tags `OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED`. |
| `/api/v1/ml` | `GET /datasets`, `POST /datasets`, `GET /experiments`, `GET /models`, `GET /models/{id}/evaluations`, `POST /models/{id}/promote`, `GET /inference/{id}` | Restricted to `RESEARCHER` / `GLOBAL_ADMIN`; promotion requires eval evidence & MFA. |

Operational health probes (outside `/api/v1` auth): `GET /health/live` and `GET /health/ready`.

---

## 4. RBAC Permission Matrix Summary

| Domain | `FARMER` | `FARM_MGR` | `EXT_OFFICER` | `AGRONOMIST` | `RESEARCHER` | `ORG_ADMIN` | `COUNTRY_ADMIN` | `GLOBAL_ADMIN` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Own / assigned farms & fields | RW | RW | R (org) | R (org) | — | RW (org) | Agg only | Audit |
| Observations & image upload | RW (own) | RW (assigned) | RW (org) | R (org) | De-id R | R (org) | Agg only | Audit |
| Expert reviews (`/diagnoses`) | R (own) | R (assigned) | Draft | RW (org) | — | R (org) | Agg only | Audit |
| AgroAdvisor & knowledge base | RW (own) | RW (own) | RW | RW | R | R | R | R |
| Reports & exports | Own | Assigned | Org | Org | De-id | Org | Country | Global |
| Institutional Console (`/institutions`) | — | — | — | — | Approved Agg | Org Agg | Country | Global |
| ML Registry & Promote (`/ml`) | — | — | — | Annotate | RW (no prod promote) | — | — | Promote (MFA) |
| Org memberships & audit logs | — | — | — | — | — | RW (org) | R (country) | RW (global) |

---

## 5. Rate Limiting & WebSockets

- **Rate Limits (Redis sliding window):**
  - Auth endpoints (`/auth/login`, `/auth/password-reset`): strict IP + account burst limits.
  - Standard API reads/writes: per-user & per-org quotas with `429 Too Many Requests` and `Retry-After`.
  - Upload / AI analysis / Export generation: stricter per-user quotas to protect CPU and storage.
- **WebSocket Channel (`wss://.../api/v1/ws/events`):**
  - Authenticated on handshake via short-lived token.
  - Streams async completion events (`inference.completed`, `report.ready`, `alert.created`, `satellite.synced`) scoped strictly to the authenticated user/organization channel.
