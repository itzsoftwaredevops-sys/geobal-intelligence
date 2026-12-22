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


def extract_geometry_bbox(
    geojson: dict[str, Any] | None,
    *,
    point_buffer_deg: float = 0.001,
) -> tuple[float, float, float, float] | None:
    """Return clamped (min_lon, min_lat, max_lon, max_lat) bbox for Point or Polygon GeoJSON."""
    if geojson is None:
        return None
    geom_type = geojson.get("type")
    if geom_type == "Point":
        pair = _is_valid_coord_pair(geojson.get("coordinates"))
        if pair is None:
            return None
        lon, lat = pair
        return (
            max(-180.0, lon - point_buffer_deg),
            max(-90.0, lat - point_buffer_deg),
            min(180.0, lon + point_buffer_deg),
            min(90.0, lat + point_buffer_deg),
        )
    if geom_type == "Polygon":
        coords = geojson.get("coordinates")
        if not isinstance(coords, list) or not coords or not isinstance(coords[0], list):
            return None
        pairs = [_is_valid_coord_pair(pt) for pt in coords[0]]
        valid_pairs = [p for p in pairs if p is not None]
        if not valid_pairs:
            return None
        lons = [p[0] for p in valid_pairs]
        lats = [p[1] for p in valid_pairs]
        return (
            max(-180.0, min(lons)),
            max(-90.0, min(lats)),
            min(180.0, max(lons)),
            min(90.0, max(lats)),
        )
    return None


def bbox_to_polygon_ewkt(bbox: tuple[float, float, float, float]) -> str:
    """Serialize (min_lon, min_lat, max_lon, max_lat) bbox as EPSG:4326 POLYGON EWKT."""
    min_lon, min_lat, max_lon, max_lat = bbox
    return (
        f"SRID=4326;POLYGON(({min_lon:.7f} {min_lat:.7f}, {max_lon:.7f} {min_lat:.7f}, "
        f"{max_lon:.7f} {max_lat:.7f}, {min_lon:.7f} {max_lat:.7f}, "
        f"{min_lon:.7f} {min_lat:.7f}))"
    )


def bboxes_intersect(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> bool:
    """Return True if two (min_lon, min_lat, max_lon, max_lat) bounding boxes overlap."""
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def _point_to_segment_distance(
    pt: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    if abs(dx) < 1e-12 and abs(dy) < 1e-12:
        return math.hypot(pt[0] - start[0], pt[1] - start[1])
    denom = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((pt[0] - start[0]) * dx + (pt[1] - start[1]) * dy) / denom))
    proj_x = start[0] + t * dx
    proj_y = start[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def _rdp_simplify(
    points: list[tuple[float, float]],
    tolerance: float,
) -> list[tuple[float, float]]:
    if len(points) <= 2:
        return list(points)
    start, end = points[0], points[-1]
    max_dist = -1.0
    max_idx = 0
    for idx in range(1, len(points) - 1):
        dist = _point_to_segment_distance(points[idx], start, end)
        if dist > max_dist:
            max_dist = dist
            max_idx = idx
    if max_dist > tolerance:
        left = _rdp_simplify(points[: max_idx + 1], tolerance)
        right = _rdp_simplify(points[max_idx:], tolerance)
        return left[:-1] + right
    return [start, end]


def simplify_geojson_for_zoom(geojson: dict[str, Any], zoom: float) -> dict[str, Any]:
    """Simplify Polygon rings via RDP when zoom < 13 while preserving ring closure."""
    if geojson.get("type") != "Polygon" or zoom >= 13.0:
        return geojson
    coords = geojson.get("coordinates")
    if not isinstance(coords, list) or not coords or not isinstance(coords[0], list):
        return geojson
    raw_ring = [_is_valid_coord_pair(pt) for pt in coords[0]]
    ring = [p for p in raw_ring if p is not None]
    if len(ring) <= 5:
        return geojson

    tolerance = 0.0002 * (2.0 ** max(0.0, 13.0 - zoom))
    open_pts = ring[:-1] if ring[0] == ring[-1] else ring
    simplified = _rdp_simplify(open_pts, tolerance)
    if len(simplified) < 3:
        # Preserve minimal valid triangle from spread vertices if aggressive zoom collapses ring
        step = max(1, len(open_pts) // 3)
        simplified = [open_pts[0], open_pts[step], open_pts[min(2 * step, len(open_pts) - 1)]]
    closed = simplified + [simplified[0]]
    return {
        "type": "Polygon",
        "coordinates": [[[round(p[0], 7), round(p[1], 7)] for p in closed]],
    }

