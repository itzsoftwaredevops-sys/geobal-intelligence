# Phase 13 Closure Report — Offline & Mobile Farmer PWA

**Product:** GEOBAL INTELLIGENCE
**Phase:** Phase 13 — Offline & Mobile (`v0.9.0-beta.1` target)
**Date:** 2026-12-22
**Branch:** `main` (local commit only; `origin/main` configured — no push, tag, release, or deployment performed)
**Verdict:** **CONDITIONALLY VERIFIED** *(all frontend CI checks — `pnpm typecheck`, `pnpm lint` incl. `sw.js`, **16/16 `pnpm test`**, 4-app Next.js 15 production build — plus backend regression `ruff`, `mypy` across 71 files, and **74/74 `pytest`** passed with **zero new dependencies** and untouched `pnpm-lock.yaml`; physical Android/Chrome Service Worker install, Background Sync, and live `360×740` viewport checks remain pending)*

---

## 1. Phase 13 Deliverables

Implemented offline-first capabilities across **`apps/farmer-web/`** and **`@geobal/shared-types`** with zero new npm/Python packages:

- **Shared Offline Contracts (`packages/shared-types/src/index.ts`):**
  - Added strict TypeScript types (zero `any`): `OfflineMutationKind`, `OfflineMutationState`, `ConflictResolutionStrategy`, `QueuedMutationRecord`, `LocalImageDraftRecord`, `OfflineKnowledgeArticle`, `OfflineKnowledgePackCache`, `CachedWeatherSnapshot`, and `OnDeviceOnnxGateStatus`.
- **PWA Manifest, Brand Icon & Service Worker (`apps/farmer-web/public/`):**
  - `icons/geobal-icon.svg`: brand icon in GEOBAL palette (`#10291F`, `#1E6B45`, `#45A56B`, `#D6A84B`).
  - `manifest.json`: `id`, `scope`, SVG maskable icon, categories, and shortcuts (`/scan`, `/advisor`, `/more`).
  - `sw.js`: precaches app shell routes (`/`, `/farms`, `/scan`, `/advisor`, `/more`), cleans old caches on `activate`, never caches `/api/v1/auth/` or non-GET requests, returns honest `503 OFFLINE_LIVE_DATA_UNAVAILABLE` for offline `/api/v1/climate/` and `/api/v1/geo/` fetches, uses network-first with cache fallback for `/api/v1/advisor/knowledge-base/offline-pack`, and broadcasts `GEOBAL_TRIGGER_SYNC` on `sync` events (`geobal-offline-sync`).
- **Offline Storage, Image Compression, Sync Engine & On-Device ONNX Gate (`apps/farmer-web/src/lib/offline/`):**
  - `indexedDbStore.ts`: native IndexedDB (`geobal-farmer-offline` v1, 5 stores: `farms`, `mutations`, `images`, `knowledgePacks`, `weatherSnapshots`) + `InMemoryOfflineStore` fallback for SSR/tests.
  - `imageCompression.ts`: MIME/size validation (`jpeg`/`png`/`webp`, 10 MB max), aspect-ratio dimension constraining (`maxEdgePx=1280`), and Canvas JPEG re-encoding stripping camera EXIF client-side for low-bandwidth devices.
  - `syncEngine.ts`: `Idempotency-Key` queueing, offline skip, `200`/`201` sync, `409` conflict capture + manual resolution (`KEEP_SERVER`, `KEEP_CLIENT_RETRY` regenerating `idempotencyKey`, `DISCARD_LOCAL`), bounded retries for `5xx`/network, immediate fail on non-retryable `4xx`, `deriveOverallSyncStatus()`, and graceful SW/Background Sync registration.
  - `onnxDeviceGate.ts`: honest on-device ONNX gate (`15 MB` budget, WebAssembly & SHA-256/eval checks; strictly defaults to `NOT_TRAINED`).
  - `defaultOfflinePack.ts`: bundled 5-locale (`en`/`ha`/`yo`/`ig`/`fr`) draft offline knowledge pack matching Phase 11 safety-reviewed guidance.
