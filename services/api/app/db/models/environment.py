"""Environment domain models (4 required entities)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    GUID,
    Base,
    GeoGeometry,
    JSONType,
    SimulatedMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class WeatherObservation(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "weather_observations"
    __table_args__ = (
        sa.Index("ix_weather_loc_observed", "location_hash", "observed_at"),
    )

    location_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    location: Mapped[Any | None] = mapped_column(GeoGeometry("POINT", 4326), nullable=True)
    provider_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    data_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    temp_c: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    rainfall_mm: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    wind_speed_ms: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    soil_moisture: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    quality_flags: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False, default=dict)
    retrieved_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class SatelliteObservation(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "satellite_observations"
    __table_args__ = (
        sa.Index("ix_sat_obs_field_acquired", "field_id", "acquired_at"),
    )

    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    provider_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    scene_id: Mapped[str] = mapped_column(sa.String(160), nullable=False)
    sensor: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    cloud_cover_pct: Mapped[float] = mapped_column(sa.Float(), nullable=False)
    scl_quality_passed: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    raster_object_key: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    bbox: Mapped[Any | None] = mapped_column(GeoGeometry("POLYGON", 4326), nullable=True)
    attribution: Mapped[str] = mapped_column(sa.Text(), nullable=False, default="")


class VegetationIndex(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "vegetation_indices"
    __table_args__ = (
        sa.Index("ix_veg_idx_field_computed", "field_id", "computed_at"),
    )

    satellite_observation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("satellite_observations.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    index_type: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    mean_val: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    median_val: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    min_val: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    max_val: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    valid_pixel_pct: Mapped[float] = mapped_column(sa.Float(), nullable=False)
    anomaly_flag: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    disclaimer_code: Mapped[str] = mapped_column(
        sa.String(64), nullable=False, default="ANOMALY_NOT_DISEASE_CONFIRMATION"
    )
    computed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class EnvironmentalRecord(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "environmental_records"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    field_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="SET NULL"), nullable=True
    )
    record_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    source_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
