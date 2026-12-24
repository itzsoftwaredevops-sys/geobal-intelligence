"""Replaceable satellite Earth Observation provider adapters (Sentinel-2 STAC & FAO WaPOR)."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Protocol

import httpx


class SatelliteProviderError(RuntimeError):
    """Raised when an Earth Observation provider fails or returns malformed data."""

    def __init__(self, provider_name: str, detail: str, *, retryable: bool = False) -> None:
        super().__init__(f"{provider_name}: {detail}")
        self.provider_name = provider_name
        self.detail = detail
        self.retryable = retryable


class SatelliteProviderUnconfiguredError(SatelliteProviderError):
    """Raised honestly when required satellite provider credentials or URLs are unset."""


@dataclass(frozen=True)
class SpectralBandSamples:
    b02: list[float]
    b04: list[float]
    b08: list[float]
    b11: list[float]
    scl: list[int]


@dataclass(frozen=True)
class SatelliteScenePayload:
    provider_name: str
    scene_id: str
    sensor: str
    acquired_at: datetime
    cloud_cover_pct: float
    bbox: tuple[float, float, float, float] | None
    attribution: str
    raster_object_key: str | None = None
    band_samples: SpectralBandSamples | None = None
    is_simulated: bool = False


class SatelliteProvider(Protocol):
    provider_name: str
    attribution: str
    license_note: str

    @property
    def is_configured(self) -> bool: ...

    def search_scenes(
        self,
        bbox: tuple[float, float, float, float],
        start_date: date,
        end_date: date,
        max_cloud_cover_pct: float = 40.0,
    ) -> list[SatelliteScenePayload]: ...


def _validate_satellite_query(
    provider_name: str,
    bbox: tuple[float, float, float, float],
    start_date: date,
    end_date: date,
    max_cloud_cover_pct: float,
) -> None:
    if len(bbox) != 4 or not all(math.isfinite(v) for v in bbox):
        raise SatelliteProviderError(
            provider_name, "Invalid bbox: four finite coordinates required.", retryable=False
        )
    min_lon, min_lat, max_lon, max_lat = bbox
    if not (
        -180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0
    ):
        raise SatelliteProviderError(
            provider_name, f"Bounding box out of WGS84 bounds: {bbox}.", retryable=False
        )
    if end_date < start_date:
        raise SatelliteProviderError(
            provider_name, "end_date must be >= start_date.", retryable=False
        )
    if (
        not math.isfinite(max_cloud_cover_pct)
        or max_cloud_cover_pct < 0.0
        or max_cloud_cover_pct > 100.0
    ):
        raise SatelliteProviderError(
            provider_name,
            f"max_cloud_cover_pct out of bounds (0..100): {max_cloud_cover_pct}.",
            retryable=False,
        )


def _parse_iso_datetime(value: Any) -> datetime:
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _parse_bbox(raw: Any) -> tuple[float, float, float, float] | None:
    if not isinstance(raw, list) or len(raw) < 4:
        return None
    try:
        vals = (float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))
    except (TypeError, ValueError):
        return None
    return vals


def _parse_band_samples(raw: Any) -> SpectralBandSamples | None:
    if not isinstance(raw, dict):
        return None
    required = ("b02", "b04", "b08", "b11", "scl")
    if not all(isinstance(raw.get(k), list) for k in required):
        return None
    try:
        return SpectralBandSamples(
            b02=[float(v) for v in raw["b02"]],
            b04=[float(v) for v in raw["b04"]],
            b08=[float(v) for v in raw["b08"]],
            b11=[float(v) for v in raw["b11"]],
            scl=[int(v) for v in raw["scl"]],
        )
    except (TypeError, ValueError):
        return None


def _http_request_json(
    *,
    provider_name: str,
    method: str,
    url: str,
    json_body: dict[str, Any] | None,
    params: dict[str, Any] | None,
    headers: dict[str, str] | None,
    timeout_seconds: float,
    max_retries: int,
    retry_backoff_seconds: float,
    transport: httpx.BaseTransport | None,
) -> dict[str, Any]:
    attempts = max(1, max_retries + 1)
    last_error = "unknown error"
    last_retryable = True

    with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
        for attempt in range(attempts):
            try:
                response = client.request(
                    method, url, json=json_body, params=params, headers=headers
                )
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
                    raise SatelliteProviderError(
                        provider_name, "Invalid JSON payload received.", retryable=False
                    ) from exc
                if not isinstance(data, dict):
                    raise SatelliteProviderError(
                        provider_name, "Unexpected JSON root type.", retryable=False
                    )
                return data

            if response.status_code == 429 or response.status_code >= 500:
                last_error = f"HTTP {response.status_code}"
                last_retryable = True
                if attempt + 1 < attempts and retry_backoff_seconds > 0:
                    time.sleep(retry_backoff_seconds * (attempt + 1))
                continue

            raise SatelliteProviderError(
                provider_name,
                f"HTTP {response.status_code} client error.",
                retryable=False,
            )

    raise SatelliteProviderError(provider_name, last_error, retryable=last_retryable)


class CopernicusSentinel2Adapter:
    """Copernicus Sentinel-2 L2A STAC search adapter with honest unconfigured fallback."""

    provider_name: str = "copernicus_sentinel2"
    attribution: str = "Contains modified Copernicus Sentinel data"
    license_note: str = (
        "Copernicus Sentinel data (free, full and open access; attribution mandatory)."
    )

    def __init__(
        self,
        *,
        stac_url: str = "https://catalogue.dataspace.copernicus.eu/stac/search",
        client_id: str = "",
        client_secret: str = "",
        timeout_seconds: float = 8.0,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.2,
        transport: httpx.BaseTransport | None = None,
        allow_unauthenticated_transport: bool = False,
    ) -> None:
        self.stac_url = stac_url
        self._client_id = client_id
        self._client_secret = client_secret
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._transport = transport
        self._allow_unauth_transport = allow_unauthenticated_transport

    @property
    def is_configured(self) -> bool:
        has_creds = bool(self._client_id and self._client_secret)
        return has_creds or (self._transport is not None and self._allow_unauth_transport)

    def search_scenes(
        self,
        bbox: tuple[float, float, float, float],
        start_date: date,
        end_date: date,
        max_cloud_cover_pct: float = 40.0,
    ) -> list[SatelliteScenePayload]:
        _validate_satellite_query(
            self.provider_name, bbox, start_date, end_date, max_cloud_cover_pct
        )
        if not self.is_configured:
            raise SatelliteProviderUnconfiguredError(
                self.provider_name,
                "PROVIDER_UNAVAILABLE: Copernicus Sentinel-2 credentials are not configured.",
                retryable=False,
            )

        body: dict[str, Any] = {
            "collections": ["sentinel-2-l2a"],
            "bbox": [bbox[0], bbox[1], bbox[2], bbox[3]],
            "datetime": (
                f"{start_date.isoformat()}T00:00:00Z/{end_date.isoformat()}T23:59:59Z"
            ),
            "query": {"eo:cloud_cover": {"lt": max_cloud_cover_pct}},
            "limit": 20,
        }
        payload = _http_request_json(
            provider_name=self.provider_name,
            method="POST",
            url=self.stac_url,
            json_body=body,
            params=None,
            headers=None,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        features = payload.get("features")
        if not isinstance(features, list):
            raise SatelliteProviderError(
                self.provider_name, "Missing 'features' array in STAC search response."
            )

        scenes: list[SatelliteScenePayload] = []
        for feat in features:
            if not isinstance(feat, dict):
                continue
            scene_id = str(feat.get("id") or "").strip()
            props = feat.get("properties")
            if not scene_id or not isinstance(props, dict) or "datetime" not in props:
                continue
            try:
                acquired = _parse_iso_datetime(props["datetime"])
            except ValueError:
                continue
            cloud_raw = props.get("eo:cloud_cover", 100.0)
            try:
                cloud_pct = max(0.0, min(100.0, float(cloud_raw)))
            except (TypeError, ValueError):
                cloud_pct = 100.0
            attr = f"Contains modified Copernicus Sentinel data [{acquired.year}]"
            scenes.append(
                SatelliteScenePayload(
                    provider_name=self.provider_name,
                    scene_id=scene_id,
                    sensor=str(props.get("platform") or "Sentinel-2 L2A"),
                    acquired_at=acquired,
                    cloud_cover_pct=round(cloud_pct, 2),
                    bbox=_parse_bbox(feat.get("bbox")),
                    attribution=attr,
                    raster_object_key=None,
                    band_samples=_parse_band_samples(props.get("geobal_band_samples")),
                    is_simulated=bool(props.get("is_simulated", False)),
                )
            )
        return scenes


class FaoWaporAdapter:
    """Optional FAO WaPOR complementary Earth Observation adapter."""

    provider_name: str = "fao_wapor"
    attribution: str = (
        "FAO WaPOR — Water Productivity Open-access portal (CC BY-NC-SA 3.0 IGO)"
    )
    license_note: str = "FAO WaPOR CC BY-NC-SA 3.0 IGO attribution required."

    def __init__(
        self,
        *,
        api_url: str = "",
        timeout_seconds: float = 8.0,
        max_retries: int = 1,
        retry_backoff_seconds: float = 0.2,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_url = api_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self.api_url)

    def search_scenes(
        self,
        bbox: tuple[float, float, float, float],
        start_date: date,
        end_date: date,
        max_cloud_cover_pct: float = 40.0,
    ) -> list[SatelliteScenePayload]:
        _validate_satellite_query(
            self.provider_name, bbox, start_date, end_date, max_cloud_cover_pct
        )
        if not self.is_configured:
            raise SatelliteProviderUnconfiguredError(
                self.provider_name,
                "PROVIDER_UNAVAILABLE: FAO WaPOR API URL is not configured.",
                retryable=False,
            )
        payload = _http_request_json(
            provider_name=self.provider_name,
            method="GET",
            url=f"{self.api_url}/scenes",
            json_body=None,
            params={
                "bbox": f"{bbox[0]},{bbox[1]},{bbox[2]},{bbox[3]}",
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "max_cloud_cover_pct": max_cloud_cover_pct,
            },
            headers=None,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            retry_backoff_seconds=self.retry_backoff_seconds,
            transport=self._transport,
        )
        raw_scenes = payload.get("scenes")
        if not isinstance(raw_scenes, list):
            raise SatelliteProviderError(
                self.provider_name, "Missing 'scenes' list in WaPOR response."
            )
        out: list[SatelliteScenePayload] = []
        for item in raw_scenes:
            if (
                not isinstance(item, dict)
                or not item.get("scene_id")
                or not item.get("acquired_at")
            ):
                continue
            try:
                acquired = _parse_iso_datetime(item["acquired_at"])
            except ValueError:
                continue
            cloud_pct = max(0.0, min(100.0, float(item.get("cloud_cover_pct", 0.0))))
            out.append(
                SatelliteScenePayload(
                    provider_name=self.provider_name,
                    scene_id=str(item["scene_id"]),
                    sensor=str(item.get("sensor") or "FAO WaPOR"),
                    acquired_at=acquired,
                    cloud_cover_pct=round(cloud_pct, 2),
                    bbox=_parse_bbox(item.get("bbox")),
                    attribution=str(item.get("attribution") or self.attribution),
                    raster_object_key=item.get("raster_object_key"),
                    band_samples=_parse_band_samples(item.get("band_samples")),
                    is_simulated=bool(item.get("is_simulated", False)),
                )
            )
        return out
