"""Tests for EPSG:4326 GeoJSON validation, geodesic area, DoS limits, and EWKT round-trip."""

from __future__ import annotations

from app.services.geospatial import (
    MAX_POLYGON_VERTICES,
    ewkt_to_geojson,
    geometry_to_ewkt,
    validate_geojson_point,
    validate_geojson_polygon,
)


def test_valid_point_and_ewkt_round_trip() -> None:
    pt = {"type": "Point", "coordinates": [8.5167, 12.0022]}
    res = validate_geojson_point(pt)
    assert res.valid is True
    ewkt = geometry_to_ewkt(pt)
    assert ewkt.startswith("SRID=4326;POINT(")
    restored = ewkt_to_geojson(ewkt)
    assert restored == pt


def test_point_out_of_bounds_rejected() -> None:
    assert validate_geojson_point({"type": "Point", "coordinates": [190.0, 10.0]}).valid is False
    assert validate_geojson_point({"type": "Point", "coordinates": [8.5, -95.0]}).valid is False


def test_valid_polygon_geodesic_area_and_ewkt() -> None:
    # ~111 m x ~111 m square near equator -> ~1.23 ha
    poly = {
        "type": "Polygon",
        "coordinates": [
            [
                [0.0, 0.0],
                [0.001, 0.0],
                [0.001, 0.001],
                [0.0, 0.001],
                [0.0, 0.0],
            ]
        ],
    }
    res = validate_geojson_polygon(poly)
    assert res.valid is True
    assert res.computed_area_ha is not None
    assert 1.15 <= res.computed_area_ha <= 1.35
    assert res.area_review_required is False
    restored = ewkt_to_geojson(geometry_to_ewkt(poly))
    assert restored == poly


def test_invalid_polygons_rejected() -> None:
    # Unclosed ring
    unclosed = {
        "type": "Polygon",
        "coordinates": [[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]],
    }
    assert validate_geojson_polygon(unclosed).valid is False

    # Bow-tie self-intersecting ring
    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [[0.0, 0.0], [1.0, 1.0], [1.0, 0.0], [0.0, 1.0], [0.0, 0.0]]
        ],
    }
    res = validate_geojson_polygon(bowtie)
    assert res.valid is False
    assert any("self-intersecting" in err for err in res.errors)

    # Excessively dense vertex DoS guard
    dense_ring = [[i * 0.0001, 0.0] for i in range(MAX_POLYGON_VERTICES + 5)]
    dense_ring.append(dense_ring[0])
    assert validate_geojson_polygon({"type": "Polygon", "coordinates": [dense_ring]}).valid is False


def test_large_polygon_flags_area_review_required() -> None:
    # 1 deg x 1 deg near equator -> ~1.23M ha (> 5000 ha)
    huge = {
        "type": "Polygon",
        "coordinates": [
            [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]]
        ],
    }
    res = validate_geojson_polygon(huge)
    assert res.valid is True
    assert res.area_review_required is True
