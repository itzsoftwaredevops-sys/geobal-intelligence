# GEOBAL INTELLIGENCE — Migration History Audit (Phase 20.1)

**Overall Finding:** **Conditionally verified** *(linear graph, zero branches, zero duplicate objects; live populated PG upgrade remains `Not verified`)*
**Baseline Audited:** `06d2184e384e3e1a988c10f12434d9d95a244136` (`main`, synced with `origin/main` at session start — discrepancy noted: both `cfba9f7` and `06d2184` were already pushed prior to Phase 20.1).

## 1. Alembic Revision Graph
- `alembic heads`: `20261223_0002 (head)` — single linear head, zero branches.
- Graph: `<base> -> 20261222_0001 -> 20261223_0002 (head)`
- `20261222_0001` (`services/api/alembic/versions/20261222_0001_initial_geobal_schema.py`): `down_revision = None`, `branch_labels = None`, `depends_on = None` — 40 tables (39 domain entities + `role_permissions`) + PostGIS/`pgcrypto` extensions + 8 GiST spatial indexes.
- `20261223_0002` (`services/api/alembic/versions/20261223_0002_phase20_privacy_and_idempotency.py`): `down_revision = "20261222_0001"`, `branch_labels = None`, `depends_on = None` — 2 tables (`account_deletion_requests`, `idempotency_records`) + 3 indexes + `uq_idempotency_scope_key`.

## 2. Explicit 15-Point Schema Verification
| Check | Status | Evidence |
| --- | --- | --- |
| 1. Revision identifiers | **Verified** | Unique chronological IDs (`20261222_0001`, `20261223_0002`). |
| 2. Down-revision links | **Verified** | `None` -> `20261222_0001` -> `20261223_0002`. |
| 3. Branch labels | **Verified** | None on either revision. |
| 4. Depends-on references | **Verified** | None on either revision. |
| 5. Upgrade operations | **Verified** | `0001`: extensions + 40 tables + 8 GiST indexes. `0002`: explicit `op.create_table` for 2 new tables. |
| 6. Downgrade operations | **Verified** | `0002`: drops only 3 indexes + 2 Phase 20 tables. `0001`: drops 8 GiST indexes + 40 initial tables. |
| 7. Schema/table dependencies | **Verified** | `0002` FKs reference only `users.id` (created in `0001`). |
| 8. Foreign-key dependencies | **Verified** | `ON DELETE CASCADE` on `users.id` for both new tables. |
| 9. Index creation/deletion | **Verified** | Every index created in `0002` is symmetrically dropped in `downgrade()`. |
| 10. Constraints & defaults | **Verified** | `uq_idempotency_scope_key` (5 columns), `server_default`s match ORM defaults. |
| 11. PostgreSQL-specific SQL | **Verified** | `UUID`, `JSONB`, `TIMESTAMP WITH TIME ZONE` emitted in offline DDL; `postgis`/`pgcrypto`/GiST gated on `postgresql`. |
| 12. PostGIS geometry & extensions | **Verified** | `0001` live on `postgis/postgis:16-3.4` in CI Run `51378718030`; `0002` adds no geometry columns. |
| 13. Data migration behavior | **Not applicable** | Pure additive DDL (`0002` performs zero data transformations). |
| 14. Nullability transitions | **Not applicable** | No existing columns altered. |
| 15. Existing-record compatibility | **Conditionally verified** | Existing rows untouched; tested on disposable SQLite (`test_migrations.py`), live populated PG `Not verified`. |

## 3. Direct Answers A–H
- **A. Was `0001` already applied in previous CI/shared environments?** Yes — `0001` was introduced in commit `50d83b5a` and applied in live PostgreSQL/PostGIS CI runs prior to Phase 20.
- **B. Did Phase 20 modify the original schema definition?** No logical schema change to the 40 historical tables; Phase 20 added a `_PHASE20_TABLES` filter so `0001` stopped dynamically pulling Phase 20 tables from `Base.metadata`. Phase 20.1 replaced that denylist with a frozen `_INITIAL_40_TABLES` allowlist.
- **C. Does `0002` depend on objects introduced by modified `0001`?** No — `0002` depends solely on `users.id`, which existed in original `50d83b5a` `0001`.
- **D. Would a DB already stamped at `0001` upgrade cleanly to `0002`?** **Conditionally verified** — incremental PostgreSQL offline SQL (`20261222_0001:20261223_0002`) emits only the 2 new tables, 3 indexes, and `alembic_version` update; SQLite populated upgrade test passed. Live populated PostgreSQL `0001 -> 0002` remains `Not verified`.
- **E. Does a fresh DB migrate cleanly from base to head?** **Verified** on empty `postgis/postgis:16-3.4` in CI Run `51378718030` (`06d2184`) and on SQLite locally.
- **F. Risk of duplicate tables/constraints/indexes?** None — `_INITIAL_40_TABLES` strictly partitions the 40 historical tables from `0002`'s 2 tables.
- **G. Does `0002` downgrade remove only Phase 20 changes?** **Verified** — drops only `idempotency_records`, `account_deletion_requests`, and their 3 indexes.
- **H. Does `0002` downgrade preserve pre-existing data?** **Verified** on disposable SQLite (`users`, `organizations`, `farms`, `fields`, `observations`, `crop_images` intact); Phase 20 table rows themselves are dropped on downgrade.
