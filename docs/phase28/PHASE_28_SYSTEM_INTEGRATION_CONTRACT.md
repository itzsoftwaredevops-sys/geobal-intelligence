# GEOBAL INTELLIGENCE — System Integration Contract (`28B`)

## Verified Integration Levels

| Level | Description | Evidence |
| --- | --- | --- |
| Unit Integration | Typed client, coordinate/GeoJSON, SW cache rules, offline queue ownership | Vitest (`8` files, `36` tests) |
| In-Process API Integration | FastAPI `TestClient` + SQLite Alembic schema + Local filesystem storage + memory admission | `test_phase27_product_workflows.py`, `test_phase28_system_integration_and_reliability.py` |
| Loopback Browser Integration | Headless Chrome CDP + built Next.js apps + loopback synthetic API mock | `scripts/verify_phase28_browser_acceptance.mjs` (runs in CI Frontend job) |
| Disposable Live-Service Integration | PostGIS `16-3.4` migration/query-plan/DR jobs + live Redis `7` worker/quota/AOF job + isolated CropVision runtime | GitHub Actions CI jobs (`postgres-migrations`, `backup-restore-drill`, `redis-worker-reliability`, `supply-chain-security`) |

## Honest Boundaries

- Browser acceptance tests execute against a **synthetic loopback API server** — they verify real built Next.js UI/JS/storage/account-switch behavior, not simultaneous live PostgreSQL+Redis+CropVision browser E2E.
- External weather, satellite, map-tile, object-storage, and SMS/email/WhatsApp providers remain **inactive (`0` activations)**.
- CropVision production model remains **`NOT_TRAINED`**.
