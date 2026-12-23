# GEOBAL INTELLIGENCE — Redis Worker Recovery Report (Phase 21, Workstream C)

**Deterministic Local Matrix (C1–C15):** **PASS**
**Live `redis:7-alpine` Execution:** **NOT VERIFIED** *(test implemented & wired via `GEOBAL_LIVE_REDIS_URL` in CI; no local Redis daemon)*

## 1. Conceptual Distinctions
- **Redis process recovery:** Restarting the Redis daemon.
- **Queue persistence:** Whether Redis writes `geobal:jobs` / `geobal:dlq` to disk via `AOF`/`RDB` (currently **DISABLED** in `docker-compose.yml` pending owner decision **`DR-004`**).
- **Job acknowledgement:** Atomic `BLMOVE` into `geobal:processing` followed by explicit `LREM` only after handler completion.
- **Worker recovery:** `requeue_abandoned()` recovers jobs stranded in `geobal:processing` when a worker crashes after reservation.
- **Application-level idempotency:** DB-backed `account_deletion_requests` and `idempotency_records` guarantee duplicate delivery cannot produce unsafe side effects.

## 2. Test Coverage (`test_redis_worker_reliability.py`)
| Scenarios | Status | Evidence |
| --- | --- | --- |
| C1–C2 (normal delivery & ACK) | **PASS** | Local matrix (`InMemoryTaskQueue`) + `BLMOVE` protocol test. |
| C3–C4 (interruption after reservation & recovery) | **PASS** | Visibility timeout expiry recovers stuck job cleanly. |
| C5–C7, C15 (bounded retry, backoff cap `60s`, DLQ) | **PASS** | Exhausted retries route to DLQ with `MAX_RETRIES_EXCEEDED`. |
| C8–C9 (DLQ inspect & bounded replay `1..100`) | **PASS** | Sanitized inspect; rejects `--limit 101` (exit `2`). |
| C10 (duplicate delivery + idempotent DB deletion) | **PASS** | Two deliveries of `privacy.process_account_deletion` cleanly finalize once. |
| C11, C14 (`SIGTERM` graceful stop & worker restart) | **PASS** | Stopped worker stops claiming; fresh worker finishes queue. |
| C12–C13 (volatile Redis state loss boundary) | **PASS** | Demonstrates RAM-only queue loss while DB-backed `AccountDeletionRequest` survives untouched. |
| Live `redis:7-alpine` `BLMOVE`/ACK/recovery/DLQ | **NOT VERIFIED** | Wired into `.github/workflows/ci.yml` (`GEOBAL_LIVE_REDIS_URL`); skipped locally (no Redis daemon). |

**Governance:** Production Redis persistence was **NOT** enabled; `DR-004` remains `PENDING_OWNER_DECISION`.
