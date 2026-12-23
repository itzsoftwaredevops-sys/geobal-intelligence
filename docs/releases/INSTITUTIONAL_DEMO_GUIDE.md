# Institutional Demonstration Guide (Simulated Data Only)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.9.0-rc.1 preparation
**Mandatory Rule:** Every demonstration environment **must** run with `GEOBAL_ENV=demo` and clearly display `SIMULATED / DEMO DATA` banners. Never present synthetic seed data as real-world farm reports or production statistics.

---

## 1. Booting an Isolated Demo Database

Verify synthetic isolation locally before any rehearsal:
```bash
services/api/.venv/Scripts/python.exe scripts/verify_demo_seed.py
```
Expected result: `DEMO_SEED_VERIFICATION=PASSED`, `production_seed_blocked: True`, and `all_demo_records_simulated: True`.

---

## 2. Walkthrough Sequence (30–45 Minutes)

### Part A — GEOBAL FARMER (`apps/farmer-web`, port `3001`)
1. Show 5-language switcher (`en`, `ha`, `yo`, `ig`, `fr`) and light/dark mode.
2. Toggle **Offline Preview** → confirm `OfflineStaleBanner` appears and live weather/satellite layers are never shown as current.
3. Navigate to `/scan` → demonstrate local photo capture validation, low-bandwidth JPEG compression, EXIF stripping notice, and honest **`NOT_TRAINED`** CropVision & On-Device ONNX Gate status.
4. Navigate to `/advisor` → search bundled offline KB pack and note zero pesticide dosage policy.
5. Navigate to `/more` → click **Simulate Conflict** and demonstrate manual resolution (`Keep Server`, `Retry Client`, `Discard Local`).

### Part B — GEOBAL OPERATIONS (`apps/operations-dashboard`, port `3002`)
1. Explain strict backend RBAC across 8 roles and MFA requirements for privileged operations.
2. Highlight separation between `POSSIBLE_SYMPTOM` / `AI_SCREENING` and `EXPERT_CONFIRMED` diagnosis reviews (`/api/v1/diagnoses/review-queue`).
3. Show honest `SIMULATED` badges across demo observations and `PestRisk` heuristic limitations (`is_ml_model=False`).

### Part C — GEOBAL COMMAND (`apps/institutional-console`, port `3003`)
1. Demonstrate `/api/v1/institutions/regional-indicators` and `/vulnerability-map` privacy protections:
   - Cells with `< 10` distinct farms are strictly suppressed (`k_anonymity_suppressed=True`, zero counts, zero coordinates).
   - Released cells use coarse `0.5°` (~55 km) snapped centroids only.
   - `include_simulated=false` excludes demo farms; `include_simulated=true` stamps `SIMULATED_DATA_BANNER`.
2. Demonstrate cross-org `DataAccessGrant` approval/revocation and zero-PII `CSV`/`JSON`/`GEOJSON` report exports (`/api/v1/reports/generate`, CSV formula-injection neutralized).

### Part D — GEOBAL RESEARCH (`apps/research-workspace`, port `3004`)
1. Show honest `NOT_TRAINED` model registry (`0` datasets downloaded, `0` models trained).
2. Explain anti-leakage farm-grouped splits, ECE/Brier calibration, unknown-class OOD rejection, and promotion gates requiring independent field validation + agronomist sign-off + `GLOBAL_ADMIN` MFA.
