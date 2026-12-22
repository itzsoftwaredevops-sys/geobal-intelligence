# Geospatial Architecture (GEOBAL GeoAgro)

**Product:** GEOBAL INTELLIGENCE
**Version:** 0.1.0 (Phase 0 Baseline)
**Implementation Target:** Phase 4 (PostGIS boundaries) & Phase 8 (EO Ingestion & Indices)
**Last Updated:** 2026-12-22

---

## 1. Scientific & Privacy Guardrails

1. **Non-Diagnostic Vegetation Rule (Mandatory):** Spectral vegetation indices (NDVI, EVI, NDWI) and temporal anomalies are **non-specific crop stress indicators** (sensitive to drought, cloud shadow, nutrient deficit, late planting, soil background, weeds, or pests). **GeoAgro shall NEVER claim that a vegetation anomaly independently confirms crop disease.**
2. **Quality Before Interpretation:** No satellite scene may enter field trend charts without cloud masking and valid-pixel percentage checks.
3. **Geospatial Privacy:** Exact farm polygons and GPS centroids are **Tier 3 Sensitive Data**. Public or macro institutional views on GEOBAL COMMAND must aggregate to administrative units / hexagonal grids (e.g., H3) meeting minimum k-anonymity thresholds (see [Privacy Policy Requirements](../security/PRIVACY_POLICY_REQUIREMENTS.md)).

---

## 2. Geometry Ingestion & PostGIS Validation

- Coordinate Reference System: `EPSG:4326` (WGS 84) for API exchange and storage.
- Accepted field geometry types: `Point` (for smallholders unable to walk boundaries immediately) and `Polygon` (preferred for satellite monitoring).
- Server-side validation checks on every write:
  1. Reject malformed GeoJSON, self-intersecting rings (or sanitize via `ST_MakeValid` only with user confirmation), coordinates outside `[-180..180, -90..90]`, and excessively dense vertices (simplify tolerance guard to prevent DoS).
  2. Enforce reasonable field area bounds (flag unusually large polygons > 5,000 ha for admin review).
  3. Compute geodesic area in hectares via `ST_Area(boundary::geography) / 10000.0`.
  4. Prevent duplicate/suspicious cross-tenant overlap disclosures (never expose another organization's farm geometry in validation error messages).

---

## 3. Satellite Provider Adapter Pipeline

All Earth Observation sources sit behind a `SatelliteProvider` adapter interface:

- **Primary Target:** **Copernicus Sentinel-2 L2A** (10 m visible/NIR bands `B02/B03/B04/B08`, 20 m SWIR/red-edge/SCL `B11/SCL`) via STAC API / Copernicus Data Space Ecosystem (requires free/registered account credentials stored in env secrets — **not configured in Phase 0**).
- **Secondary / Complementary:** **FAO WaPOR** (evapotranspiration, biomass, water productivity where licensed/accessible).
- **Offline / No-Credential Mode:** Return explicit `PROVIDER_UNAVAILABLE` / `DEGRADED` status or labeled `SIMULATED` fixture layers strictly in demo environments. Never present cached or simulated rasters as current observations.

### Processing Pipeline (`services/geoagro` Worker)

```mermaid
flowchart LR
    A["Field Polygon (PostGIS)"] --> B["Query STAC Catalog (BBox + Date Window)"]
    B --> C["Filter Scene Cloud Cover (< 40%)"]
    C --> D["Read COG Windows (Rasterio / GDAL)"]
    D --> E["Apply SCL Cloud & Shadow Mask"]
    E --> F{"Valid Pixels >= 70%?"}
    F -- "No" --> G["Store Scene Metadata Only (scl_quality_passed = false)"]
    F -- "Yes" --> H["Compute NDVI, EVI, NDWI Zonal Stats"]
    H --> I["Store in vegetation_indices + Anomaly Score"]
    I --> J["Attach Non-Diagnostic Disclaimer & Attribution"]
```

---

## 4. Spectral Index Definitions

Computed from surface reflectance bands (with invalid/cloud/shadow/saturated/water SCL classes masked out):

- **NDVI** (Normalized Difference Vegetation Index): `(B08 - B04) / (B08 + B04)` — bounded `[-1.0, 1.0]`. Primary canopy greenness indicator.
- **EVI** (Enhanced Vegetation Index): `2.5 * (B08 - B04) / (B08 + 6 * B04 - 7.5 * B02 + 1)` — reduces soil/atmospheric noise in dense canopies.
- **NDWI** (Normalized Difference Water Index / Moisture proxy): `(B08 - B11) / (B08 + B11)` (NDMI variant for canopy water content; clearly labeled with exact band formula in metadata).

### Anomaly Detection Baseline
Compare a field's smoothed index value against:
1. Its own historical baseline for the same crop & day-of-year (once ≥ 2 seasons exist).
2. De-identified nearby agro-ecological peer distribution (same crop, same window, k-anonymized).

Output always includes `valid_pixel_pct`, `cloud_cover_pct`, `sensor`, `acquired_at`, `attribution`, and `disclaimer_code = "ANOMALY_NOT_DISEASE_CONFIRMATION"`.

---

## 5. Low-Bandwidth Rendering (MapLibre GL JS)

- Use vector tiles / simplified GeoJSON (`ST_SimplifyPreserveTopology`) for zoom-out views.
- Stream only viewport bounding-box slices (`?bbox=...&zoom=...`) rather than dumping all org fields to the client.
- Support lightweight offline raster/vector map caches for Farmer field boundaries (noting live satellite layers require connectivity).
- Attribute Copernicus Sentinel-2 data (`Contains modified Copernicus Sentinel data [year]`) and basemap providers accurately on every map screen.
