# GEOBAL INTELLIGENCE — Server-Side Idempotency Implementation (Phase 20, Workstream C)

**Implementation:** [idempotency.py](../../services/api/app/services/idempotency.py), [operations.py](../../services/api/app/db/models/operations.py) (`IdempotencyRecord`), [20261223_0002_phase20_privacy_and_idempotency.py](../../services/api/alembic/versions/20261223_0002_phase20_privacy_and_idempotency.py)

## 1. Authoritative Store & Scoping
PostgreSQL (relational DB `idempotency_records` table) is the authoritative store — not Redis — so uniqueness holds under retries and concurrent requests.

Unique constraint `uq_idempotency_scope_key` binds every key to:
1. `user_id` (authenticated principal — different users cannot collide or read each other's cached responses)
2. `tenant_scope` (`str(organization_id)` or `"GLOBAL"`, eliminating SQL `NULL != NULL` bypass across databases)
3. `http_method`
4. `route_path`
5. `idempotency_key` (validated non-empty token, `<= 128` chars, no whitespace or control characters)

## 2. Contract Behavior
- **First request:** Inserts `state = "IN_PROGRESS"` inside a nested savepoint, executes operation, atomically marks `state = "COMPLETED"` with `response_status_code` and JSON `response_body` in the same DB transaction.
- **Identical retry (same key + same canonical SHA-256 fingerprint):** Returns original logical response with HTTP `200` and increments `geobal_idempotency_replays_total`.
- **Conflicting payload (same key + different fingerprint):** Raises HTTP `409 Conflict` and increments `geobal_idempotency_conflicts_total{reason="payload_mismatch"}`.
- **Concurrent duplicate (`IN_PROGRESS` or `IntegrityError` race):** Raises HTTP `409 Conflict` (`reason="in_progress"`), preventing duplicate domain rows.
- **Failure / rollback:** DB rollback or `fail_idempotency()` removes the `IN_PROGRESS` row so transient errors never leave permanently poisoned keys.
- **Expiration:** Default TTL is **24 hours** (`expires_at`). Expired rows are cleanly deleted and replaced when reused.

## 3. Supported vs Unsupported Routes
**Supported (Phase 20 wired):**
- `POST /api/v1/farms/`
- `POST /api/v1/fields/`
- `POST /api/v1/crop-health/observations` (retains `observations.client_idempotency_key` compatibility)
- `POST /api/v1/crop-health/observations/{obs_id}/images` (fingerprinted on `obs_id` + raw bytes SHA-256 **before** storage upload)
- `POST /api/v1/advisor/sessions`

**Not yet wired (lower duplication risk or read-only/auth flows):**
- `GET`/`HEAD`/`OPTIONS` read routes (inherently idempotent)
- Auth login/register/refresh/logout endpoints (own rate-limit/uniqueness semantics)
- Bulk/report exports and admin config mutations (deferred to future phase if retry requirements arise)

## 4. Verification
Covered in [test_idempotency.py](../../services/api/tests/test_idempotency.py) and [test_observations_and_uploads.py](../../services/api/tests/test_observations_and_uploads.py).
