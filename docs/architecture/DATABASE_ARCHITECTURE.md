# Database Architecture (PostgreSQL + PostGIS)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Engine:** PostgreSQL 16 + PostGIS 3.4
**Migration Tool:** Alembic (managed starting Phase 2)
**Last Updated:** 2026-12-22

---

## 1. Schema Design Principles

1. **UUID Primary Keys:** `UUID` across all public-facing tables (prefer time-ordered UUIDv7 or UUIDv4 via app/DB) to prevent ID enumeration attacks.
2. **UTC Timestamps:** All timestamps use `TIMESTAMPTZ` stored in UTC (`created_at`, `updated_at`, optional `deleted_at` for soft-archive where retention allows).
3. **Multi-Tenant Isolation:** Tenant-owned entities include `organization_id UUID NOT NULL` indexed in composite tenant indexes (e.g., `(organization_id, created_at DESC)`). Queries enforce tenant filtering at repository/service level (PostgreSQL Row-Level Security evaluated as defense-in-depth in Phase 14).
4. **Geospatial Standards:** All PostGIS columns use `EPSG:4326` (`WGS 84`), validated via `ST_IsValid`, with GiST spatial indexes. Area metrics compute via `::geography` cast for accurate square meters / hectares.
5. **Simulated Data Governance:** Operational, observation, and intelligence tables include `is_simulated BOOLEAN NOT NULL DEFAULT FALSE` so demo fixtures can never silently contaminate real institutional aggregations.
6. **Private Binary Storage:** Images, rasters, and exported files are **never** stored as database BLOBs; tables store private `object_key` references served via short-lived presigned URLs after RBAC checks.
7. **Idempotency:** Farmer-submitted offline mutations store a unique `(organization_id, client_idempotency_key)` constraint to prevent duplicate records on retry.

---

## 2. Complete Entity Catalog (39 Entities Across 8 Domains)

### 2.1 Identity & Access (6 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `users` | Registered platform accounts | `id`, `email` (unique, CI), `phone_number` (nullable unique), `password_hash` (Argon2id), `preferred_language`, `mfa_enabled`, `mfa_secret_encrypted`, `status`, `is_simulated`, timestamps |
| `roles` | The 8 canonical RBAC roles | `id`, `name` (`FARMER`, `FARM_MANAGER`, `EXTENSION_OFFICER`, `AGRONOMIST`, `RESEARCHER`, `ORGANIZATION_ADMIN`, `COUNTRY_ADMIN`, `GLOBAL_ADMIN`), `description` |
| `permissions` | Fine-grained capability keys (e.g., `farms:read`, `expert_reviews:write`, `ml:promote`) | `id`, `code` (unique), `domain`, `description`; linked to `roles` via join table |
| `organizations` | Cooperatives, NGOs, ministries, research institutes, enterprises | `id`, `name`, `slug` (unique), `type`, `country_code` (ISO 3166-1 alpha-2), `timezone`, `status`, `is_simulated`, timestamps |
| `memberships` | User-to-organization & role assignments | `id`, `user_id` FK, `organization_id` FK, `role_id` FK, `status`, `invited_by`, `joined_at`; unique `(user_id, organization_id, role_id)` |
| `sessions` | Active refresh-token sessions for revocation & device management | `id`, `user_id` FK, `refresh_token_hash` (unique), `device_info`, `ip_hash`, `expires_at`, `revoked_at`, `created_at` |

### 2.2 Agriculture (6 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `farms` | Registered farm holdings | `id`, `organization_id` FK, `owner_user_id` FK, `name`, `country_code`, `admin_region`, `centroid GEOMETRY(Point, 4326)`, `total_area_ha`, `is_simulated`, `deleted_at`, timestamps |
| `fields` | Individual plots within a farm | `id`, `organization_id` FK, `farm_id` FK, `name`, `boundary GEOMETRY(Polygon, 4326)`, `location_point GEOMETRY(Point, 4326)`, `computed_area_ha`, `soil_type`, `irrigation_type`, `is_simulated`, timestamps |
| `crops` | Canonical crop catalog (initially Maize, Rice, Sorghum) | `id`, `code` (unique), `common_name`, `scientific_name`, `localized_names JSONB`, `active` |
| `crop_cycles` | Seasonal planting-to-harvest lifecycle per field | `id`, `organization_id` FK, `field_id` FK, `crop_id` FK, `variety`, `planting_date`, `expected_harvest_date`, `actual_harvest_date`, `status`, `yield_kg`, `is_simulated`, timestamps |
| `crop_calendars` | Country/agro-ecological zone stage schedules | `id`, `country_code`, `region`, `crop_id` FK, `stage_code`, `stage_name`, `start_day_offset`, `end_day_offset`, `guidance_ref`, `source_attribution` |
| `farm_memberships` | Explicit farmer / farm manager access to specific farms | `id`, `farm_id` FK, `user_id` FK, `access_level` (`OWNER`, `MANAGER`, `VIEWER`), `granted_by`, timestamps; unique `(farm_id, user_id)` |

