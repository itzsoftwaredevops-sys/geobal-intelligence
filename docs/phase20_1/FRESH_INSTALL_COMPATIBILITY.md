# GEOBAL INTELLIGENCE — Fresh-Install Compatibility Audit (Phase 20.1)

| Target Environment | Status | Evidence |
| --- | --- | --- |
| **Live PostgreSQL 16 + PostGIS 3.4 (`06d2184`, empty DB)** | **Verified** *(for `06d2184`)* | GitHub Actions CI Run [51378718030](https://github.com/itzsoftwaredevops-sys/geobal-intelligence/actions/runs/51378718030) (`Backend` job `158742511164`, `1m24s`, `SUCCESS`): ran `alembic upgrade head`, `alembic downgrade base`, `alembic upgrade head` against `postgis/postgis:16-3.4`. |
| **Live PostgreSQL 16 + PostGIS 3.4 (Phase 20.1 commit)** | **Not verified** | Local host lacks PostgreSQL/Docker; will verify automatically on next authorized GitHub CI push. |
| **Disposable SQLite fresh install (`base -> head`)** | **Verified** | `test_alembic_upgrade_downgrade_round_trip` in `services/api/tests/test_migrations.py` passes (creates 40 historical + 2 Phase 20 tables = 42 total). |
| **PostgreSQL offline SQL generation (`base -> head`)** | **Verified** *(supplementary only)* | `test_postgresql_offline_sql_emits_postgis_geometry_and_gist_indexes` confirms `postgis`, `pgcrypto`, `geometry(*,4326)`, `USING gist`, and both Phase 20 tables appear exactly once. |

## Note on Limitations
Offline SQL generation and SQLite tests are **NOT** substitutes for live PostgreSQL/PostGIS verification. Live verification of the Phase 20.1 corrective commit (`_INITIAL_40_TABLES`) awaits an authorized push to GitHub Actions.
