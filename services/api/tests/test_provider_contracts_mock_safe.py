"""Network-isolated contract tests for Open-Meteo and Copernicus Sentinel-2 (Phase 22 P22-D)."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.satellite import (
    CopernicusSentinel2Adapter,
    SatelliteProviderError,
    SatelliteProviderUnconfiguredError,
)
from app.adapters.weather import OpenMeteoWeatherAdapter, WeatherProviderError
from app.services.agro_climate import ClimateUnavailableError, fetch_weather_with_fallback
from app.services.geo_agro import compute_spectral_indices_from_samples
from sqlalchemy.orm import Session

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "providers"


def _load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))  # type: ignore[no-any-return]


@pytest.fixture(autouse=True)
def _block_real_network_access() -> object:
    """Guarantee mocked contract tests can never reach real external endpoints."""

    def _deny(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Real external HTTP call attempted during mock-safe contract test!")

    with patch.object(httpx.HTTPTransport, "handle_request", side_effect=_deny):
        yield


def test_open_meteo_valid_missing_fields_and_invalid_timestamp_fixtures() -> None:
    valid_payload = _load_fixture("open_meteo_valid_forecast.json")
    adapter_ok = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=valid_payload)),
    )
    res = adapter_ok.fetch_forecast(lat=12.004, lon=8.524, days=3)
    assert res.provider_name == "open_meteo"
    assert res.latitude == 12.0
    assert res.longitude == 8.52
    assert "Open-Meteo.com" in res.attribution
    assert res.retrieved_at.tzinfo is not None
    assert len(res.daily) == 3
    assert res.soil_moisture_available is True

    # Missing fields become None rather than fabricated zeroes
    missing_payload = _load_fixture("open_meteo_missing_fields.json")
    adapter_missing = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=missing_payload)),
    )
    res_m = adapter_missing.fetch_forecast(lat=12.0, lon=8.5, days=2)
    assert len(res_m.daily) == 2
    assert res_m.daily[0].rainfall_mm is None
    assert res_m.daily[1].temp_min_c is None
    assert res_m.daily[1].rainfall_mm == 1.5
    assert res_m.soil_moisture_available is False

    # Invalid ISO timestamp rejected honestly
    bad_ts = _load_fixture("open_meteo_invalid_timestamp.json")
    adapter_ts = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=bad_ts)),
    )
    with pytest.raises(WeatherProviderError, match="Invalid date token"):
        adapter_ts.fetch_forecast(lat=12.0, lon=8.5, days=1)


def test_invalid_coordinates_and_date_ranges_fail_without_http() -> None:
    calls = 0

    def _never_called(_req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json={})

    weather = OpenMeteoWeatherAdapter(
        max_retries=0, transport=httpx.MockTransport(_never_called)
    )
    for bad_lat, bad_lon in [(91.0, 0.0), (-91.0, 0.0), (0.0, 181.0), (float("nan"), 8.5)]:
        with pytest.raises(WeatherProviderError):
            weather.fetch_forecast(lat=bad_lat, lon=bad_lon, days=2)
    with pytest.raises(WeatherProviderError, match="forecast_days"):
        weather.fetch_forecast(lat=12.0, lon=8.5, days=0)
    with pytest.raises(WeatherProviderError, match="end_date"):
        weather.fetch_history(
            lat=12.0, lon=8.5, start_date=date(2026, 12, 10), end_date=date(2026, 12, 1)
        )

    sat = CopernicusSentinel2Adapter(
        max_retries=0,
        transport=httpx.MockTransport(_never_called),
        allow_unauthenticated_transport=True,
    )
    for bad_bbox in [
        (9.0, 12.0, 8.0, 12.1),
        (-181.0, 0.0, 1.0, 1.0),
        (0.0, -91.0, 1.0, 1.0),
        (float("inf"), 0.0, 1.0, 1.0),
    ]:
        with pytest.raises(SatelliteProviderError):
            sat.search_scenes(bad_bbox, date(2026, 12, 1), date(2026, 12, 5))
    with pytest.raises(SatelliteProviderError, match="end_date"):
        sat.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 10), date(2026, 12, 1))
    with pytest.raises(SatelliteProviderError, match="max_cloud_cover_pct"):
        sat.search_scenes(
            (8.5, 11.9, 8.6, 12.1),
            date(2026, 12, 1),
            date(2026, 12, 5),
            max_cloud_cover_pct=120.0,
        )
    assert calls == 0


def test_copernicus_valid_empty_missing_metadata_and_cloud_cover() -> None:
    # Valid metadata + band samples -> SCL & NDVI computed cleanly
    valid = _load_fixture("copernicus_stac_valid.json")
    s2_ok = CopernicusSentinel2Adapter(
        max_retries=0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=valid)),
        allow_unauthenticated_transport=True,
    )
    scenes = s2_ok.search_scenes((8.5, 11.95, 8.62, 12.05), date(2026, 12, 1), date(2026, 12, 24))
    assert len(scenes) == 1
    assert scenes[0].cloud_cover_pct == 8.4
    assert scenes[0].band_samples is not None
    assert "Contains modified Copernicus Sentinel data [2026]" in scenes[0].attribution
    indices = compute_spectral_indices_from_samples(
        scenes[0].band_samples, cloud_cover_pct=scenes[0].cloud_cover_pct
    )
    assert indices.scl_quality_passed is True
    assert indices.valid_pixel_pct == 80.0

    # Empty response -> [] (never fabricated scenes)
    empty = _load_fixture("copernicus_stac_empty.json")
    s2_empty = CopernicusSentinel2Adapter(
        max_retries=0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=empty)),
        allow_unauthenticated_transport=True,
    )
    assert (
        s2_empty.search_scenes((8.5, 11.95, 8.62, 12.05), date(2026, 12, 1), date(2026, 12, 24))
        == []
    )

    # Missing datetime/id filtered out; missing bands/bbox preserved as None
    missing = _load_fixture("copernicus_stac_missing_metadata.json")
    s2_missing = CopernicusSentinel2Adapter(
        max_retries=0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=missing)),
        allow_unauthenticated_transport=True,
    )
    m_scenes = s2_missing.search_scenes(
        (8.5, 11.95, 8.62, 12.05), date(2026, 12, 1), date(2026, 12, 24)
    )
    assert len(m_scenes) == 1
    assert m_scenes[0].scene_id == "S2A_NO_BANDS_NO_BBOX_003"
    assert m_scenes[0].bbox is None
    assert m_scenes[0].band_samples is None

    # High cloud cover metadata preserved and rejected by SCL quality gate
    cloudy = _load_fixture("copernicus_stac_high_cloud.json")
    s2_cloudy = CopernicusSentinel2Adapter(
        max_retries=0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=cloudy)),
        allow_unauthenticated_transport=True,
    )
    c_scenes = s2_cloudy.search_scenes(
        (8.5, 11.95, 8.62, 12.05), date(2026, 12, 1), date(2026, 12, 24), max_cloud_cover_pct=90.0
    )
    assert len(c_scenes) == 1
    assert c_scenes[0].cloud_cover_pct == 78.5
    assert c_scenes[0].raster_object_key is None


def test_http_429_500_timeout_malformed_json_and_retry_exhaustion() -> None:
    # HTTP 429 retry exhaustion
    calls_429 = 0

    def _h429(_r: httpx.Request) -> httpx.Response:
        nonlocal calls_429
        calls_429 += 1
        return httpx.Response(429, json={"error": "rate limited"})

    w429 = OpenMeteoWeatherAdapter(
        max_retries=2, retry_backoff_seconds=0.0, transport=httpx.MockTransport(_h429)
    )
    with pytest.raises(WeatherProviderError, match="HTTP 429") as exc_429:
        w429.fetch_forecast(lat=12.0, lon=8.5, days=2)
    assert exc_429.value.retryable is True
    assert calls_429 == 3

    # HTTP 500 retry exhaustion on satellite adapter
    calls_500 = 0

    def _h500(_r: httpx.Request) -> httpx.Response:
        nonlocal calls_500
        calls_500 += 1
        return httpx.Response(500, json={"error": "server error"})

    s500 = CopernicusSentinel2Adapter(
        max_retries=1,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(_h500),
        allow_unauthenticated_transport=True,
    )
    with pytest.raises(SatelliteProviderError, match="HTTP 500") as exc_500:
        s500.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 5))
    assert exc_500.value.retryable is True
    assert calls_500 == 2

    # Timeout exhaustion
    def _timeout(_r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    w_to = OpenMeteoWeatherAdapter(
        max_retries=1, retry_backoff_seconds=0.0, transport=httpx.MockTransport(_timeout)
    )
    with pytest.raises(WeatherProviderError, match="ReadTimeout") as exc_to:
        w_to.fetch_forecast(lat=12.0, lon=8.5, days=2)
    assert exc_to.value.retryable is True

    # Malformed JSON is non-retryable
    s_bad = CopernicusSentinel2Adapter(
        max_retries=2,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=b"{broken")),
        allow_unauthenticated_transport=True,
    )
    with pytest.raises(SatelliteProviderError, match="Invalid JSON") as exc_bad:
        s_bad.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 5))
    assert exc_bad.value.retryable is False


def test_provider_unavailable_and_stale_cache_never_fabricate_data(db_session: Session) -> None:
    # Unconfigured satellite fails honestly
    with pytest.raises(SatelliteProviderUnconfiguredError, match="PROVIDER_UNAVAILABLE"):
        CopernicusSentinel2Adapter().search_scenes(
            (8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 5)
        )

    cache = InMemoryCacheAdapter()
    t0 = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
    valid_payload = _load_fixture("open_meteo_valid_forecast.json")
    ok_provider = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=valid_payload)),
    )
    down_provider = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(503)),
    )

    # Seed cache with valid response
    seeded = fetch_weather_with_fallback(
        providers=[ok_provider],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=3,
        fresh_ttl_seconds=300,
        stale_max_age_seconds=3600,
        now=t0,
    )
    assert seeded.is_stale is False

    # Past fresh TTL + upstream down -> stale cache warning explicitly flagged
    stale = fetch_weather_with_fallback(
        providers=[down_provider],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=3,
        fresh_ttl_seconds=300,
        stale_max_age_seconds=3600,
        now=t0 + timedelta(seconds=900),
    )
    assert stale.is_cached is True
    assert stale.is_stale is True
    assert stale.fallback_used is True
    assert stale.stale_reason is not None

    # Cold unseen coordinates + upstream down -> honest ClimateUnavailableError (zero fabrication)
    with pytest.raises(ClimateUnavailableError):
        fetch_weather_with_fallback(
            providers=[down_provider],
            cache=cache,
            db=db_session,
            lat=7.38,
            lon=3.95,
            data_type="FORECAST",
            days=3,
            now=t0,
        )