### 2.3 Observations (5 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `observations` | Multimodal field observation event | `id`, `organization_id` FK, `farm_id` FK, `field_id` FK, `crop_cycle_id` FK (nullable), `submitted_by` FK, `observed_at`, `location GEOMETRY(Point, 4326)`, `notes`, `sync_source` (`ONLINE`/`OFFLINE_QUEUE`), `client_idempotency_key`, `is_simulated`, timestamps |
| `crop_images` | Sanitized image metadata pointing to private S3 | `id`, `organization_id` FK, `observation_id` FK, `object_key` (unique), `sha256_hash`, `mime_type`, `width_px`, `height_px`, `size_bytes`, `quality_score`, `quality_status`, `captured_at`, `is_simulated` |
| `diagnoses` | PlantHealth assessment distinguishing symptom vs confirmed diagnosis | `id`, `organization_id` FK, `observation_id` FK, `crop_id` FK, `assessment_status` (`POSSIBLE_SYMPTOM`, `AI_SCREENING`, `UNCERTAIN`, `EXPERT_CONFIRMED`, `REJECTED`), `condition_code`, `severity_level`, `nutrient_deficiency_flag`, `provenance_class`, `created_at` |
| `field_reports` | Structured scouting reports from extension officers/farmers | `id`, `organization_id` FK, `field_id` FK, `author_id` FK, `report_type`, `summary`, `structured_findings JSONB`, `reported_at`, `is_simulated` |
| `expert_reviews` | Human agronomist verification decisions | `id`, `organization_id` FK, `diagnosis_id` FK, `reviewer_id` FK, `decision` (`CONFIRM`, `RECLASSIFY`, `REJECT`, `NEEDS_MORE_DATA`), `confirmed_condition_code`, `severity_override`, `notes`, `reviewed_at` |

### 2.4 Intelligence (5 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `predictions` | Structured model outputs (CropVision, PestRisk, etc.) | `id`, `organization_id` FK, `inference_record_id` FK, `engine` (`CROPVISION`, `PESTRISK`, `CROPGROWTH`), `status` (`PREDICTED`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, `NOT_TRAINED`, `MODEL_UNAVAILABLE`), `predicted_label`, `confidence`, `calibrated_probabilities JSONB`, `uncertainty_flags JSONB`, `is_simulated`, `created_at` |
| `recommendations` | Evidence-backed treatment/prevention/management advice | `id`, `organization_id` FK, `diagnosis_id` FK (nullable), `field_id` FK (nullable), `source_type` (`VALIDATED_RULE`, `KNOWLEDGE_BASE`, `EXPERT_AUTHORED`), `rule_version`, `language_code`, `title`, `body`, `requires_expert_review`, `safety_checked`, `approved_by` FK (nullable), `created_at` |
| `risk_assessments` | Environmental, pest, drought, or regional food-security risk scores | `id`, `organization_id` FK (nullable for macro national aggregates), `region_code`, `field_id` FK (nullable), `risk_domain` (`PEST`, `DROUGHT`, `HEAT`, `DISEASE_ENV`, `FOOD_SECURITY`), `risk_level`, `score`, `confidence`, `provenance_class` (`OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED`), `limitations`, `model_version_id` FK, `valid_from`, `valid_to` |
| `alerts` | Actionable farm or regional notifications | `id`, `organization_id` FK (nullable for public regional), `severity`, `category`, `title`, `message`, `target_area GEOMETRY(MultiPolygon, 4326)` (nullable), `source_risk_id` FK, `issued_at`, `expires_at`, `is_simulated` |
| `advisory_sessions` | Conversational AgroAdvisor threads & grounding references | `id`, `organization_id` FK, `user_id` FK, `farm_id` FK (nullable), `language_code`, `messages JSONB`, `cited_sources JSONB`, `safety_interventions JSONB`, `escalated_to_expert`, timestamps |

