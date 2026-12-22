"""Offline unit tests for satellite adapters, SCL cloud masking, indices, anomalies & RDP."""

from __future__ import annotations

from datetime import date

import httpx
import pytest
from app.adapters.satellite import (
    CopernicusSentinel2Adapter,
    FaoWaporAdapter,
    SatelliteProviderUnconfiguredError,
    SpectralBandSamples,
)
from app.services.geo_agro import (
    compute_spectral_indices_from_samples,
    evaluate_vegetation_anomaly,
)
from app.services.geospatial import (
    bboxes_intersect,
    extract_geometry_bbox,
    simplify_geojson_for_zoom,
)


def test_spectral_indices_math_dn_scaling_and_scl_masking() -> None:
    # 8 valid vegetation pixels (SCL=4/5) + 2 cloud/shadow pixels (SCL=8, 3) => 80% valid
    valid_n = 8
    samples_ref = SpectralBandSamples(
        b02=[0.04] * valid_n + [0.9, 0.02],
        b04=[0.06] * valid_n + [0.9, 0.02],
        b08=[0.48] * valid_n + [0.9, 0.02],
        b11=[0.18] * valid_n + [0.9, 0.02],
        scl=[4, 4, 4, 4, 5, 5, 4, 4, 8, 3],
    )
    res_ref = compute_spectral_indices_from_samples(samples_ref, cloud_cover_pct=12.0)
    assert res_ref.scl_quality_passed is True
    assert res_ref.valid_pixel_pct == 80.0
    assert abs(res_ref.indices["NDVI"].mean_val - 0.7778) < 0.001
    assert abs(res_ref.indices["EVI"].mean_val - 0.6818) < 0.001
    assert abs(res_ref.indices["NDWI"].mean_val - 0.4545) < 0.001

    # Standard Sentinel-2 L2A DN scaling (*10000) yields identical normalized indices
    samples_dn = SpectralBandSamples(
        b02=[400.0] * valid_n + [9000.0, 200.0],
        b04=[600.0] * valid_n + [9000.0, 200.0],
        b08=[4800.0] * valid_n + [9000.0, 200.0],
        b11=[1800.0] * valid_n + [9000.0, 200.0],
        scl=[4, 4, 4, 4, 5, 5, 4, 4, 9, 6],
    )
    res_dn = compute_spectral_indices_from_samples(samples_dn, cloud_cover_pct=10.0)
    assert res_dn.scl_quality_passed is True
    assert abs(res_dn.indices["NDVI"].mean_val - res_ref.indices["NDVI"].mean_val) < 0.001


def test_scl_quality_gates_reject_cloudy_or_low_valid_pixel_scenes() -> None:
    samples = SpectralBandSamples(
        b02=[0.04] * 10,
        b04=[0.06] * 10,
        b08=[0.48] * 10,
        b11=[0.18] * 10,
        scl=[4] * 10,
    )
    cloudy = compute_spectral_indices_from_samples(samples, cloud_cover_pct=45.0)
    assert cloudy.scl_quality_passed is False
    assert cloudy.indices == {}
    assert cloudy.rejection_reason is not None and "cloud cover" in cloudy.rejection_reason.lower()

    # 6 valid out of 10 => 60% < 70% threshold
    masked_samples = SpectralBandSamples(
        b02=[0.04] * 10,
        b04=[0.06] * 10,
        b08=[0.48] * 10,
        b11=[0.18] * 10,
        scl=[4] * 6 + [8, 9, 10, 3],
    )
    low_valid = compute_spectral_indices_from_samples(masked_samples, cloud_cover_pct=10.0)
    assert low_valid.scl_quality_passed is False
    assert low_valid.valid_pixel_pct == 60.0
    assert low_valid.indices == {}


def test_temporal_anomaly_evaluation() -> None:
    insufficient = evaluate_vegetation_anomaly(0.45, [0.72])
    assert insufficient.anomaly_flag is False
    assert insufficient.baseline_status == "INSUFFICIENT_HISTORY"

    normal = evaluate_vegetation_anomaly(0.70, [0.72, 0.74, 0.71])
    assert normal.anomaly_flag is False
    assert normal.baseline_status == "BASELINE_READY"

    drop = evaluate_vegetation_anomaly(0.45, [0.72, 0.74])
    assert drop.anomaly_flag is True
    assert drop.baseline_status == "BASELINE_READY"
    assert drop.delta is not None and drop.delta <= -0.15