- **Farmer PWA Integration (`apps/farmer-web/src/`):**
  - `components/OfflineProvider.tsx` wrapped into `app/layout.tsx` and driving live `syncStatus` in `FarmerShell.tsx`.
  - `/` (`page.tsx`): binds offline toggle, displays `OfflineStaleBanner` whenever offline, shows live queued item count & link to `/more`.
  - `/farms` (`farms/page.tsx`): saves new field drafts to IndexedDB and enqueues `FIELD_DRAFT_CREATE` with `Idempotency-Key`.
  - `/scan` (`scan/page.tsx`): runs validation + Canvas compression, reports original vs compressed KB savings & EXIF stripping, queues `OBSERVATION_CREATE`, and displays honest `OnDeviceOnnxGate` (`NOT_TRAINED`).
  - `/advisor` (`advisor/page.tsx`): searches IndexedDB-cached 5-locale offline knowledge pack (showing version & integrity hash) and queues offline advisory questions (`ADVISOR_MESSAGE`).
  - `/more` (`more/page.tsx`): live **Offline Sync Queue & Conflict Resolution** panel (`Sync Now`, `Simulate Conflict`, `Keep Server`, `Retry Client`, `Discard Local`), SW & ONNX diagnostics, and local storage counts.
- **Tooling & Automated Tests:**
  - Updated `eslint.config.mjs` (serviceworker globals for `apps/**/public/sw.js`) and `vitest.config.ts` (`@` alias + `apps/farmer-web` test include).
  - `apps/farmer-web/src/lib/offline/__tests__/offline.test.ts` (4 tests) and `apps/farmer-web/src/components/__tests__/offlineUi.test.tsx` (2 tests).

---

## 2. Verification Evidence

| Check | Exit Code | Result |
| --- | --- | --- |
| `pnpm typecheck` | `0` | All 8 workspace packages/apps passed (`tsc --noEmit`) |
| `pnpm lint` | `0` | `eslint packages apps` (including `sw.js`) passed cleanly |
| `pnpm test` | `0` | **5/5 test files, 16/16 tests passed** |
| `pnpm -r --filter "./apps/*" build` | `0` | All 4 Next.js 15 apps compiled & prerendered (`farmer-web` 8/8 static pages, 141–142 kB First Load JS) |
| Backend `ruff check app tests` | `0` | `All checks passed!` |
| Backend `mypy app` | `0` | `Success: no issues found in 71 source files` |
| Backend `pytest -q tests` | `0` | **74 passed, 40 warnings in 81.97s** |

### Issues Found & Resolved During Verification
1. `offlineUi.test.tsx` missed `import "@testing-library/jest-dom/vitest"` for `tsc --noEmit` and matched multiple elements on `/cached/i` (fixed to `/Offline — cached data/i`).
2. `offline.test.ts` accessed `pack.articles[0]` under `noUncheckedIndexedAccess` (guarded with `expect(first).toBeDefined()`).
3. After edits, `pnpm typecheck`, `pnpm lint`, and **16/16 `pnpm test`** passed (production Next.js build already exited `0` with no app code changes afterward).

---

## 3. Honesty & Environment Disclosures

- **Live Weather/Satellite Offline Rule:** `sw.js` returns `503 OFFLINE_LIVE_DATA_UNAVAILABLE` for `/api/v1/climate/` and `/api/v1/geo/` when offline, and `OfflineStaleBanner` is always shown in offline mode.
- **On-Device ONNX Gate:** Strictly disabled (`NOT_TRAINED`) until a validated, independently evaluated compact ONNX artifact (`<= 15 MB`) with verified SHA-256 exists.
- **Not Verified Locally:**
  - Real browser Service Worker installation, Background Sync API behavior, and physical Android low-bandwidth profiling remain pending real-device/browser QA.
  - Live API backend wiring from `farmer-web` (`NEXT_PUBLIC_API_URL`) and live PostgreSQL/PostGIS/Redis/MinIO containers remain pending deployment/CI environment.
  - Carried-forward open items: `SEC-P1-01` (`next > postcss <= 8.5.22`), live Open-Meteo smoke check, Copernicus/WaPOR credentials & Python 3.12 GDAL/Rasterio container runtime, Phase 14 atomic Redis rate limiter (`INCR` + `EXPIRE`), draft Apache-2.0 `LICENSE` & `SECURITY.md` mailbox owner confirmations.

---

## 4. Disk Space Telemetry (`C:\`)

- Start of Phase 13: **`3.358 GB` free**
- After builds & verification suite: **`3.312 GB` free** (zero new packages installed; `pnpm-lock.yaml` unchanged)