### 2.5 Environment (4 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `weather_observations` | Historical & forecast weather snapshots | `id`, `location_hash`, `location GEOMETRY(Point, 4326)`, `provider_name`, `data_type` (`HISTORICAL`/`FORECAST`), `observed_at`, `temp_c`, `humidity_pct`, `rainfall_mm`, `wind_speed_ms`, `soil_moisture`, `quality_flags JSONB`, `retrieved_at`, `is_simulated` |
| `satellite_observations` | Sentinel-2 / WaPOR scene ingestion metadata | `id`, `field_id` FK, `provider_name`, `scene_id`, `sensor`, `acquired_at`, `cloud_cover_pct`, `scl_quality_passed`, `raster_object_key`, `bbox GEOMETRY(Polygon, 4326)`, `attribution`, `is_simulated` |
| `vegetation_indices` | Computed NDVI / EVI / NDWI zonal statistics per field & scene | `id`, `satellite_observation_id` FK, `field_id` FK, `index_type` (`NDVI`, `EVI`, `NDWI`), `mean_val`, `median_val`, `min_val`, `max_val`, `valid_pixel_pct`, `anomaly_flag`, `disclaimer_code`, `computed_at` |
| `environmental_records` | Supplementary soil, elevation, or agro-ecological records | `id`, `organization_id` FK (nullable), `field_id` FK (nullable), `record_type`, `source_name`, `payload JSONB`, `recorded_at`, `is_simulated` |

### 2.6 Monitoring (3 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `growth_records` | Crop phenology / stage check-ins | `id`, `organization_id` FK, `crop_cycle_id` FK, `stage_code`, `stage_label`, `observed_height_cm`, `health_note`, `source` (`FARMER`/`EXTENSION`/`SATELLITE_PROXY`), `recorded_by` FK, `observed_at`, `is_simulated` |
| `pest_reports` | Field pest occurrence observations | `id`, `organization_id` FK, `field_id` FK, `crop_cycle_id` FK (nullable), `pest_code`, `incidence_level`, `count_per_plot`, `location GEOMETRY(Point, 4326)`, `reporter_id` FK, `observed_at`, `verified_by` FK (nullable), `is_simulated` |
| `field_activities` | Operational log (planting, weeding, irrigation, fertilization, harvest) | `id`, `organization_id` FK, `field_id` FK, `crop_cycle_id` FK (nullable), `activity_type`, `input_details JSONB`, `performed_by` FK, `performed_at`, `notes`, `is_simulated` |

### 2.7 ML Infrastructure (6 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `datasets` | Dataset catalog & licensing metadata | `id`, `name` (unique), `description`, `source_origin`, `license_name`, `license_verified`, `verified_by` FK (nullable), `storage_tier`, `created_at` |
| `dataset_versions` | Immutable dataset snapshots & anti-leakage split definitions | `id`, `dataset_id` FK, `version_tag`, `manifest_hash_sha256`, `split_strategy` (`FARM_GROUPED`/`GEO_GROUPED`/`SESSION_GROUPED`), `class_distribution JSONB`, `record_count`, `created_at` |
| `training_experiments` | Reproducible experiment records (MLflow-linked) | `id`, `dataset_version_id` FK, `mlflow_run_id`, `architecture`, `hyperparameters JSONB`, `code_commit_sha`, `status`, `started_by` FK, `started_at`, `completed_at` |
| `model_versions` | Versioned model registry | `id`, `engine`, `version_tag`, `experiment_id` FK (nullable), `artifact_uri`, `onnx_sha256`, `model_size_bytes`, `lifecycle_stage` (`NOT_TRAINED`, `EXPERIMENT`, `CANDIDATE`, `STAGING`, `PRODUCTION`, `ARCHIVED`), `approved_by` FK (nullable), `promoted_at` |
| `evaluation_runs` | Quantitative evaluation & external validation metrics | `id`, `model_version_id` FK, `dataset_version_id` FK, `eval_type` (`INTERNAL_VAL`/`INDEPENDENT_TEST`/`EXTERNAL_OOD`/`SHADOW_PILOT`), `accuracy`, `macro_f1`, `per_class_metrics JSONB`, `confusion_matrix JSONB`, `ece_calibration`, `cpu_latency_ms_p95`, `evaluated_at` |
| `inference_records` | Auditable record of every inference call | `id`, `organization_id` FK, `crop_image_id` FK (nullable), `model_version_id` FK (nullable), `status` (`PREDICTED`, `UNCERTAIN_HUMAN_REVIEW_REQUIRED`, `NOT_TRAINED`, `MODEL_UNAVAILABLE`), `latency_ms`, `request_id`, `executed_at` |

