# GEOBAL INTELLIGENCE — Disaster Recovery Authorization & Verification Matrix (Phase 19)

**Governing Decision IDs:** `DR-001`, `DR-002`, `DR-003`, `DR-004`, `DR-005` (all `PENDING_OWNER_DECISION`)
**Safety Statement:** **No destructive restore was executed.** SQLite backup drill unit tests (`backup_drill.py`) verify application drill logic only — **they do NOT establish PostgreSQL/PostGIS recovery readiness.**

---

## 1. Inspected Repository Artifacts

- Plans & runbooks: [DISASTER_RECOVERY_PLAN.md](../phase17_2/DISASTER_RECOVERY_PLAN.md), [BACKUP_RESTORE_RUNBOOK.md](../phase17_2/BACKUP_RESTORE_RUNBOOK.md), [DISASTER_RECOVERY_TEST_MATRIX.md](../phase17_2/DISASTER_RECOVERY_TEST_MATRIX.md), [DISASTER_RECOVERY_DECISION_PACKAGE.md](../phase18/DISASTER_RECOVERY_DECISION_PACKAGE.md)
- Database scripts: [backup.sh](../../infrastructure/database/backup.sh), [restore.sh](../../infrastructure/database/restore.sh) (enforces `--confirm-restore` and `.sha256` verification)
- App drill utility: [backup_drill.py](../../services/api/app/services/backup_drill.py)
- Redis & worker: [queue.py](../../services/api/app/adapters/queue.py), [worker.py](../../services/api/app/worker.py), [docker-compose.yml](../../docker-compose.yml)

---

## 2. 12-Item Actionable DR Verification Matrix

Categories strictly distinguish:
- **Already Passed** (verified automated check/CI evidence exists)
- **Only Documented** (procedure written; no live execution)
- **Requires Docker or Staging** (needs live PostgreSQL/PostGIS, Redis, or S3-compatible bucket)
- **Requires Owner Approval** (blocked on explicit `DR-*` / `INF-001` decision)

| # | DR Verification Item | Already Passed | Only Documented | Requires Docker or Staging | Requires Owner Approval | Exact Evidence / Next Action |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | **PostgreSQL backup** (`pg_dump` custom format) | No | Yes (`backup.sh`) | **Yes** — run against live PG 16/PostGIS 3.4 | `DR-001`, `DR-003` | Run `backup.sh` on staging; confirm non-empty `.dump` + `.sha256`; add at-rest encryption + off-host upload. |
| 2 | **PostgreSQL restore** (`pg_restore` into disposable DB) | No *(SQLite drill only ≠ PG)* | Yes (`restore.sh`) | **Yes** — disposable PG 16/PostGIS 3.4 DB | `DR-001`, `DR-005` | Run `restore.sh --confirm-restore` into a **brand-new disposable DB**; verify exit `0`. |
| 3 | **PostGIS extension verification** | Migrations only *(CI `51302817337`)* | Yes | **Yes** — verify post-restore `postgis` ext | `DR-001` | Run `SELECT PostGIS_Full_Version();` on restored DB and confirm geometry columns load. |
| 4 | **Spatial index verification** | No | Yes | **Yes** — inspect `pg_indexes` post-restore | `DR-001` | Verify GiST spatial indexes exist (`USING gist`) and spatial `ST_Intersects` query succeeds. |
| 5 | **Row-count parity** (source vs restored) | SQLite drill logic only | Yes | **Yes** — live PG table count diff | `DR-001` | Compare per-table `COUNT(*)` across all app tables pre-backup vs post-restore (`0` drift). |
| 6 | **Backup checksum verification** | SQLite drill + script logic | Yes (`restore.sh`) | **Yes** — live PG `.dump.sha256` check | `DR-003` | Verify `sha256sum -c` succeeds on genuine PG backup artifact. |
| 7 | **Tampered backup rejection** | Unit test (SQLite drill) | Yes (`restore.sh`) | **Yes** — mutate 1 byte of PG dump copy | None (safe staging test) | Confirm `restore.sh` aborts non-zero and leaves target DB untouched on checksum mismatch. |
| 8 | **Redis restart behavior** | No *(Compose disables AOF/RDB)* | Yes | **Yes** — staging Redis with AOF enabled | `DR-004` | Enable `appendonly yes` / `appendfsync everysec`; enqueue test job; restart Redis; verify key survives. |
| 9 | **Pending job reconciliation** | No *(`BRPOP` lacks `LMOVE`/outbox)* | Yes | **Yes** — simulate mid-job worker kill | `DR-004` | Add `SIGTERM` graceful drain + processing-list/outbox strategy; prove zero silently lost jobs. |
| 10 | **Dead-letter queue (DLQ) recovery** | Retry-to-DLQ unit test (`worker.py`) | Yes | **Yes** — staging replay CLI verification | `DR-004` | Add DLQ depth metric + replay command; verify poison job moves to `geobal:dlq` and replays cleanly. |
| 11 | **Object storage recovery** | No *(local/mock tests only)* | Yes | **Yes** — live approved S3 bucket test | `INF-001`, `DR-003` | Test restoring deleted/corrupted object from backup/versioning; verify SHA-256 parity. |
| 12 | **Recovery duration measurement** | No | Yes | **Yes** — timed end-to-end staging drill | `DR-001`, `DR-002`, `DR-005` | Time backup-download + restore + integrity verify + API `/health/ready` green; assert `≤` approved RTO. |

---

## 3. Summary Breakdown by Readiness Bucket

- **Already Passed (Partial / Logic Only):** Live PostGIS Alembic migrations (`upgrade → downgrade → re-upgrade`) in CI Run `51302817337`; SQLite `backup_drill.py` logic tests; `worker.py` in-memory/unit retry-to-DLQ test. **Zero live PostgreSQL/PostGIS restore drills have passed.**
- **Only Documented:** All 12 items are documented in runbooks/decision packages.
- **Requires Docker or Staging:** All 12 items require real PostgreSQL/PostGIS, Redis, or S3-compatible staging infrastructure (note: local dev host has `~1.25 GB` free disk and `4 GB` RAM — **run live drills in staging or GitHub Actions service containers, never locally with Docker Desktop**).
- **Requires Owner Approval:** Targets & policies under `DR-001` (pilot RPO/RTO), `DR-002` (prod RPO/RTO), `DR-003` (retention), `DR-004` (Redis durability), `DR-005` (named owners), and `INF-001` (object storage provider).

---

## 4. Non-Negotiable Drill Safety Rules

1. Run restore tests **exclusively** against freshly created, disposable test databases — never against staging-active or production databases.
2. Require explicit `--confirm-restore` flag and SHA-256 verification (`restore.sh`).
3. Do not store unencrypted production dumps on local developer disks.
4. Keep `docker-compose.yml` Redis persistence findings visible until `DR-004` is approved and implemented.
5. Gates 4, 5, 6, and 7 in [PILOT_AUTHORIZATION_MATRIX.md](./PILOT_AUTHORIZATION_MATRIX.md) remain **`BLOCKED`** / **`NOT VERIFIED`** until approved and evidenced.
