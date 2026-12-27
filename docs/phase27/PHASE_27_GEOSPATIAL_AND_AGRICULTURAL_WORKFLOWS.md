# GEOBAL INTELLIGENCE — Geospatial & Agricultural Workflows (`27D`)

- **Coordinate & Geometry Validation (`packages/shared-types/src/apiClient.ts`):**
  - `validateCoordinates(lon, lat)`: rejects non-finite values and enforces `[-180, 180]` longitude, `[-90, 90]` latitude (`[lon, lat]` GeoJSON order).
  - `validateGeoJsonGeometry(geometry)`: allows `Point` and closed `Polygon` rings only, enforcing `MAX_GEOJSON_VERTICES = 500`.
  - `GeobalApiClient.createField()` validates optional `boundary` before transmitting.
- **Backend Verification:** `test_phase27_product_workflows.py` confirms valid fictional Kano point accepted (`201`), out-of-range coordinates rejected (`400`/`422`), and invalid `bbox=181,0,185,5` rejected (`400`).
- **External Providers:** Live Open-Meteo, Copernicus Sentinel-2, FAO WaPOR, geocoding, and commercial map-tile APIs remain **INACTIVE** (`external_provider_activations = 0`). No real farmer GPS coordinates were collected.