def test_satellite_adapters_unconfigured_and_mock_transport() -> None:
    unconf_s2 = CopernicusSentinel2Adapter()
    assert unconf_s2.is_configured is False
    with pytest.raises(SatelliteProviderUnconfiguredError, match="PROVIDER_UNAVAILABLE"):
        unconf_s2.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 10))

    unconf_wapor = FaoWaporAdapter()
    assert unconf_wapor.is_configured is False
    with pytest.raises(SatelliteProviderUnconfiguredError, match="PROVIDER_UNAVAILABLE"):
        unconf_wapor.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 10))

    attempts = 0

    def stac_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, json={"error": "transient"})
        return httpx.Response(
            200,
            json={
                "features": [
                    {
                        "id": "S2A_TEST_20261205",
                        "bbox": [8.58, 11.99, 8.60, 12.01],
                        "properties": {
                            "datetime": "2026-12-05T10:15:00Z",
                            "eo:cloud_cover": 11.5,
                            "platform": "sentinel-2a",
                        },
                    }
                ]
            },
        )

    s2 = CopernicusSentinel2Adapter(
        max_retries=2,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(stac_handler),
        allow_unauthenticated_transport=True,
    )
    scenes = s2.search_scenes((8.58, 11.99, 8.60, 12.01), date(2026, 12, 1), date(2026, 12, 10))
    assert attempts == 2
    assert len(scenes) == 1
    assert scenes[0].scene_id == "S2A_TEST_20261205"
    assert "Contains modified Copernicus Sentinel data [2026]" in scenes[0].attribution

    wapor = FaoWaporAdapter(
        api_url="https://wapor.example.test",
        max_retries=0,
        retry_backoff_seconds=0.0,
        transport=httpx.MockTransport(
            lambda _r: httpx.Response(
                200,
                json={
                    "scenes": [
                        {
                            "scene_id": "WAPOR_01",
                            "acquired_at": "2026-12-06T00:00:00Z",
                            "cloud_cover_pct": 0.0,
                        }
                    ]
                },
            )
        ),
    )
    w_scenes = wapor.search_scenes((8.5, 11.9, 8.6, 12.1), date(2026, 12, 1), date(2026, 12, 10))
    assert len(w_scenes) == 1
    assert w_scenes[0].provider_name == "fao_wapor"


def test_bbox_helpers_and_rdp_simplification() -> None:
    pt_bbox = extract_geometry_bbox({"type": "Point", "coordinates": [8.59, 12.0]})
    assert pt_bbox is not None
    assert bboxes_intersect(pt_bbox, (8.58, 11.99, 8.60, 12.01)) is True
    assert bboxes_intersect(pt_bbox, (1.0, 1.0, 2.0, 2.0)) is False

    # Dense polygon along square perimeter should simplify down at low zoom while staying closed
    ring = (
        [[8.50 + i * 0.0005, 12.00] for i in range(20)]
        + [[8.51, 12.00 + i * 0.0005] for i in range(20)]
        + [[8.51 - i * 0.0005, 12.01] for i in range(20)]
        + [[8.50, 12.01 - i * 0.0005] for i in range(20)]
    )
    ring.append(ring[0])
    dense_poly = {"type": "Polygon", "coordinates": [ring]}

    simp = simplify_geojson_for_zoom(dense_poly, zoom=10.0)
    assert simp["type"] == "Polygon"
    simp_ring = simp["coordinates"][0]
    assert simp_ring[0] == simp_ring[-1]
    assert len(simp_ring) >= 4
    assert len(simp_ring) < len(ring)

    # High zoom leaves polygon untouched
    kept = simplify_geojson_for_zoom(dense_poly, zoom=15.0)
    assert len(kept["coordinates"][0]) == len(ring)
