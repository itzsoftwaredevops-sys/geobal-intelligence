"""Replaceable weather provider abstraction with Open-Meteo and secondary HTTP adapters."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any, Literal, Protocol

import httpx

DataTypeKind = Literal["FORECAST", "HISTORICAL"]

_PHYSICAL_BOUNDS: dict[str, tuple[float, float]] = {
    "temp_c": (-65.0, 65.0),
    "humidity_pct": (0.0, 100.0),
    "rainfall_mm": (0.0, 1000.0),
    "wind_speed_ms": (0.0, 120.0),
    "soil_moisture": (0.0, 1.0),
}


class WeatherProviderError(RuntimeError):
    """Raised when a weather provider request fails or returns malformed data."""

    def __init__(self, provider_name: str, detail: str, *, retryable: bool = False) -> None:
        super().__init__(f"{provider_name}: {detail}")
        self.provider_name = provider_name
        self.detail = detail
        self.retryable = retryable


@dataclass(frozen=True)
class DailyWeatherPoint:
    observed_date: date
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    temp_mean_c: float | None = None
    humidity_pct: float | None = None
    rainfall_mm: float | None = None
    wind_speed_ms: float | None = None
    soil_moisture: float | None = None
    quality_flags: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class WeatherSeriesResult:
    provider_name: str
    attribution: str
    license_note: str
    data_type: DataTypeKind
    latitude: float
    longitude: float
    retrieved_at: datetime
    daily: list[DailyWeatherPoint]
    soil_moisture_available: bool = False


class WeatherProvider(Protocol):
    provider_name: str
    attribution: str
    license_note: str

    def fetch_forecast(self, lat: float, lon: float, days: int) -> WeatherSeriesResult: ...

    def fetch_history(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> WeatherSeriesResult: ...


def sanitize_weather_value(
    metric_kind: str,
    raw_value: Any,
    flags: dict[str, Any],
    field_label: str | None = None,
) -> float | None:
    """Validate finite numeric weather reading against physical bounds."""
    if raw_value is None or isinstance(raw_value, bool):
        return None
    if not isinstance(raw_value, (int, float)):
        oob = list(flags.get("invalid_type", []))
        oob.append(field_label or metric_kind)
        flags["invalid_type"] = oob
        return None
    val = float(raw_value)
    bounds = _PHYSICAL_BOUNDS[metric_kind]
    if not math.isfinite(val) or val < bounds[0] or val > bounds[1]:
        oob = list(flags.get("out_of_bounds", []))
        oob.append(field_label or metric_kind)
        flags["out_of_bounds"] = oob
        return None
    return round(val, 3)


def _validate_weather_coords(provider_name: str, lat: float, lon: float) -> tuple[float, float]:
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise WeatherProviderError(
            provider_name, "Coordinates must be finite numbers.", retryable=False
        )
    if lat < -90.0 or lat > 90.0 or lon < -180.0 or lon > 180.0:
        raise WeatherProviderError(
            provider_name,
            f"Coordinates out of WGS84 bounds: lat={lat}, lon={lon}.",
            retryable=False,
        )
    return round(lat, 2), round(lon, 2)


def _get_list_value(mapping: dict[str, Any], key: str, idx: int) -> Any:
    arr = mapping.get(key)
    if not isinstance(arr, list) or idx >= len(arr):
        return None
    return arr[idx]


def _http_get_json_with_retry(
    *,
    provider_name: str,
    url: str,
    params: dict[str, Any],
    headers: dict[str, str] | None,
    timeout_seconds: float,
    max_retries: int,
    retry_backoff_seconds: float,
    transport: httpx.BaseTransport | None,
) -> dict[str, Any]:
    last_error = "unknown error"
    last_retryable = True
    attempts = max(1, max_retries + 1)

    with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
        for attempt in range(attempts):
            try:
                response = client.get(url, params=params, headers=headers)
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                last_retryable = True
                if attempt + 1 < attempts and retry_backoff_seconds > 0:
                    time.sleep(retry_backoff_seconds * (attempt + 1))
                continue

            if response.status_code == 200:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise WeatherProviderError(
                        provider_name, "Invalid JSON payload received.", retryable=False
                    ) from exc
                if not isinstance(data, dict):
                    raise WeatherProviderError(
                        provider_name, "Unexpected JSON root type.", retryable=False
                    )
                return data

            if response.status_code == 429 or response.status_code >= 500:
                last_error = f"HTTP {response.status_code}"
                last_retryable = True
                if attempt + 1 < attempts and retry_backoff_seconds > 0:
                    time.sleep(retry_backoff_seconds * (attempt + 1))
                continue

            raise WeatherProviderError(
                provider_name,
                f"HTTP {response.status_code} client error.",
                retryable=False,
            )

    raise WeatherProviderError(provider_name, last_error, retryable=last_retryable)


class OpenMeteoWeatherAdapter:
    """Open-Meteo REST adapter rounding outbound coordinates to protect farmer plot privacy."""

    provider_name: str = "open_meteo"
    attribution: str = "Weather data by Open-Meteo.com (CC BY 4.0)"
    license_note: str = (
        "Open-Meteo non-commercial CC BY 4.0 default; commercial deployment requires "
        "a licensed Open-Meteo plan or national/commercial provider."
    )

    def __init__(
        self,
        *,
        forecast_url: str = "https://api.open-meteo.com/v1/forecast",
        archive_url: str = "https://archive-api.open-meteo.com/v1/archive",
        timeout_seconds: float = 5.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.forecast_url = forecast_url
        self.archive_url = archive_url
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._transport = transport

    def _parse_open_meteo_daily(
        self,
        payload: dict[str, Any],
        *,
        data_type: DataTypeKind,
        grid_lat: float,
        grid_lon: float,
    ) -> WeatherSeriesResult:
        daily = payload.get("daily")
        if not isinstance(daily, dict):
            raise WeatherProviderError(self.provider_name, "Missing 'daily' object in response.")
        times = daily.get("time")
        if not isinstance(times, list) or len(times) == 0:
            raise WeatherProviderError(self.provider_name, "Missing or empty 'daily.time' array.")

        points: list[DailyWeatherPoint] = []
        soil_seen = False
        for idx, raw_dt in enumerate(times):
            try:
                obs_date = date.fromisoformat(str(raw_dt))
            except ValueError as exc:
                raise WeatherProviderError(
                    self.provider_name, f"Invalid date token at index {idx}."
                ) from exc

            flags: dict[str, Any] = {}
            t_min = sanitize_weather_value(
                "temp_c", _get_list_value(daily, "temperature_2m_min", idx), flags, "temp_min_c"
            )
            t_max = sanitize_weather_value(
                "temp_c", _get_list_value(daily, "temperature_2m_max", idx), flags, "temp_max_c"
            )
            t_mean = sanitize_weather_value(
                "temp_c", _get_list_value(daily, "temperature_2m_mean", idx), flags, "temp_mean_c"
            )
            hum = sanitize_weather_value(
                "humidity_pct",
                _get_list_value(daily, "relative_humidity_2m_mean", idx),
                flags,
                "humidity_pct",
            )
            rain = sanitize_weather_value(
                "rainfall_mm",
                _get_list_value(daily, "precipitation_sum", idx),
                flags,
                "rainfall_mm",
            )
            wind = sanitize_weather_value(
                "wind_speed_ms",
                _get_list_value(daily, "wind_speed_10m_max", idx),
                flags,
                "wind_speed_ms",
            )
            soil = sanitize_weather_value(
                "soil_moisture",
                _get_list_value(daily, "soil_moisture_0_to_7cm_mean", idx),
                flags,
                "soil_moisture",
            )
            if soil is not None:
                soil_seen = True

            points.append(
                DailyWeatherPoint(
                    observed_date=obs_date,
                    temp_min_c=t_min,
                    temp_max_c=t_max,
                    temp_mean_c=t_mean,
                    humidity_pct=hum,
                    rainfall_mm=rain,
                    wind_speed_ms=wind,
                    soil_moisture=soil,
                    quality_flags=flags,
                )
            )

        return WeatherSeriesResult(
            provider_name=self.provider_name,
            attribution=self.attribution,
            license_note=self.license_note,
            data_type=data_type,
            latitude=grid_lat,
            longitude=grid_lon,
            retrieved_at=datetime.now(UTC),
            daily=points,
            soil_moisture_available=soil_seen,
        )

    def fetch_forecast(self, lat: float, lon: float, days: int) -> WeatherSeriesResult:
        grid_lat, grid_lon = _validate_weather_coords(self.provider_name, lat, lon)
        if days < 1 or days > 16:
            raise WeatherProviderError(
                self.provider_name,
                f"Invalid forecast_days={days} (must be 1..16).",
                retryable=False,
            )
        params: dict[str, Any] = {
            "latitude": grid_lat,
            "longitude": grid_lon,
            "daily": (
                "temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
                "relative_humidity_2m_mean,precipitation_sum,wind_speed_10m_max"
            ),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
            "forecast_days": days,
        }
        payload = _http_get_json_with_retry(
            provider_name=self.provider_name,
            url=self.forecast_url,
            params=params,
            headers=None,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        return self._parse_open_meteo_daily(
            payload, data_type="FORECAST", grid_lat=grid_lat, grid_lon=grid_lon
        )

    def fetch_history(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> WeatherSeriesResult:
        grid_lat, grid_lon = _validate_weather_coords(self.provider_name, lat, lon)
        if end_date < start_date:
            raise WeatherProviderError(
                self.provider_name, "end_date must be >= start_date.", retryable=False
            )
        params: dict[str, Any] = {
            "latitude": grid_lat,
            "longitude": grid_lon,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "daily": (
                "temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
                "relative_humidity_2m_mean,precipitation_sum,wind_speed_10m_max"
            ),
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        }
        payload = _http_get_json_with_retry(
            provider_name=self.provider_name,
            url=self.archive_url,
            params=params,
            headers=None,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        return self._parse_open_meteo_daily(
            payload, data_type="HISTORICAL", grid_lat=grid_lat, grid_lon=grid_lon
        )


class SecondaryHttpWeatherAdapter:
    """Optional normalized JSON adapter for national met agencies or commercial fallbacks."""

    provider_name: str = "secondary_http"
    attribution: str = "Secondary meteorological provider (configured endpoint)"
    license_note: str = (
        "Governed by organization's configured secondary weather provider agreement."
    )

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str = "",
        provider_name: str = "secondary_http",
        attribution: str | None = None,
        timeout_seconds: float = 5.0,
        max_retries: int = 1,
        retry_backoff_seconds: float = 0.2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.provider_name = provider_name
        if attribution:
            self.attribution = attribution
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._transport = transport

    def _headers(self) -> dict[str, str] | None:
        if not self._api_key:
            return None
        return {"Authorization": f"Bearer {self._api_key}"}

    def _parse_normalized(
        self,
        payload: dict[str, Any],
        *,
        data_type: DataTypeKind,
        grid_lat: float,
        grid_lon: float,
    ) -> WeatherSeriesResult:
        raw_daily = payload.get("daily")
        if not isinstance(raw_daily, list) or len(raw_daily) == 0:
            raise WeatherProviderError(
                self.provider_name, "Missing or empty 'daily' list in secondary response."
            )
        points: list[DailyWeatherPoint] = []
        soil_seen = False
        for idx, item in enumerate(raw_daily):
            if not isinstance(item, dict) or "date" not in item:
                raise WeatherProviderError(
                    self.provider_name, f"Malformed daily entry at index {idx}."
                )
            try:
                obs_date = date.fromisoformat(str(item["date"]))
            except ValueError as exc:
                raise WeatherProviderError(
                    self.provider_name, f"Invalid date at index {idx}."
                ) from exc

            flags: dict[str, Any] = {}
            soil = sanitize_weather_value(
                "soil_moisture", item.get("soil_moisture"), flags, "soil_moisture"
            )
            if soil is not None:
                soil_seen = True

            points.append(
                DailyWeatherPoint(
                    observed_date=obs_date,
                    temp_min_c=sanitize_weather_value(
                        "temp_c", item.get("temp_min_c"), flags, "temp_min_c"
                    ),
                    temp_max_c=sanitize_weather_value(
                        "temp_c", item.get("temp_max_c"), flags, "temp_max_c"
                    ),
                    temp_mean_c=sanitize_weather_value(
                        "temp_c", item.get("temp_mean_c"), flags, "temp_mean_c"
                    ),
                    humidity_pct=sanitize_weather_value(
                        "humidity_pct", item.get("humidity_pct"), flags, "humidity_pct"
                    ),
                    rainfall_mm=sanitize_weather_value(
                        "rainfall_mm", item.get("rainfall_mm"), flags, "rainfall_mm"
                    ),
                    wind_speed_ms=sanitize_weather_value(
                        "wind_speed_ms", item.get("wind_speed_ms"), flags, "wind_speed_ms"
                    ),
                    soil_moisture=soil,
                    quality_flags=flags,
                )
            )

        return WeatherSeriesResult(
            provider_name=str(payload.get("provider") or self.provider_name),
            attribution=str(payload.get("attribution") or self.attribution),
            license_note=self.license_note,
            data_type=data_type,
            latitude=grid_lat,
            longitude=grid_lon,
            retrieved_at=datetime.now(UTC),
            daily=points,
            soil_moisture_available=soil_seen,
        )

    def fetch_forecast(self, lat: float, lon: float, days: int) -> WeatherSeriesResult:
        grid_lat, grid_lon = _validate_weather_coords(self.provider_name, lat, lon)
        if days < 1 or days > 16:
            raise WeatherProviderError(
                self.provider_name,
                f"Invalid forecast_days={days} (must be 1..16).",
                retryable=False,
            )
        payload = _http_get_json_with_retry(
            provider_name=self.provider_name,
            url=f"{self.base_url}/forecast",
            params={"lat": grid_lat, "lon": grid_lon, "days": days},
            headers=self._headers(),
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        return self._parse_normalized(
            payload, data_type="FORECAST", grid_lat=grid_lat, grid_lon=grid_lon
        )

    def fetch_history(
        self, lat: float, lon: float, start_date: date, end_date: date
    ) -> WeatherSeriesResult:
        grid_lat, grid_lon = _validate_weather_coords(self.provider_name, lat, lon)
        if end_date < start_date:
            raise WeatherProviderError(
                self.provider_name, "end_date must be >= start_date.", retryable=False
            )
        payload = _http_get_json_with_retry(
            provider_name=self.provider_name,
            url=f"{self.base_url}/history",
            params={
                "lat": grid_lat,
                "lon": grid_lon,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            },
            headers=self._headers(),
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        return self._parse_normalized(
            payload, data_type="HISTORICAL", grid_lat=grid_lat, grid_lon=grid_lon
        )
