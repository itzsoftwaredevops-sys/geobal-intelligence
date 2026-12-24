# External Data Provider Contracts & Governance (Phase 22 Track A)

**Project:** GEOBAL INTELLIGENCE
**Workstream:** `P22-D`
**Date:** 2026-12-24
**Inspected Adapters:** [weather.py](../../services/api/app/adapters/weather.py), [satellite.py](../../services/api/app/adapters/satellite.py)
**Status:** Mock-safe contract verified offline; **live provider availability & commercial licensing NOT VERIFIED** (`AI-002`, `LEG-001` pending).

---

## 1. Provider Abstraction Summary

| Provider | Adapter | Transport & Auth | Retries & Timeouts | Outbound Privacy / Bounds | Attribution & License Note |
| --- | --- | --- | --- | --- | --- |
| **Open-Meteo** | `OpenMeteoWeatherAdapter` | `httpx.Client` (no API key in free tier) | `timeout=5.0s`, `max_retries=2`, linear backoff (`0.2s * attempt`); retries `429`, `5xx`, timeout/network only | Rounds coords to `0.01°` (~1.1 km) to protect plot privacy; finite WGS84 bounds, `forecast_days` `1..16`, `end_date >= start_date` | `Weather data by Open-Meteo.com (CC BY 4.0)` — **commercial use requires paid license** |
| **Secondary Weather** | `SecondaryHttpWeatherAdapter` | `httpx.Client` (`Bearer` token) | `timeout=5.0s`, `max_retries=1` | Same coordinate rounding & validation | Governed by org agreement |
| **Copernicus Sentinel-2 L2A** | `CopernicusSentinel2Adapter` | `httpx.Client` STAC POST (`client_id`/`client_secret`) | `timeout=8.0s`, `max_retries=2` | Finite WGS84 bbox (`min < max`), `end_date >= start_date`, `max_cloud_cover_pct` `0..100` | `Contains modified Copernicus Sentinel data [YYYY]` (free, open, attribution mandatory) |
| **FAO WaPOR** | `FaoWaporAdapter` | `httpx.Client` GET (`api_url`) | `timeout=8.0s`, `max_retries=1` | Same bbox/date/cloud validation | `CC BY-NC-SA 3.0 IGO` (**non-commercial restriction** — legal review required) |

## 2. Data Governance Rules

1. **Provenance & timestamps:** Every `WeatherSeriesResult` records `provider_name`, `attribution`, `license_note`, `data_type`, rounded coords, and UTC `retrieved_at`. Every `SatelliteScenePayload` records `provider_name`, `scene_id`, `sensor`, UTC `acquired_at`, `cloud_cover_pct`, `attribution`, and `is_simulated`.
2. **Cache freshness & stale warnings:** `fetch_weather_with_fallback` tracks `is_cached`, `is_stale`, `fallback_used`, and `stale_reason` across fresh TTL → stale cache → persisted DB fallback.
3. **No fabricated recommendations:** Missing weather fields remain `None` (never defaulted to `0`). Empty satellite results return `[]`. Outages raise `ClimateUnavailableError` or `SatelliteProviderUnconfiguredError`. High cloud cover (`>= 40%`) or low valid SCL pixel percentage (`< 70%`) fails quality gating honestly.
4. **Offline behavior:** Frontend offline sync queues mutations locally while displaying stale-data indicators; cached weather remains read-only with explicit age markers.
5. **Licensing clearance:** Commercial terms for Open-Meteo, Copernicus attribution, and FAO WaPOR NC restrictions require formal legal sign-off (`AI-002` / `LEG-001`, `PENDING_OWNER_DECISION`).
