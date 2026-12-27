# GEOBAL INTELLIGENCE — Database & PostGIS Query Assessment (`28D`)

## Safety & Schema Preservation

- Verifier: `services/api/scripts/verify_phase28_pg_query_plans.py`.
- Target Guard: Refuses any host outside `{"localhost", "127.0.0.1", "::1", "postgres"}` or any path containing `"prod"`.
- Metadata Preserved: Alembic head `20261226_0003`, base `20261222_0001`, **`43`** application tables (excluding PostGIS extension tables), **`8`** GiST indexes. Zero schema or migration changes authorized.
- Transaction Safety: Tiny synthetic dataset (`1` user, `1` org, `1` Kano farm) inserted inside a transaction explicitly rolled back in `finally`, with `SET LOCAL statement_timeout = '3000ms'`.

## Read-Only `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` Queries

1. `tenant_farms_paginated` — `farms` filtered by `organization_id` + `deleted_at IS NULL`, ordered by `created_at DESC`, `LIMIT 25 OFFSET 0`.
2. `tenant_observations_joined` — `observations` joined with `farms` scoped by `organization_id` + `deleted_at IS NULL`, `LIMIT 25 OFFSET 0`.
3. `postgis_farms_bbox` — `ST_Intersects(centroid, ST_MakeEnvelope(8.0, 11.5, 9.0, 12.5, 4326))` (`geometry(POINT, 4326)`).
4. `review_queue_diagnoses` — `diagnoses` joined with `observations` and `farms`, scoped by `organization_id`, `LIMIT 25`.

## Planner & Scale Limitation

On a disposable CI database with `n = 1` synthetic row, PostgreSQL's planner reasonably selects `Seq Scan` instead of a GiST or B-tree `Index Scan`. High-volume index selectivity and production latency require future authorized load-scale benchmarking on representative non-production data.
