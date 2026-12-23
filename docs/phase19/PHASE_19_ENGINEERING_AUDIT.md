# GEOBAL INTELLIGENCE — Phase 19 Engineering Preparedness Audit

**Scope:** Read-only codebase preparedness audit (Workstream H) evaluating how ready existing code is to implement owner decisions once approved.
**Source Modifications Made in Phase 19:** **NONE** (runtime code remains identical to CI-verified commit `aa2f0b34bcd7e32084a934961abbfea62c35f322`).

---

## 15-Area Preparedness Assessment

| # | Area | Inspected Files | What Works Today | Concrete Technical Gaps Identified | Owner Decision / Spend Needed? |
| --- | --- | --- | --- | --- | --- |
| 1 | **Storage adapter abstraction** | [storage.py](../../services/api/app/adapters/storage.py), [config.py](../../services/api/app/core/config.py), [docker-compose.yml](../../docker-compose.yml) | Clean `ObjectStorageBackend` Protocol; pure-Python AWS SigV4 (`httpx` + `hmac`, no `boto3`); presigned `GET`/`PUT`/`HEAD`/`DELETE` (`1..3600s`); traversal-safe `validate_object_key`. | (a) Path-style addressing only — add optional `S3_ADDRESSING_STYLE=virtual\|path` if AWS S3 approved; (b) no multipart upload (`> 10 MiB` future limit); (c) Compose still references Docker Hub `404` `minio/minio:latest` & `minio/mc:latest`. | `INF-001` for provider switch; toggle itself is zero-spend prep. |
| 2 | **Database migration safety** | [base.py](../../services/api/app/db/base.py), `alembic/` | Live PostgreSQL 16 / PostGIS 3.4 `upgrade → downgrade → re-upgrade` verified in CI Run `51302817337` (GeoAlchemy2 `None`-dialect guard tested). | No automated lock-timeout / zero-downtime migration linter for future production schema changes. | Zero-spend CI improvement. |
| 3 | **Redis queue durability architecture** | [queue.py](../../services/api/app/adapters/queue.py), [worker.py](../../services/api/app/worker.py), [docker-compose.yml](../../docker-compose.yml) | Bounded retries (`max_attempts=3`) and dead-letter queue (`geobal:dlq`) with unit coverage (`system.ping`, `reports.post_export_audit`). | (a) Compose disables persistence (`--save "" --appendonly no`); (b) `BRPOP` is at-most-once (crash mid-job drops job — no `LMOVE` processing list or DB outbox); (c) no DLQ replay CLI or DLQ depth metric; (d) `worker.py` `main()` lacks `SIGTERM` graceful shutdown handler. | `DR-004` for durability architecture; `SIGTERM` + replay CLI are zero-spend prep. |
| 4 | **Backup and restore automation** | [backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh), [backup_drill.py](../../services/api/app/services/backup_drill.py) | Safe `--confirm-restore` gate and `.sha256` checksum verification; SQLite drill logic unit-tested. | (a) `backup.sh` does not encrypt dumps at rest or upload off-host; (b) no WAL archiving/PITR configured; (c) zero live PostgreSQL/PostGIS restore drills executed yet. | `DR-001`..`DR-003` + staging infra. |
| 5 | **Environment variable validation** | [config.py](../../services/api/app/core/config.py) | Typed Pydantic `BaseSettings`; validates timeouts/retries; staging/prod guards reject default/short (`<32`) `SECRET_KEY`, wildcard `*` CORS, and missing S3 credentials. | No startup warning/guard verifying Redis persistence mode or external API key presence when pilot mode flags are active. | Zero-spend hardening after `DR-004`/`PILOT-001`. |
| 6 | **Secrets management boundaries** | [config.py](../../services/api/app/core/config.py), [security_audit.py](../../scripts/security_audit.py) | Zero secrets committed; static audit enforces checks across repository; non-root containers read runtime env only. | No KMS / Vault / cloud Secret Manager integration or documented automated secret-rotation tooling yet. | Infra choice (`INF-001` / hosting). |
| 7 | **Health checks** | [health.py](../../services/api/app/api/health.py), Dockerfiles | `/health/live` and `/health/ready` probe DB, Redis cache, and object storage, returning HTTP `503` on degradation; exec-form `HEALTHCHECK` in all 3 Dockerfiles. | No dedicated worker heartbeat/queue-lag readiness probe exposed to ops dashboards. | Zero-spend prep. |
| 8 | **Monitoring** | [observability.py](../../services/api/app/core/observability.py), [main.py](../../services/api/app/main.py) | Prometheus `/metrics` endpoint token-gated and blocked (`403`) externally by Nginx; `SENTRY_DSN` / `OTEL_EXPORTER_OTLP_ENDPOINT` config hooks present. | Sentry/OTEL SDK packages are not installed or initialized; no live Alertmanager/uptime paging verified. | Hosting/budget choice for external APM. |
| 9 | **Audit logging** | [audit.py](../../services/api/app/services/audit.py), [users.py](../../services/api/app/api/users.py) | Structured DB audit events written for sensitive actions (`users.export_self`, `users.erased`, auth/RBAC actions) with `request_id` correlation. | No immutable WORM/off-host audit log export or automated retention/pruning job aligned with `DR-003`. | `DR-003` + `LEG-001`. |
| 10 | **RBAC** | [rbac.py](../../services/api/app/core/rbac.py), [users.py](../../services/api/app/api/users.py) | Org-level permission lookup (`get_org_permissions`), global admin MFA enforcement (`MFA_REQUIRED` HTTP `403`). | Cross-route RBAC regression matrix should be expanded to systematically cover every endpoint across all 18 route groups prior to pilot. | Zero-spend test expansion. |
| 11 | **Organization isolation** | [users.py](../../services/api/app/api/users.py), `farms.py`, `fields.py`, `diagnoses.py` | Application-level org scoping returns `404` for cross-org lookups, preventing identifier enumeration. | No PostgreSQL Row-Level Security (RLS) defense-in-depth policy layer implemented. | Optional defense-in-depth (staging test needed). |
| 12 | **Data export and deletion** | [users.py](../../services/api/app/api/users.py#L121-L185) | `GET /api/v1/users/me/export` returns profile, memberships, and last 50 audit entries; `DELETE /api/v1/users/me` anonymizes user email/name/phone/MFA/password (`status="ERASED"`) and revokes active sessions. | **Two concrete NDPA/GDPR gaps:** (a) `DELETE /me` does **not** cascade-delete stored `CropImage` blobs from object storage or scrub farm/field/observation free-text/GPS metadata; (b) `GET /me/export` does **not** include the user's farms, fields, observations, or image metadata (capped at 50 audit rows). | Zero-spend code fix; legal rules finalized via `LEG-001`. |
| 13 | **Offline synchronization** | [syncEngine.ts](../../apps/farmer-web/src/lib/offline/syncEngine.ts), `indexedDbStore.ts`, `imageCompression.ts` | Robust IndexedDB mutation queue, retry counters, `Idempotency-Key` header emission, and `409` conflict state machine (`KEEP_SERVER`, `KEEP_CLIENT_RETRY`, `DISCARD_LOCAL`). | (a) Backend does **not** yet enforce server-side `Idempotency-Key` deduplication persistence (retries after dropped HTTP responses could duplicate records); (b) binary photo-to-presigned-URL offline replay requires physical Android Chrome verification (Gate 9). | Zero-spend backend prep; Gate 9 needs real hardware. |
| 14 | **API compatibility** | [main.py](../../services/api/app/main.py), `services/api/tests/test_release_readiness.py` | 18 `/api/v1/*` route domains verified with typed OpenAPI schema and honest `NOT_TRAINED` defaults. | No automated CI OpenAPI breaking-change diff check against previous tag/baseline. | Zero-spend CI enhancement. |
| 15 | **Error handling** | [main.py](../../services/api/app/main.py), [quality.py](../../ml/inference/quality.py) | `request_id` propagation, standardized HTTP errors, JPEG/PNG/WebP validation, `MAX_IMAGE_PIXELS` decompression-bomb handling. | Add explicit automated test verifying `409` conflict response payload matches `syncEngine.ts` expectation (`message` field) and verifying zero stack-trace leaks in staging/prod mode. | Zero-spend test expansion. |

---

## Prioritized Engineering Backlog (Post-Approval / Zero-Spend Prep)

1. **Before `LEG-001` / Pilot (Zero-Spend High Value):**
   - Remediate `DELETE /me` object-storage media cleanup & expand `GET /me/export` portability bundle (Area 12).
   - Add server-side `Idempotency-Key` deduplication table/middleware for offline sync safety (Area 13).
   - Add `worker.py` `SIGTERM` graceful shutdown handler + DLQ depth metric / replay CLI (Area 3).
   - Add optional `S3_ADDRESSING_STYLE` toggle in `storage.py` (Area 1, ready if AWS S3 selected).
   - Add `backup.sh` optional encryption + off-host upload hook (Area 4).
2. **Immediately After Owner Approvals:**
   - Replace `minio` in `docker-compose.yml` per `INF-001`.
   - Enable Redis AOF / DB outbox per `DR-004`.
   - Execute Gates 3, 5, 7, 8, 9, and 10 on staging & physical Android hardware.

---

## Phase 20 Remediation Addendum (2026-12-23)

*(Historical Phase 19 audit above is preserved unchanged.)* Phase 20 implemented the following zero-spend items locally (verified via `95/95` pytest, Ruff `0`, MyPy `0`, static audit `0`, `bash -n` `0`; see `docs/phase20/PHASE_20_CLOSURE_REPORT.md`):

- **Area 1 (Storage):** Added `S3_ADDRESSING_STYLE=path|virtual`, `S3_VERIFY_TLS` staging/prod enforcement, fixed `health_check()` probe key & URL redaction. MinIO Compose `HTTP 404` replacement still awaits `INF-001`.
- **Area 3 (Worker/Queue):** Replaced `BRPOP` with atomic `BLMOVE` + processing list, ACK/NACK/release, abandoned-job recovery, malformed quarantine, `SIGTERM` handler, and bounded `cli_dlq`. Redis persistence remains off pending `DR-004`.
- **Area 4 (Backups):** Hardened `backup.sh`/`restore.sh` (`umask 077`, `mktemp -d`, `trap`, no password on argv, optional external OpenSSL encryption, `.meta.json`). Live PG/PostGIS restore drill & off-host upload remain open.
- **Area 8 (Observability):** Added recursive log redaction and 5 new Prometheus metric families.
- **Area 12 (Export & Deletion):** Implemented `export_schema_version = "2.0"` bounded export and durable `account_deletion_requests` workflow with object cleanup & honest `PARTIAL_FAILURE` state. Legal review remains pending `LEG-001`/`LEG-002`.
- **Area 13 (Idempotency):** Implemented authoritative DB-backed `idempotency_records` on 5 mutation routes.