### 2.8 Operations & Governance (4 tables)
| Table | Purpose | Key Columns & Constraints |
| --- | --- | --- |
| `notifications` | User-targeted in-app/push/SMS dispatch tracking | `id`, `organization_id` FK (nullable), `user_id` FK, `alert_id` FK (nullable), `channel` (`IN_APP`/`PUSH`/`SMS`/`EMAIL`), `status`, `read_at`, `sent_at` |
| `audit_logs` | Append-only immutable security & compliance log | `id`, `actor_user_id` FK (nullable), `organization_id` FK (nullable), `action`, `resource_type`, `resource_id`, `request_id`, `ip_hash`, `metadata JSONB`, `created_at` |
| `reports` | Generated institutional / operational report artifacts | `id`, `organization_id` FK, `created_by` FK, `report_type`, `scope_filters JSONB`, `object_key`, `format` (`CSV`/`GEOJSON`/`PDF`/`JSON`), `contains_simulated`, `created_at` |
| `data_access_grants` | Explicit time-bounded cross-org/institutional sharing grants | `id`, `grantor_org_id` FK, `grantee_org_id` FK, `scope` (`AGGREGATED_ONLY`/`DEIDENTIFIED_OBS`/`FULL_CONSENTED`), `purpose`, `approved_by` FK, `expires_at`, `revoked_at`, `created_at` |

---

## 3. Core Entity-Relationship Diagram

```mermaid
erDiagram
    organizations ||--o{ memberships : "has"
    users ||--o{ memberships : "holds"
    roles ||--o{ memberships : "assigns"
    organizations ||--o{ farms : "owns"
    farms ||--o{ fields : "contains"
    farms ||--o{ farm_memberships : "grants"
    users ||--o{ farm_memberships : "accesses"
    fields ||--o{ crop_cycles : "hosts"
    crops ||--o{ crop_cycles : "planted_as"
    fields ||--o{ observations : "records"
    observations ||--o{ crop_images : "attaches"
    observations ||--o{ diagnoses : "yields"
    diagnoses ||--o{ expert_reviews : "verified_by"
    crop_images ||--o{ inference_records : "analyzed_by"
    model_versions ||--o{ inference_records : "executes"
    inference_records ||--o{ predictions : "emits"
    diagnoses ||--o{ recommendations : "informs"
    fields ||--o{ satellite_observations : "monitored_by"
    satellite_observations ||--o{ vegetation_indices : "derives"
    crop_cycles ||--o{ growth_records : "tracks"
    fields ||--o{ pest_reports : "logs"
    datasets ||--o{ dataset_versions : "snapshots"
    dataset_versions ||--o{ training_experiments : "trains"
    training_experiments ||--o{ model_versions : "produces"
    model_versions ||--o{ evaluation_runs : "measured_by"
    organizations ||--o{ data_access_grants : "shares"
    users ||--o{ audit_logs : "audited"
```

---

## 4. Critical Indexing Strategy

- **Spatial (GiST):** `farms.centroid`, `fields.boundary`, `fields.location_point`, `observations.location`, `weather_observations.location`, `satellite_observations.bbox`, `alerts.target_area`, `pest_reports.location`.
- **Tenant & Time-Series (B-Tree):** `(organization_id, created_at DESC)` on `observations`, `diagnoses`, `alerts`, `reports`, `audit_logs`; `(field_id, acquired_at DESC)` on `satellite_observations`; `(field_id, computed_at DESC)` on `vegetation_indices`.
- **Deduplication / Idempotency:** UNIQUE `(organization_id, client_idempotency_key)` on `observations` (partial `WHERE client_idempotency_key IS NOT NULL`).
- **Simulation Isolation:** Partial indexes `WHERE is_simulated = FALSE` on high-volume institutional aggregate queries (`observations`, `risk_assessments`).

---

## 5. Migration, Retention & Deletion Strategy

- All schema changes flow exclusively through versioned **Alembic** migrations reviewed for zero-downtime compatibility and clean `downgrade()` paths.
- Raw `audit_logs` are append-only (no `UPDATE`/`DELETE` grants for the application DB role; archival partition rotation after compliance period).
- User erasure requests anonymize PII in `users`, revoke `sessions`, delete linked private S3 image objects, and preserve anonymized audit references per [Privacy Policy Requirements](../security/PRIVACY_POLICY_REQUIREMENTS.md).
- Default data retention baselines (subject to country regulatory review in Phase 14):
  - `sessions`: purged 30 days post-expiry/revocation.
  - Raw `crop_images`: configurable per org consent (default 36 months active, anonymized research transfer only with explicit opt-in).
  - `weather_observations`: hourly cache 90 days; daily aggregates indefinite.
