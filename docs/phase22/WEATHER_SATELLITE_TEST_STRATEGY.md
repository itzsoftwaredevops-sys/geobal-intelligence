# Weather & Satellite Mock-Safe Test Strategy (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-D`
**Date:** 2026-12-24
**Test Suite:** [test_provider_contracts_mock_safe.py](../../services/api/tests/test_provider_contracts_mock_safe.py)
**Fixtures:** `tests/fixtures/providers/` (7 deterministic JSON fixtures)

---

## 1. Network-Isolation Guarantee

An `autouse=True` fixture patches `httpx.HTTPTransport.handle_request` to raise `AssertionError` immediately if any test attempts a real outbound HTTP request. All requests execute strictly through `httpx.MockTransport`.

## 2. Covered Scenarios (15/15)

| # | Scenario | Fixture / Transport | Verified Behavior |
| --- | --- | --- | --- |
| 1 | Valid weather response | `open_meteo_valid_forecast.json` | Parsed, coords rounded (`0.01°`), UTC `retrieved_at`, attribution present |
| 2 | Missing weather fields | `open_meteo_missing_fields.json` | Missing values stay `None` (no fabricated zeroes) |
| 3 | Invalid coordinates / bbox | Pre-flight guard (`calls == 0`) | Non-retryable error raised without HTTP call |
| 4 | Invalid timestamps | `open_meteo_invalid_timestamp.json` | `WeatherProviderError` (`Invalid date token`) |
| 5 | Empty satellite response | `copernicus_stac_empty.json` | Returns `[]` cleanly |
| 6 | Valid satellite metadata | `copernicus_stac_valid.json` | Scene ID, year-stamped Copernicus attribution, SCL/NDVI computed (`80%` valid) |
| 7 | Cloud-cover metadata | `copernicus_stac_high_cloud.json` | `cloud_cover_pct=78.5` preserved; rejected by SCL gate |
| 8 | Missing imagery metadata | `copernicus_stac_missing_metadata.json` | Invalid features skipped; missing bands/bbox stay `None` |
| 9 | HTTP 429 | `MockTransport` | Retried up to `max_retries`; raises `retryable=True` |
| 10 | HTTP 500 | `MockTransport` | Retried up to `max_retries`; raises `retryable=True` |
| 11 | Timeout | `httpx.ReadTimeout` | Retried up to `max_retries`; raises `retryable=True` |
| 12 | Malformed JSON | `b"{broken"` | Non-retryable `Invalid JSON` error |
| 13 | Provider unavailable | Unconfigured adapter / cold DB | Raises `SatelliteProviderUnconfiguredError` / `ClimateUnavailableError` |
| 14 | Stale cached data | `InMemoryCacheAdapter` + clock advance | `is_cached=True`, `is_stale=True`, `stale_reason` set |
| 15 | Retry exhaustion | Call counter assertions | Exact `max_retries + 1` attempts verified |

## 3. Explicit Limitation

Mocked contract tests validate parser robustness, retry/error handling, validation, and no-fabrication semantics. They do **not** prove live Open-Meteo/Copernicus reachability, credentials, latency, or commercial license approval (still pending Gate 10 / `AI-002` / `LEG-001`).
