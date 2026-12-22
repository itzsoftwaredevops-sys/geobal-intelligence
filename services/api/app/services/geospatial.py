"""Pure-Python WGS-84 (EPSG:4326) GeoJSON validation, geodesic area, and EWKT conversion."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

EARTH_RADIUS_M = 6371007.1809
MAX_POLYGON_VERTICES = 2000
MAX_REVIEW_AREA_HA = 5000.0

_POINT_EWKT_RE = re.compile(
    r"^(?:SRID=4326;)?POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)$",
    re.IGNORECASE,
)
_POLY_EWKT_RE = re.compile(
    r"^(?:SRID=4326;)?POLYGON\s*\(\(\s*(.+?)\s*\)\)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class GeometryValidationResult:
    valid: bool
    geometry_type: str | None
    vertex_count: int
    computed_area_ha: float | None
    area_review_required: bool
    errors: list[str]


def _is_valid_coord_pair(coord: Any) -> tuple[float, float] | None:
    if not isinstance(coord, (list, tuple)) or len(coord) < 2:
        return None
    lon, lat = coord[0], coord[1]
    if isinstance(lon, bool) or isinstance(lat, bool):
        return None
    if not isinstance(lon, (int, float)) or not isinstance(lat, (int, float)):
        return None
    flon, flat = float(lon), float(lat)
    if not (math.isfinite(flon) and math.isfinite(flat)):
        return None
    if flon < -180.0 or flon > 180.0 or flat < -90.0 or flat > 90.0:
        return None
    return flon, flat


def _orient(
    p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]
) -> float:
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def _on_segment(
    p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]
) -> bool:
    eps = 1e-12
    return (
        min(p[0], r[0]) - eps <= q[0] <= max(p[0], r[0]) + eps
        and min(p[1], r[1]) - eps <= q[1] <= max(p[1], r[1]) + eps
    )


def _segments_intersect(
    a: tuple[float, float],
    b: tuple[float, float],
    c: tuple[float, float],
    d: tuple[float, float],
) -> bool:
    o1 = _orient(a, b, c)
    o2 = _orient(a, b, d)
    o3 = _orient(c, d, a)
    o4 = _orient(c, d, b)
    eps = 1e-12

    if ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and (
        (o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps)
    ):
        return True
    if abs(o1) <= eps and _on_segment(a, c, b):
        return True
    if abs(o2) <= eps and _on_segment(a, d, b):
        return True
    if abs(o3) <= eps and _on_segment(c, a, d):
        return True
    return bool(abs(o4) <= eps and _on_segment(c, b, d))


def _ring_is_self_intersecting(ring: list[tuple[float, float]]) -> bool:
    n_edges = len(ring) - 1
    if n_edges < 3:
        return True
    for i in range(n_edges):
        a, b = ring[i], ring[i + 1]
        for j in range(i + 1, n_edges):
            # Adjacent edges share a vertex; also skip first-last wrap pair
            if j == i + 1 or (i == 0 and j == n_edges - 1):
                continue
            c, d = ring[j], ring[j + 1]
            if _segments_intersect(a, b, c, d):
                return True
    return False


def compute_geodesic_area_hectares(ring: list[tuple[float, float]]) -> float:
    """Compute spherical-excess polygon area on WGS-84 authalic sphere in hectares."""
    if len(ring) < 4:
        return 0.0
    total = 0.0
    n = len(ring) - 1
    for i in range(n):
        lon1, lat1 = math.radians(ring[i][0]), math.radians(ring[i][1])
        lon2, lat2 = math.radians(ring[i + 1][0]), math.radians(ring[i + 1][1])
        total += (lon2 - lon1) * (2.0 + math.sin(lat1) + math.sin(lat2))
    area_m2 = abs(total) * (EARTH_RADIUS_M * EARTH_RADIUS_M) / 2.0
    return round(area_m2 / 10000.0, 4)


def validate_geojson_point(geojson: dict[str, Any]) -> GeometryValidationResult:
    errors: list[str] = []
    if geojson.get("type") != "Point":
        errors.append("Expected GeoJSON type 'Point'.")
        return GeometryValidationResult(False, None, 0, None, False, errors)

    pair = _is_valid_coord_pair(geojson.get("coordinates"))
    if pair is None:
        errors.append("Point coordinates must be finite [lon, lat] within EPSG:4326 bounds.")
        return GeometryValidationResult(False, "Point", 0, None, False, errors)

    return GeometryValidationResult(True, "Point", 1, None, False, [])


def validate_geojson_polygon(geojson: dict[str, Any]) -> GeometryValidationResult:
    errors: list[str] = []
    if geojson.get("type") != "Polygon":
        errors.append("Expected GeoJSON type 'Polygon'.")
        return GeometryValidationResult(False, None, 0, None, False, errors)

    coords = geojson.get("coordinates")
    if not isinstance(coords, list) or len(coords) == 0 or not isinstance(coords[0], list):
        errors.append("Polygon coordinates must contain at least one linear ring.")
        return GeometryValidationResult(False, "Polygon", 0, None, False, errors)

    raw_ring = coords[0]
    if len(raw_ring) < 4:
        errors.append("Polygon exterior ring must contain at least 4 coordinates.")
        return GeometryValidationResult(False, "Polygon", len(raw_ring), None, False, errors)

    if len(raw_ring) > MAX_POLYGON_VERTICES:
        errors.append(
            f"Polygon exterior ring exceeds maximum vertex limit ({MAX_POLYGON_VERTICES})."
        )
        return GeometryValidationResult(False, "Polygon", len(raw_ring), None, False, errors)

    ring: list[tuple[float, float]] = []
    for idx, pt in enumerate(raw_ring):
        pair = _is_valid_coord_pair(pt)
        if pair is None:
            errors.append(f"Invalid coordinate at vertex index {idx} (must be EPSG:4326).")
            return GeometryValidationResult(False, "Polygon", len(raw_ring), None, False, errors)
        ring.append(pair)

    if ring[0] != ring[-1]:
        errors.append("Polygon exterior ring must be closed (first and last coordinate equal).")
        return GeometryValidationResult(False, "Polygon", len(ring), None, False, errors)

    # Check degenerate zero-length duplicate adjacent vertices
    for i in range(len(ring) - 1):
        if ring[i] == ring[i + 1]:
            errors.append(f"Degenerate duplicate vertex detected at index {i}.")
            return GeometryValidationResult(False, "Polygon", len(ring), None, False, errors)

    if _ring_is_self_intersecting(ring):
        errors.append("Polygon exterior ring is self-intersecting.")
        return GeometryValidationResult(False, "Polygon", len(ring), None, False, errors)

    area_ha = compute_geodesic_area_hectares(ring)
    if area_ha <= 0.0:
        errors.append("Polygon encloses zero geodesic area.")
        return GeometryValidationResult(False, "Polygon", len(ring), 0.0, False, errors)

    return GeometryValidationResult(
        valid=True,
        geometry_type="Polygon",
        vertex_count=len(ring),
        computed_area_ha=area_ha,
        area_review_required=area_ha > MAX_REVIEW_AREA_HA,
        errors=[],
    )


def validate_geojson_geometry(geojson: dict[str, Any]) -> GeometryValidationResult:
    geom_type = geojson.get("type")
    if geom_type == "Point":
        return validate_geojson_point(geojson)
    if geom_type == "Polygon":
        return validate_geojson_polygon(geojson)
    return GeometryValidationResult(
        valid=False,
        geometry_type=str(geom_type) if geom_type is not None else None,
        vertex_count=0,
        computed_area_ha=None,
        area_review_required=False,
        errors=["Only GeoJSON 'Point' and 'Polygon' geometries are supported."],
    )


def geometry_to_ewkt(geojson: dict[str, Any]) -> str:
    """Serialize validated GeoJSON Point/Polygon to EPSG:4326 EWKT."""
    if geojson["type"] == "Point":
        lon, lat = float(geojson["coordinates"][0]), float(geojson["coordinates"][1])
        return f"SRID=4326;POINT({lon:.7f} {lat:.7f})"
    if geojson["type"] == "Polygon":
        ring = geojson["coordinates"][0]
        pairs = ", ".join(f"{float(pt[0]):.7f} {float(pt[1]):.7f}" for pt in ring)
        return f"SRID=4326;POLYGON(({pairs}))"
    raise ValueError(f"Unsupported geometry type for EWKT: {geojson.get('type')}")


def ewkt_to_geojson(value: Any) -> dict[str, Any] | None:
    """Convert stored EWKT string (SQLite/text) back to GeoJSON dict."""
    if value is None:
        return None
    text = str(value).strip()
    m_pt = _POINT_EWKT_RE.match(text)
    if m_pt:
        return {
            "type": "Point",
            "coordinates": [float(m_pt.group(1)), float(m_pt.group(2))],
        }
    m_poly = _POLY_EWKT_RE.match(text)
    if m_poly:
        coords: list[list[float]] = []
        for token in m_poly.group(1).split(","):
            parts = token.strip().split()
            if len(parts) >= 2:
                coords.append([float(parts[0]), float(parts[1])])
        return {"type": "Polygon", "coordinates": [coords]}
    return None
