"""GeoAgro spectral processing, SCL cloud masking, anomaly detection & persistence."""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.adapters.satellite import SatelliteScenePayload, SpectralBandSamples
from app.db.models import SatelliteObservation, VegetationIndex
from app.services.geospatial import bbox_to_polygon_ewkt

DISCLAIMER_CODE = "ANOMALY_NOT_DISEASE_CONFIRMATION"
NON_DIAGNOSTIC_DISCLAIMER = (
    "Spectral vegetation indices (NDVI, EVI, NDWI) and temporal anomalies are non-specific "
    "crop stress indicators (drought, cloud shadow, nutrient deficit, late planting, soil "
    "background, weeds, or pests). They NEVER independently confirm crop disease."
)

# Sentinel-2 L2A Scene Classification Layer (SCL): 4 = Vegetation, 5 = Not Vegetated/Bare Soil.
# Masks out 0=No Data, 1=Saturated, 2=Dark, 3=Cloud Shadow, 6=Water, 7=Unclassified,
# 8=Cloud Med, 9=Cloud High, 10=Thin Cirrus, 11=Snow/Ice.
SCL_VALID_CLASSES: frozenset[int] = frozenset({4, 5})

INDEX_FORMULAS: dict[str, str] = {
    "NDVI": "(B08 - B04) / (B08 + B04)",
    "EVI": "2.5 * (B08 - B04) / (B08 + 6 * B04 - 7.5 * B02 + 1)",
    "NDWI": "(B08 - B11) / (B08 + B11) [NDMI canopy water-content variant]",
}


@dataclass(frozen=True)
class IndexStats:
    index_type: str
    formula: str
    mean_val: float
    median_val: float
    min_val: float
    max_val: float
    valid_pixel_pct: float


@dataclass(frozen=True)
class SpectralProcessingResult:
    scl_quality_passed: bool
    valid_pixel_pct: float
    cloud_cover_pct: float
    rejection_reason: str | None
    indices: dict[str, IndexStats]


@dataclass(frozen=True)
class AnomalyEvaluation:
    anomaly_flag: bool
    baseline_status: str  # "BASELINE_READY" | "INSUFFICIENT_HISTORY"
    baseline_mean: float | None
    delta: float | None
    z_score: float | None
    note: str


@dataclass(frozen=True)
class SceneIngestOutcome:
    observation: SatelliteObservation
    indices: list[VegetationIndex]
    indices_created: int
    rejection_reason: str | None


def _normalize_reflectance(value: float) -> float | None:
    if not math.isfinite(value):
        return None
    scaled = value / 10000.0 if value > 1.5 else value
    if scaled < 0.0:
        return 0.0
    if scaled > 1.0:
        return 1.0
    return scaled


def _summarize(index_type: str, values: list[float], valid_pixel_pct: float) -> IndexStats | None:
    if not values:
        return None
    return IndexStats(
        index_type=index_type,
        formula=INDEX_FORMULAS[index_type],
        mean_val=round(sum(values) / len(values), 4),
        median_val=round(statistics.median(values), 4),
        min_val=round(min(values), 4),
        max_val=round(max(values), 4),
        valid_pixel_pct=valid_pixel_pct,
    )


