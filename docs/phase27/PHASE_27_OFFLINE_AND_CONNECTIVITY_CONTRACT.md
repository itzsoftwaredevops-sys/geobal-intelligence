# GEOBAL INTELLIGENCE — Offline & Degraded Connectivity Contract (`27H`)

## P0 Service Worker Cache Hardening (`apps/farmer-web/public/sw.js`)

- Explicitly skips caching for:
  - All `/api/v1/auth/` requests.
  - Any request carrying an `Authorization` header.
  - All general `/api/` endpoints (only public `/api/v1/advisor/knowledge-base/offline-pack` uses network-first cache fallback).
- Live `/api/v1/climate/` and `/api/v1/geo/` return `503 OFFLINE_LIVE_DATA_UNAVAILABLE` with `Cache-Control: no-store` while offline instead of serving stale cached data as current.

## Sync Engine Hardening (`apps/farmer-web/src/lib/offline/syncEngine.ts`)

- `createFetchSyncTransport()` enforces bounded `AbortController` timeouts (`default 10_000 ms`, capped `60_000 ms`) and surfaces `Retry-After` on HTTP `429`.
- `syncPendingMutations()` supports `requireAuth` / `hasAuthSession` / `onSessionExpired`:
  - Refuses replay without an active auth session.
  - On HTTP `401` or `403`, marks the failed item terminal (`SESSION_EXPIRED` / `FORBIDDEN`), invokes `onSessionExpired`, and immediately stops replaying subsequent queued mutations.
- **Honest Caveat:** Full production background offline synchronization with conflict-free merge across devices is **NOT** claimed.
