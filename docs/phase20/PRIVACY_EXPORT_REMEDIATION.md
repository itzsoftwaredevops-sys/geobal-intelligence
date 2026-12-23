# GEOBAL INTELLIGENCE — Privacy Data Export Remediation (Phase 20, Workstream A)

**Endpoint:** `GET /api/v1/users/me/export?page=1&page_size=50`
**Schema Version:** `2.0`
**Implementation:** [privacy.py](../../services/api/app/services/privacy.py) (`build_user_export`), [users.py](../../services/api/app/api/users.py), [schemas_identity.py](../../services/api/app/api/schemas_identity.py)

> **Legal Disclaimer:** Engineering completeness of `GET /api/v1/users/me/export` does **NOT** establish NDPA 2023 or GDPR legal compliance. Legal/privacy review (`LEG-001`) and consent/DPA sign-off (`LEG-002`) remain pending owner/counsel approval.

## 1. Remediated Gap
Phase 19 identified that `/api/v1/users/me/export` returned only profile summary, active memberships, and the last 50 audit entries. It omitted farms, fields, observations, crop image metadata, and advisory sessions.

## 2. Export Format (`export_schema_version = "2.0"`)
Every response returns:
- `export_schema_version`: `"2.0"`
- `exported_at`: UTC ISO-8601 timestamp
- `user`: safe `UserSummary` (id, email, full_name, phone_number, preferred_language, mfa_enabled, status, is_simulated, created_at)
- `memberships`: paginated user memberships (active & historical)
- `farms`: paginated farms where `owner_user_id == user.id` (including soft-archived farms), GeoJSON `centroid`
- `fields`: paginated fields on owned farms, GeoJSON `boundary` and `location_point`
- `observations`: paginated observations where `submitted_by == user.id`, GeoJSON `location`
- `crop_images`: paginated safe metadata only (`id`, `organization_id`, `observation_id`, `mime_type`, `width_px`, `height_px`, `size_bytes`, `sha256_hash`, `quality_score`, `quality_status`, `captured_at`, `is_simulated`)
- `advisory_sessions`: paginated advisory sessions belonging to `user.id`
- `recent_audit_actions`: paginated audit actions where `actor_user_id == user.id` (`action`, `resource_type`, `created_at`)
- `pagination`: `{page, page_size, <entity>: {total_items, total_pages, has_more}}`

## 3. Security & Privacy Exclusions
Explicitly excluded and regression-tested:
- `password_hash`, `mfa_secret_encrypted`
- `access_token`, `refresh_token`, session tokens
- `object_key`, presigned URLs, S3 credentials
- `ip_hash` and internal storage metadata
- Other users' or organizations' records (strict `owner_user_id` / `submitted_by` / `user_id` scoping)

## 4. Bounded Pagination & Serialization
- `page >= 1`, `1 <= page_size <= 100` (default `50`).
- Deterministic ordering (`created_at DESC, id ASC` / `observed_at DESC, id ASC` / `captured_at DESC, id ASC`) prevents skipped/duplicated items across pages.
- UUIDs serialized as strings, datetimes as UTC ISO-8601, floats explicitly cast, EWKT geometries converted to GeoJSON via `ewkt_to_geojson`.

## 5. Verification
Covered in [test_privacy_export_and_deletion.py](../../services/api/tests/test_privacy_export_and_deletion.py) (empty account, populated multi-entity account, GeoJSON geometries, page 1/2 pagination, cross-user & cross-org isolation, unauthenticated 401, sensitive field redaction).
