# Risk Register

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Last Updated:** 2026-12-22

---

## Risk Matrix

| ID | Category | Risk Description | Likelihood | Impact | Severity | Mitigation Strategy | Owner / Target Phase |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `RISK-001` | Infrastructure | Local host `C:\` has only **1.41 GB free** disk space; installing `node_modules`, Python venvs, or Docker images will fail immediately. | Certain | High | **CRITICAL** | Do not install Phase 1–2 packages until ≥ 15–25 GB is freed or repo/caches are relocated. Keep Phase 0 docs-only. | Owner / Pre-Phase 1 |
| `RISK-002` | Infrastructure | `docker`, `docker-compose`, `psql`, and WSL are not installed on the current host. | Certain | High | **HIGH** | Provision Docker Desktop (post disk cleanup) or configure lightweight dev PostgreSQL+PostGIS+Redis instances via env vars. | Owner / Pre-Phase 2 |
| `RISK-003` | Compatibility | Host Python `3.14.5` may lack prebuilt wheels for PyTorch, ONNX Runtime, GDAL, Rasterio, and GeoPandas. | High | High | **HIGH** | Pin **Python 3.12** in containers and dedicated backend/ML virtual environments. | Eng / Phase 2 |
| `RISK-004` | Hardware | Host has `7.78 GB RAM` and no CUDA GPU; simultaneous Compose stack + IDE + browser or local training will stall. | High | Medium | **HIGH** | Use Compose profiles (`core`, `geo`, `ml`), CPU-only inference runtime, and approved remote compute for model training. | Eng / Phase 2 & 5 |
| `RISK-005` | Scientific / ML | Lab-to-field domain shift (e.g., PlantVillage uniform backgrounds) yields poor real-world farmer accuracy. | High | Critical | **CRITICAL** | Mandate leak-free grouped splits, external real-field validation, uncertainty thresholds, and human agronomist review. | ML / Phase 5 |
| `RISK-006` | Safety / Liability | LLM or flawed advisory invents unsafe pesticide dosages or misleads farmers into damaging harvests. | Medium | Critical | **CRITICAL** | Hybrid rule-first `AgroAdvisor`, prohibit LLM dosage invention, quote verified country-approved entries only, escalate high-risk queries. | ML+Agronomy / Phase 11 |
| `RISK-007` | Security / Privacy | Cross-tenant IDOR or overly granular map pins expose private farmer identities and exact farm coordinates. | Medium | Critical | **CRITICAL** | Backend-enforced tenant scoping, `404` on cross-tenant probe, automated IDOR test suite, k-anonymity (≥ 10 farms) on Command maps. | Sec+Backend / Phase 3 & 12 |
| `RISK-008` | Scientific / EO | Cloud cover hides satellite passes during rainy planting season; NDVI drops get falsely treated as disease. | High | High | **HIGH** | Enforce Sentinel-2 SCL cloud masking (`valid_pixel_pct ≥ 70%`), display gaps honestly, attach mandatory non-diagnostic disclaimer. | Geo / Phase 8 |
| `RISK-009` | External APIs | Weather/satellite upstream outages, rate limits, API key revocation, or commercial licensing restrictions. | Medium | Medium | **MEDIUM** | Adapter interfaces, timeouts, bounded retries, caching, stale-data warnings, explicit license verification before commercial launch. | Backend / Phase 7 & 8 |
| `RISK-010` | Data Governance | Training on datasets with unverified or non-commercial licenses creates legal exposure. | Medium | High | **HIGH** | Mandatory `license_verified` gate in `datasets` registry before any download or training run. | Research+Legal / Phase 5 |
| `RISK-011` | Offline / Sync | Intermittent rural networks cause duplicate submissions or silent overwrites of field edits. | High | Medium | **MEDIUM** | IndexedDB persistence, `Idempotency-Key` deduplication, explicit sync status UI, conflict preservation for user review. | Frontend / Phase 13 |
| `RISK-012` | Usability | Smallholder farmers with low digital literacy or non-English preference struggle with dense dashboards. | High | High | **HIGH** | Mobile-first 360px layout, ≥ 48px touch targets, iconography, 5 initial languages (`en`/`ha`/`yo`/`ig`/`fr`), camera framing guide. | UX / Phase 1 & 13 |
| `RISK-013` | File Upload | Malicious uploads (polyglots, SVG XSS, decompression bombs, leaked EXIF GPS) compromise server or privacy. | Medium | High | **HIGH** | Size cap, magic-byte MIME verification, pixel cap, server-side re-encode stripping EXIF, private S3 + presigned URLs. | Sec+Backend / Phase 4 |
| `RISK-014` | Honesty / Reputation | Demo/simulated data or untrained models are mistaken for real production capabilities by stakeholders. | Medium | High | **HIGH** | `is_simulated` DB column + persistent UI badges, explicit `NOT_TRAINED` API status, provenance tags (`OBSERVED`/`MODEL_ESTIMATE`/`FORECAST`/`SIMULATED`). | Product / All Phases |
| `RISK-015` | Legal / Compliance | Global deployment without jurisdiction-specific privacy reviews (NDPA, GDPR) or DPAs with third-party APIs. | Medium | High | **HIGH** | Mandatory legal review checklist prior to Phase 15 pilot/production release. | Owner+Legal / Phase 14–15 |
