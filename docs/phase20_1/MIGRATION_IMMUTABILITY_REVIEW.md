# GEOBAL INTELLIGENCE — Migration Immutability Review (Phase 20.1)

**Finding:** **Conditionally verified** *(historical schema defect explained and permanently frozen via `_INITIAL_40_TABLES` allowlist)*

## 1. Git History & Blame Analysis
- `git log --follow --oneline -- services/api/alembic/versions/20261222_0001_initial_geobal_schema.py`:
  1. `50d83b5` — `feat(api): implement Phase 2 backend core, schema migrations, and infrastructure` (original baseline)
  2. `06d2184` — `fix(reliability): harden privacy, idempotency and worker recovery` (Phase 20 added `_PHASE20_TABLES` filter)
- Comparison `cfba9f7..06d2184`:
  - Added `_PHASE20_TABLES = frozenset({"account_deletion_requests", "idempotency_records"})`
  - Changed `Base.metadata.sorted_tables` / `create_all` / `drop_all` calls to filter out `_PHASE20_TABLES`.
  - **Zero** changes to `_GIST_INDEXES`, `postgis`/`pgcrypto` extensions, column types, or historical tables.

## 2. Classification of the Change
- **Classification:** **Compatibility fix** correcting a latent historical defect in `50d83b5`.
- **Root Cause:** Original `0001` dynamically iterated live `Base.metadata.sorted_tables` instead of a frozen snapshot of the initial 40 tables. Once Phase 20 added 2 new ORM models (`account_deletion_requests`, `idempotency_records`), running `0001` from `<base>` would have created all 42 tables inside `0001`, causing `0002` to crash with `DuplicateTable`.
- **Effect on already-migrated databases stamped at `0001`:** None — editing `0001` does not alter databases already at `0001`, and `0002` cleanly creates only the 2 new tables.

## 3. Phase 20.1 Hardening Applied
The Phase 20 denylist (`_PHASE20_TABLES`) was brittle because every future phase adding a table would have forced editing `0001` again. Phase 20.1 replaced it with a frozen allowlist **`_INITIAL_40_TABLES`** enumerating the exact 40 historical tables from `50d83b5`. Future migrations (`0003+`) will never require touching `0001`.