def compute_spectral_indices_from_samples(
    samples: SpectralBandSamples,
    *,
    cloud_cover_pct: float,
    max_cloud_cover_pct: float = 40.0,
    min_valid_pixel_pct: float = 70.0,
) -> SpectralProcessingResult:
    """Apply SCL cloud masking and compute NDVI, EVI, and NDWI zonal statistics."""
    n = len(samples.scl)
    if n == 0 or any(
        len(arr) != n for arr in (samples.b02, samples.b04, samples.b08, samples.b11)
    ):
        raise ValueError("Band sample arrays (b02, b04, b08, b11, scl) must be non-empty & equal.")

    valid_count = 0
    ndvi_vals: list[float] = []
    evi_vals: list[float] = []
    ndwi_vals: list[float] = []

    for i in range(n):
        if samples.scl[i] not in SCL_VALID_CLASSES:
            continue
        b02 = _normalize_reflectance(samples.b02[i])
        b04 = _normalize_reflectance(samples.b04[i])
        b08 = _normalize_reflectance(samples.b08[i])
        b11 = _normalize_reflectance(samples.b11[i])
        if b02 is None or b04 is None or b08 is None or b11 is None:
            continue
        valid_count += 1

        ndvi_denom = b08 + b04
        if abs(ndvi_denom) >= 1e-6:
            ndvi_vals.append(max(-1.0, min(1.0, (b08 - b04) / ndvi_denom)))

        evi_denom = b08 + 6.0 * b04 - 7.5 * b02 + 1.0
        if abs(evi_denom) >= 1e-6:
            evi_vals.append(max(-1.0, min(1.5, 2.5 * (b08 - b04) / evi_denom)))

        ndwi_denom = b08 + b11
        if abs(ndwi_denom) >= 1e-6:
            ndwi_vals.append(max(-1.0, min(1.0, (b08 - b11) / ndwi_denom)))

    valid_pct = round((valid_count / n) * 100.0, 2)
    if cloud_cover_pct >= max_cloud_cover_pct:
        return SpectralProcessingResult(
            scl_quality_passed=False,
            valid_pixel_pct=valid_pct,
            cloud_cover_pct=cloud_cover_pct,
            rejection_reason=(
                f"Scene cloud cover ({cloud_cover_pct:.1f}%) meets or exceeds "
                f"limit ({max_cloud_cover_pct:.1f}%)."
            ),
            indices={},
        )
    if valid_pct < min_valid_pixel_pct:
        return SpectralProcessingResult(
            scl_quality_passed=False,
            valid_pixel_pct=valid_pct,
            cloud_cover_pct=cloud_cover_pct,
            rejection_reason=(
                f"Valid unmasked pixels ({valid_pct:.1f}%) below required "
                f"threshold ({min_valid_pixel_pct:.1f}%)."
            ),
            indices={},
        )

    indices: dict[str, IndexStats] = {}
    for code, vals in (("NDVI", ndvi_vals), ("EVI", evi_vals), ("NDWI", ndwi_vals)):
        stats = _summarize(code, vals, valid_pct)
        if stats is not None:
            indices[code] = stats

    return SpectralProcessingResult(
        scl_quality_passed=bool(indices),
        valid_pixel_pct=valid_pct,
        cloud_cover_pct=cloud_cover_pct,
        rejection_reason=None if indices else "No valid denominators after SCL masking.",
        indices=indices,
    )


