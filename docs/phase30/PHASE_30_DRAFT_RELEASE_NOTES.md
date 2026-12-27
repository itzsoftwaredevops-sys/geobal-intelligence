# DRAFT — Unpublished Release Notes (`0.1.0-alpha.1` Engineering Closure Snapshot)

> **UNPUBLISHED DRAFT — DO NOT TAG, BUMP VERSION, PUBLISH, OR DEPLOY.**  
> **Verdict:** Engineering-complete zero-spend checkpoint | **Pilot:** `BLOCKED (DENIED)` | **GA:** `NO_GO` | **Security Hold:** `SEC-001 ACTIVE` | **ML:** `NOT_TRAINED` | **Open Blockers:** `16/16 OPEN`

---

## Summary of Verified Engineering Baseline (Phases 0–30)

- **Four Interconnected Web Apps (`4`):** GEOBAL FARMER (`farmer-web`), GEOBAL OPERATIONS (`operations-dashboard`), GEOBAL COMMAND (`institutional-console`), and GEOBAL RESEARCH (`research-workspace`) sharing strict TypeScript contracts, accessible UI components, and 5-locale (`en`/`ha`/`yo`/`ig`/`fr`) localization packages.
- **Modular Backend & Eight Intelligence Engines (`8`):** FastAPI modular monolith (`43` application tables, `8` PostGIS GiST indexes, Alembic `20261226_0003`), Redis 7 Lua rate limiting/quotas, S3-compatible storage adapter, and authenticated process-isolated CropVision service (`ISO-28`).
- **Phase 30 Quality Closure:** Stabilized offline queue regression tests with fake timers (`vi.useFakeTimers()` + `P30-OFF-01` proving distinct-timestamp order, `401` halt, retriable `503` → `201` idempotent replay, and duplicate suppression); reconciled mandatory MyPy gates (`app` `79`, `ml/cropvision` `18`, `scripts` `9` all clean; supplemental `M2` `37` pre-existing test/script errors honestly disclosed); restored authoritative Phase 23 blocker definitions (`16/16 OPEN`); and completed operational transition, hosting, legal, scientific, and UI/UX roadmaps.

## Mandatory Qualifications & Release Blocks

1. **`browser_upload_scope`:** `"LOCAL_CLIENT_VALIDATION_COMPRESSION_AND_OFFLINE_QUEUE_ONLY_API_MULTIPART_VERIFIED_SEPARATELY"` — browser suite runs against a synthetic loopback API mock.
2. **No Trained ML Models (`NOT_TRAINED`):** Synthetic Torch/ONNX parity (`0.0`) proves tested numerical equivalence only, not disease recognition.
3. **Active Security Hold (`SEC-001`):** Unwaived 4-lockfile advisory audits report `3/4` non-zero exits (`aggregate_exit_code=1`).
4. **No Live Production Operations:** Cloud hosting, off-host DR, multi-AZ HA, legal/NDPA opinion, native-language approval, manual WCAG certification, and physical field trials remain **`16/16 OPEN`**.
