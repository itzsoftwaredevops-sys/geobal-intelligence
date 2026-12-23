# GEOBAL INTELLIGENCE — Phase 20 Diff Security & Reliability Review (Phase 20.1)

**Diff Reviewed:** `cfba9f714b46af6fefa13ea1d0da0dcaf7083df0..06d2184e384e3e1a988c10f12434d9d95a244136` (`42 files changed, 3920 insertions(+), 165 deletions(-)`)
**Overall Status:** **Conditionally verified** *(2 targeted improvements applied in Phase 20.1; live staging/PG/Redis/S3 still pending)*

## 15-Point Security & Diff Review Checklist
| # | Review Area | Status | Notes |
| --- | --- | --- | --- |
| 1 | Accidental behavior changes | **Verified** | Only intended `Idempotency-Key` conflict (`409` on payload mismatch) and privacy export/deletion upgrades changed behavior. |
| 2 | Unnecessary dependency additions | **Verified** | Zero new dependencies added (`requirements*.txt`, `requirements.lock`, `package.json`, `pnpm-lock.yaml` untouched). |
| 3 | Duplicated code | **Verified** | Export/deletion & idempotency centralized in `services/privacy.py` and `services/idempotency.py`. |
| 4 | Incomplete exception handling | **Verified** | Storage deletion failures preserved in `pending_object_keys`; `health_check()` catches `httpx.HTTPError` cleanly without leaking URLs. |
| 5 | Race conditions | **Verified** | Nested savepoint + `IntegrityError` recovery backed by `uq_idempotency_scope_key`; atomic Redis `BLMOVE` claim. |
| 6 | Missing authorization checks | **Verified** | All new mutation idempotency checks execute *after* `require_org_permission` / `require_farm_access`; `GET /me/export` & `DELETE /me` require active auth session. |
| 7 | Cross-tenant access | **Verified** | Export scopes strictly by `owner_user_id` / `submitted_by` / `user_id`; idempotency keys scoped by `(user_id, tenant_scope, method, route, key)`. |
| 8 | Sensitive logging | **Verified** | `sanitize_log_fields()` redacts credentials, tokens, presigned URLs, object keys, emails, phone numbers, and GPS/geometry keys. |
| 9 | Unbounded loops or reads | **Verified** | Export bounded (`page_size <= 100`); DLQ inspect/replay strictly bounded (`1 <= limit <= 100`); image upload bounded (`max_upload_bytes + 1`). |
| 10 | Unbounded retries | **Verified** | `AccountDeletionRequest.max_attempts = 5`; `BackgroundJob.max_attempts = 3`; exponential retry backoff capped at `60s`. |
| 11 | Unsafe shell commands | **Verified** | `backup.sh` and `restore.sh` use `set -euo pipefail`, quoted variables, `umask 077`, `mktemp -d`, `trap cleanup EXIT`, and `bash -n` exit `0`. |
| 12 | SQL injection risks | **Verified** | Parameterized SQLAlchemy ORM / bound `:params` only; zero raw string interpolation of user inputs. |
| 13 | Unsafe temporary files | **Verified** | `backup.sh`/`restore.sh` isolate temp dumps in `0700` `mktemp -d` dirs cleaned on `EXIT`. |
| 14 | Secret leakage | **Verified** | `scripts/security_audit.py` scanned `220` files with `0` findings; zero secrets embedded in scripts or tests. |
| 15 | Incorrect test assumptions | **Verified** | `test_migrations.py` extended in Phase 20.1 with populated `0001 -> 0002 -> 0001 -> 0002` and incremental PG DDL tests. |

## Owner Governance Check
- All **16 Phase 19 owner decisions** (`SEC-001`–`PILOT-003`) remain **`PENDING_OWNER_DECISION`** (zero silently marked `APPROVED`).
- `docker-compose.yml` MinIO images (`INF-001`) and Redis persistence (`DR-004`) were **NOT** silently altered.
- Pillow `GHSA-rr9w-vmjp-9cg9` (`SEC-001`) remains **UNFIXED UPSTREAM** and unsigned.

## Two Targeted Corrective Fixes Applied in Phase 20.1
1. Replaced `_PHASE20_TABLES` denylist in `20261222_0001` with frozen `_INITIAL_40_TABLES` allowlist (future-proof immutability).
2. Added immediate `IdempotencyRecord` row purge inside `_scrub_user_database_records()` during account erasure (eliminating 24h cached PII retention in `idempotency_records.response_body`).
