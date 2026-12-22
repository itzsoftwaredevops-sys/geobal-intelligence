"""Offline unit tests for weather adapters, retries, fallback caching, indicators & safety."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from app.adapters.cache import InMemoryCacheAdapter
from app.adapters.weather import (
    DailyWeatherPoint,
    OpenMeteoWeatherAdapter,
    SecondaryHttpWeatherAdapter,
    WeatherProviderError,
    WeatherSeriesResult,
)
from app.core.schemas import ClimateRiskLevel, ProvenanceClass
from app.services.agro_climate import (
    ClimateUnavailableError,
    compute_climate_indicators,
    fetch_weather_with_fallback,
)
from app.services.plant_health import validate_recommendation_safety
from sqlalchemy.orm import Session


def _open_meteo_payload(dates: list[str], *, corrupt_bounds: bool = False) -> dict[str, object]:
    return {
        "daily": {
            "time": dates,
            "temperature_2m_min": [22.0 for _ in dates],
            "temperature_2m_max": [999.0 if corrupt_bounds else 36.5 for _ in dates],
            "temperature_2m_mean": [29.0 for _ in dates],
            "relative_humidity_2m_mean": [150.0 if corrupt_bounds else 82.0 for _ in dates],
            "precipitation_sum": [0.0 for _ in dates],
            "wind_speed_10m_max": [4.5 for _ in dates],
        }
    }


def test_open_meteo_adapter_rounds_coords_sanitizes_bounds_and_retries() -> None:
    seen_params: dict[str, str] = {}
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        seen_params.update(dict(request.url.params))
        if attempts == 1:
            raise httpx.ReadTimeout("simulated transient timeout")
        payload = _open_meteo_payload(["2026-12-22", "2026-12-23"], corrupt_bounds=True)
        return httpx.Response(200, json=payload)

    adapter = OpenMeteoWeatherAdapter(
        timeout_seconds=1.0,
        max_retries=2,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    res = adapter.fetch_forecast(lat=12.0023456, lon=8.5919876, days=2)

    assert attempts == 2
    assert seen_params["latitude"] == "12.0"
    assert seen_params["longitude"] == "8.59"
    assert "Open-Meteo.com" in res.attribution
    assert res.soil_moisture_available is False
    assert len(res.daily) == 2
    assert res.daily[0].temp_max_c is None
    assert res.daily[0].humidity_pct is None
    assert "temp_max_c" in res.daily[0].quality_flags["out_of_bounds"]
    assert "humidity_pct" in res.daily[0].quality_flags["out_of_bounds"]


def test_provider_failover_stale_cache_db_fallback_and_honest_outage(
    db_session: Session,
) -> None:
    cache = InMemoryCacheAdapter()
    t0 = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)

    def fail_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "upstream down"})

    def secondary_ok(_request: httpx.Request) -> httpx.Response:
        body = {
            "provider": "nimet_mock",
            "attribution": "Secondary Mock Met",
            "daily": [
                {
                    "date": "2026-12-22",
                    "temp_min_c": 21.0,
                    "temp_max_c": 34.0,
                    "temp_mean_c": 27.5,
                    "humidity_pct": 55.0,
                    "rainfall_mm": 0.0,
                    "wind_speed_ms": 3.2,
                    "soil_moisture": 0.18,
                }
            ],
        }
        return httpx.Response(200, json=body)

    failing_primary = OpenMeteoWeatherAdapter(
        max_retries=0, retry_backoff_seconds=0.0, transport=httpx.MockTransport(fail_handler)
    )
    ok_secondary = SecondaryHttpWeatherAdapter(
        base_url="https://secondary.example.test",
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(secondary_ok),
    )

    # 1. Failover to secondary succeeds live
    live = fetch_weather_with_fallback(
        providers=[failing_primary, ok_secondary],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=1,
        fresh_ttl_seconds=600,
        stale_max_age_seconds=3600,
        now=t0,
    )
    assert live.is_cached is False
    assert live.is_stale is False
    assert live.fallback_used is True
    assert live.series.provider_name == "nimet_mock"
    assert live.provenance_class == ProvenanceClass.FORECAST
    assert live.series.soil_moisture_available is True

    # 2. Within fresh TTL -> cache hit, NOT stale
    fresh_hit = fetch_weather_with_fallback(
        providers=[failing_primary],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=1,
        fresh_ttl_seconds=600,
        stale_max_age_seconds=3600,
        now=t0 + timedelta(seconds=120),
    )
    assert fresh_hit.is_cached is True
    assert fresh_hit.is_stale is False

    # 3. Past fresh TTL, inside stale window, providers down -> stale cache fallback
    stale_hit = fetch_weather_with_fallback(
        providers=[failing_primary],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=1,
        fresh_ttl_seconds=600,
        stale_max_age_seconds=3600,
        now=t0 + timedelta(seconds=1200),
    )
    assert stale_hit.is_cached is True
    assert stale_hit.is_stale is True
    assert stale_hit.fallback_used is True
    assert stale_hit.stale_reason is not None

    # 4. Past stale TTL (cold cache), providers down -> persisted DB fallback
    cache.close()
    db_fb = fetch_weather_with_fallback(
        providers=[failing_primary],
        cache=cache,
        db=db_session,
        lat=12.0,
        lon=8.5,
        data_type="FORECAST",
        days=1,
        fresh_ttl_seconds=600,
        stale_max_age_seconds=3600,
        now=t0 + timedelta(hours=2),
    )
    assert db_fb.is_cached is True
    assert db_fb.is_stale is True
    assert "persisted historical" in (db_fb.stale_reason or "")

    # 5. Unseen coordinates with all providers down -> honest ClimateUnavailableError
    with pytest.raises(ClimateUnavailableError):
        fetch_weather_with_fallback(
            providers=[failing_primary],
            cache=cache,
            db=db_session,
            lat=6.5,
            lon=3.4,
            data_type="FORECAST",
            days=1,
            now=t0,
        )


def test_open_meteo_non_retryable_4xx_and_malformed_json() -> None:
    calls = 0

    def bad_req(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(400, json={"error": "bad params"})

    adapter = OpenMeteoWeatherAdapter(
        max_retries=3, retry_backoff_seconds=0.0, transport=httpx.MockTransport(bad_req)
    )
    with pytest.raises(WeatherProviderError, match="HTTP 400"):
        adapter.fetch_history(
            lat=10.0, lon=7.0, start_date=date(2026, 12, 1), end_date=date(2026, 12, 2)
        )
    assert calls == 1

    bad_json = OpenMeteoWeatherAdapter(
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, content=b"{not-json")),
    )
    with pytest.raises(WeatherProviderError, match="Invalid JSON"):
        bad_json.fetch_forecast(lat=10.0, lon=7.0, days=2)

    _ = (json, WeatherSeriesResult)


def test_climate_indicators_crop_thresholds_and_recommendation_safety() -> None:
    start = date(2026, 12, 1)
    # 12 consecutive dry days at 36.5°C, high humidity on 4 days, windy peak
    dry_hot_hist = [
        DailyWeatherPoint(
            observed_date=start + timedelta(days=i),
            temp_min_c=23.0,
            temp_max_c=36.5,
            temp_mean_c=29.5,
            humidity_pct=84.0 if i < 4 else 55.0,
            rainfall_mm=0.0,
            wind_speed_ms=9.5 if i == 0 else 3.0,
            soil_moisture=None,
        )
        for i in range(10)
    ]
    dry_hot_fc = [
        DailyWeatherPoint(
            observed_date=start + timedelta(days=10 + i),
            temp_min_c=24.0,
            temp_max_c=36.5,
            temp_mean_c=30.0,
            humidity_pct=60.0,
            rainfall_mm=0.0,
            wind_speed_ms=4.0,
            soil_moisture=None,
        )
        for i in range(2)
    ]

    maize = compute_climate_indicators(
        history_points=dry_hot_hist,
        forecast_points=dry_hot_fc,
        crop_code="maize",
        stage_code="FLOWERING",
        soil_moisture_available=False,
    )
    sorghum = compute_climate_indicators(
        history_points=dry_hot_hist,
        forecast_points=dry_hot_fc,
        crop_code="sorghum",
        stage_code="VEGETATIVE",
        soil_moisture_available=False,
    )

    assert maize.heat_stress_days == 12
    assert maize.heat_risk_level == ClimateRiskLevel.CRITICAL
    assert maize.drought_risk_level == ClimateRiskLevel.CRITICAL
    assert maize.dry_spell_days == 12
    assert maize.soil_moisture_available is False
    assert "does NOT independently confirm crop disease" in maize.humidity_advisory_note

    # Sorghum threshold (38.0°C) keeps 36.5°C days at LOW heat risk.
    assert sorghum.heat_stress_days == 0
    assert sorghum.heat_risk_level == ClimateRiskLevel.LOW

    rec_codes = {r.code for r in maize.recommendations}
    assert "HEAT_STRESS_MITIGATION" in rec_codes
    assert "DRY_SPELL_MOISTURE_CONSERVATION" in rec_codes
    assert "HIGH_HUMIDITY_SCOUTING" in rec_codes
    assert "HIGH_WIND_FIELD_CAUTION" in rec_codes
    for rec in maize.recommendations:
        assert rec.safety_checked is True
        assert validate_recommendation_safety(rec.title, rec.body, "RULE_ENGINE").passed
