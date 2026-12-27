# GEOBAL INTELLIGENCE — Frontend Browser Acceptance (`28E`)

## Zero-Dependency Headless Chrome Runner

- Script: `scripts/verify_phase28_browser_acceptance.mjs` (Node 22+ built-in `http`, `fetch`, `WebSocket`, `child_process`, `fs`, `os` — zero new npm packages).
- Browser Detection: `CHROME_BIN` or existing installed Chrome/Chromium/Edge binary; creates a disposable `--user-data-dir` profile and deletes it on exit.
- Backend Mode: **Synthetic loopback API server** on `127.0.0.1:0` (explicitly distinguished from live PostgreSQL/Redis/CropVision browser E2E).
- Resource Discipline: Runs one built Next.js app at a time (`farmer-web`, `operations-dashboard`, `institutional-console`, `research-workspace`) to bound memory consumption.

## Covered Journeys (`BROWSER-01`–`BROWSER-12`)

- `BROWSER-01`: Farmer routes (`/`, `/farms`, `/scan`, `/advisor`, `/more`)
- `BROWSER-02`: Synthetic login on `/more?apiBase=...`, asserting `localStorage.length === 0`, `sessionStorage.length === 0`, and zero tokens in `document.cookie`
- `BROWSER-03`: Farmer `/farms` contract rendering
- `BROWSER-04`: Offline conflict/draft queueing
- `BROWSER-05`: Honest `NOT_TRAINED` CropVision UI on `/scan`
- `BROWSER-06`: Authorized Operations review queue & surveillance workbench routes
- `BROWSER-07`: Unauthorized login / `401` handling
- `BROWSER-08`: Account A → queue draft → Sign Out → Account B → Sync Now isolation check
- `BROWSER-09`: Loading, Empty, Error, and Demo state transitions on Operations `/` (original `UX-08`)
- `BROWSER-10`: Simulated offline toggle + safe recovery (original `E2E-07`)
- `BROWSER-11`: Focusable element count & labeled form inputs check
- `BROWSER-12`: `institutional-console` (`/`) and `research-workspace` (`/`, `/datasets`, `/evaluation`) routes + stale-copy absence

## Performance & Accessibility Honesty

- Navigation Timing (`domContentLoadedEventEnd`, `loadEventEnd`, `resource_count`) is captured from `performance.getEntriesByType`.
- Field Core Web Vitals (LCP/CLS/INP from real users) and formal WCAG 2.1 AA conformance are **NOT** claimed.