def evaluate_vegetation_anomaly(
    current_mean: float,
    prior_means: list[float],
) -> AnomalyEvaluation:
    """Detect significant temporal drops vs historical valid field baseline."""
    if len(prior_means) < 2:
        base_val = round(sum(prior_means) / len(prior_means), 4) if prior_means else None
        delta_val = round(current_mean - base_val, 4) if base_val is not None else None
        return AnomalyEvaluation(
            anomaly_flag=False,
            baseline_status="INSUFFICIENT_HISTORY",
            baseline_mean=base_val,
            delta=delta_val,
            z_score=None,
            note="At least 2 prior valid observations are required to establish a field baseline.",
        )

    baseline = sum(prior_means) / len(prior_means)
    delta = current_mean - baseline
    stdev = statistics.pstdev(prior_means)
    z_score: float | None = None
    if stdev >= 0.01:
        z_score = round(delta / stdev, 2)

    flagged = (delta <= -0.15) or (z_score is not None and z_score <= -2.0)
    note = (
        "Significant negative deviation from field baseline detected; investigate non-specific "
        "causes (drought, shadow, nutrients, planting delay, pests, or disease)."
        if flagged
        else "Within expected field baseline range."
    )
    return AnomalyEvaluation(
        anomaly_flag=flagged,
        baseline_status="BASELINE_READY",
        baseline_mean=round(baseline, 4),
        delta=round(delta, 4),
        z_score=z_score,
        note=note,
    )


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def ingest_satellite_scene(
    db: Session,
    *,
    field_id: UUID,
    scene: SatelliteScenePayload,
    max_cloud_cover_pct: float = 40.0,
    min_valid_pixel_pct: float = 70.0,
) -> SceneIngestOutcome:
    """Idempotently persist scene metadata and SCL-gated vegetation indices."""
    acquired = _ensure_utc(scene.acquired_at)
    bbox_ewkt = bbox_to_polygon_ewkt(scene.bbox) if scene.bbox is not None else None

    if scene.band_samples is not None:
        proc = compute_spectral_indices_from_samples(
            scene.band_samples,
            cloud_cover_pct=scene.cloud_cover_pct,
            max_cloud_cover_pct=max_cloud_cover_pct,
            min_valid_pixel_pct=min_valid_pixel_pct,
        )
    else:
        proc = SpectralProcessingResult(
            scl_quality_passed=False,
            valid_pixel_pct=0.0,
            cloud_cover_pct=scene.cloud_cover_pct,
            rejection_reason="No pixel band samples provided; scene metadata stored only.",
            indices={},
        )

    existing_obs = db.scalar(
        sa.select(SatelliteObservation).where(
            SatelliteObservation.field_id == field_id,
            SatelliteObservation.provider_name == scene.provider_name,
            SatelliteObservation.scene_id == scene.scene_id,
        )
    )
    if existing_obs is None:
        obs = SatelliteObservation(
            field_id=field_id,
            provider_name=scene.provider_name,
            scene_id=scene.scene_id,
            sensor=scene.sensor,
            acquired_at=acquired,
            cloud_cover_pct=scene.cloud_cover_pct,
            scl_quality_passed=proc.scl_quality_passed,
            raster_object_key=scene.raster_object_key,
            bbox=bbox_ewkt,
            attribution=scene.attribution,
            is_simulated=scene.is_simulated,
        )
        db.add(obs)
        db.flush()
    else:
        obs = existing_obs
        obs.cloud_cover_pct = scene.cloud_cover_pct
        obs.scl_quality_passed = proc.scl_quality_passed
        obs.attribution = scene.attribution
        if bbox_ewkt is not None:
            obs.bbox = bbox_ewkt
        if scene.raster_object_key is not None:
            obs.raster_object_key = scene.raster_object_key
        obs.is_simulated = scene.is_simulated
        db.flush()

    created_indices: list[VegetationIndex] = []
    indices_created = 0
    if proc.scl_quality_passed and proc.indices:
        for index_code, stats in proc.indices.items():
            already = db.scalar(
                sa.select(VegetationIndex).where(
                    VegetationIndex.satellite_observation_id == obs.id,
                    VegetationIndex.index_type == index_code,
                )
            )
            if already is not None:
                created_indices.append(already)
                continue

            prior_rows = db.scalars(
                sa.select(VegetationIndex.mean_val)
                .join(
                    SatelliteObservation,
                    VegetationIndex.satellite_observation_id == SatelliteObservation.id,
                )
                .where(
                    VegetationIndex.field_id == field_id,
                    VegetationIndex.index_type == index_code,
                    SatelliteObservation.scl_quality_passed.is_(True),
                    SatelliteObservation.acquired_at < acquired,
                    VegetationIndex.mean_val.is_not(None),
                )
            ).all()
            prior_means = [float(v) for v in prior_rows if v is not None]
            anomaly = evaluate_vegetation_anomaly(stats.mean_val, prior_means)

            idx_row = VegetationIndex(
                satellite_observation_id=obs.id,
                field_id=field_id,
                index_type=index_code,
                mean_val=stats.mean_val,
                median_val=stats.median_val,
                min_val=stats.min_val,
                max_val=stats.max_val,
                valid_pixel_pct=stats.valid_pixel_pct,
                anomaly_flag=anomaly.anomaly_flag,
                disclaimer_code=DISCLAIMER_CODE,
                computed_at=datetime.now(UTC),
            )
            db.add(idx_row)
            db.flush()
            created_indices.append(idx_row)
            indices_created += 1

    return SceneIngestOutcome(
        observation=obs,
        indices=created_indices,
        indices_created=indices_created,
        rejection_reason=proc.rejection_reason,
    )
