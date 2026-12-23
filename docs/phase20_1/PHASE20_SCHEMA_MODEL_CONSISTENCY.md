# GEOBAL INTELLIGENCE — Schema & ORM Model Consistency (Phase 20.1)

**Finding:** **Verified** *(with 1 privacy-erasure hardening fix applied in Phase 20.1)*

## 1. `AccountDeletionRequest` (`account_deletion_requests`)
| Column | ORM (`operations.py`) | Migration `20261223_0002` | Match? |
| --- | --- | --- | --- |
| `id` | `GUID()` PK, not null | `GUID()` PK, not null | Yes |
| `user_id` | `GUID()` FK `users.id` `CASCADE`, indexed | `GUID()` FK `users.id` `CASCADE`, indexed (`ix_account_deletion_requests_user_id`) | Yes |
| `status` | `String(32)`, not null, default `"PENDING"` | `String(32)`, not null, `server_default="PENDING"` | Yes |
| `requested_at` | `DateTime(timezone=True)`, not null | `DateTime(timezone=True)`, not null | Yes |
| `completed_at` | `DateTime(timezone=True)`, nullable | `DateTime(timezone=True)`, nullable | Yes |
| `attempts` / `max_attempts` | `Integer`, not null, defaults `0` / `5` | `Integer`, not null, `server_default="0"` / `"5"` | Yes |
| `total_objects` / `deleted_objects` | `Integer`, not null, default `0` | `Integer`, not null, `server_default="0"` | Yes |
| `pending_object_keys` / `failed_object_keys` | `JSONType()`, not null | `JSONType()`, not null (`JSONB` on PG) | Yes |
| `last_error_code` | `String(120)`, nullable | `String(120)`, nullable | Yes |
| `sessions_revoked` | `Integer`, not null, default `0` | `Integer`, not null, `server_default="0"` | Yes |
| `db_scrubbed` | `Boolean`, not null, default `False` | `Boolean`, not null, `server_default=sa.false()` | Yes |
| `retention_summary` | `JSONType()`, not null | `JSONType()`, not null (`JSONB` on PG) | Yes |
| `updated_at` | `DateTime(timezone=True)`, not null | `DateTime(timezone=True)`, not null | Yes |

Composite index: `ix_account_deletion_requests_user_status (user_id, status)` matches query pattern in `initiate_and_process_account_deletion()`.

## 2. `IdempotencyRecord` (`idempotency_records`)
| Column | ORM (`operations.py`) | Migration `20261223_0002` | Match? |
| --- | --- | --- | --- |
| `id` | `GUID()` PK, not null | `GUID()` PK, not null | Yes |
| `idempotency_key` | `String(128)`, not null | `String(128)`, not null | Yes |
| `user_id` | `GUID()` FK `users.id` `CASCADE`, not null | `GUID()` FK `users.id` `CASCADE`, not null | Yes |
| `organization_id` | `GUID()`, nullable | `GUID()`, nullable | Yes |
| `tenant_scope` | `String(64)`, not null, default `"GLOBAL"` | `String(64)`, not null, `server_default="GLOBAL"` | Yes |
| `http_method` / `route_path` | `String(16)` / `String(255)`, not null | `String(16)` / `String(255)`, not null | Yes |
| `request_fingerprint` | `String(64)`, not null | `String(64)`, not null | Yes |
| `state` | `String(24)`, not null, default `"IN_PROGRESS"` | `String(24)`, not null, `server_default="IN_PROGRESS"` | Yes |
| `response_status_code` | `Integer`, nullable | `Integer`, nullable | Yes |
| `response_body` | `JSONType()`, nullable | `JSONType()`, nullable (`JSONB` on PG) | Yes |
| `expires_at` / `created_at` / `updated_at` | `DateTime(timezone=True)`, not null | `DateTime(timezone=True)`, not null | Yes |

- **Race-condition safety:** Unique constraint `uq_idempotency_scope_key (user_id, tenant_scope, http_method, route_path, idempotency_key)` prevents concurrent duplicates at the DB engine level (`tenant_scope` uses `"GLOBAL"` instead of `NULL`, avoiding SQL `NULL != NULL` bypasses).
- **Phase 20.1 Privacy Fix Found & Applied:** `idempotency_records.response_body` caches JSON responses (which may contain farm centroids or observation notes/GPS) for up to 24 hours. Phase 20.1 updated `_scrub_user_database_records()` in [privacy.py](../../services/api/app/services/privacy.py) to immediately delete all `IdempotencyRecord` rows belonging to the erased user and report `idempotency_records_deleted` in `retention_summary`.
