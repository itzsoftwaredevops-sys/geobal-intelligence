# GEOBAL INTELLIGENCE — Downgrade & Re-Upgrade Safety (Phase 20.1)

**Overall Status:** **Conditionally verified** *(empty PG downgrade verified in CI `51378718030`; populated SQLite downgrade/re-upgrade verified locally; live populated PG downgrade remains `Not verified`)*

## 1. Test Coverage Matrix
| Test | Status | Evidence |
| --- | --- | --- |
| **Empty live PostgreSQL 16 + PostGIS 3.4 (`head -> base -> head`)** | **Verified** *(for `06d2184`)* | GitHub Actions CI Run [51378718030](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51378718030) (`Backend` job `SUCCESS`). |
| **Populated SQLite `0002 -> 0001 -> 0002`** | **Verified** *(SQLite limitations apply)* | `test_existing_0001_populated_upgrade_to_0002_and_downgrade_reupgrade` confirms `downgrade("20261222_0001")` drops ONLY `account_deletion_requests` and `idempotency_records`, preserving all 40 historical tables & representative rows, and `upgrade("head")` cleanly restores all 42 tables. |
| **PostgreSQL offline downgrade DDL (`20261223_0002:20261222_0001`)** | **Verified** *(supplementary only)* | Drops 3 indexes + 2 Phase 20 tables and resets `alembic_version` to `20261222_0001`; emits zero `DROP TABLE` statements for historical tables. |
| **Live populated PostgreSQL 16 + PostGIS 3.4 `0002 -> 0001 -> 0002`** | **Not verified** | No local PostgreSQL/PostGIS runtime available. |

## 2. Destructive Downgrade Warning
- Downgrading `20261223_0002 -> 20261222_0001` **permanently drops** all rows in:
  1. `account_deletion_requests` (in-flight privacy erasure & object-cleanup audit state!)
  2. `idempotency_records` (cached idempotency responses & replay protection!)
- **Operational Rule:** Never run `alembic downgrade` on a shared or production database without (a) verifying zero `PENDING`/`PARTIAL_FAILURE` deletion requests exist, (b) taking a verified encrypted logical backup first, and (c) owner approval.
