"""Agriculture domain models (6 required entities)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    GUID,
    Base,
    GeoGeometry,
    JSONType,
    SimulatedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class Crop(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "crops"

    code: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    common_name: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    scientific_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    localized_names: Mapped[dict[str, str]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    active: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=True)


class Farm(UUIDPrimaryKeyMixin, TimestampMixin, SimulatedMixin, Base):
    __tablename__ = "farms"
    __table_args__ = (sa.Index("ix_farms_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    admin_region: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    centroid: Mapped[Any | None] = mapped_column(GeoGeometry("POINT", 4326), nullable=True)
    total_area_ha: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class Field(UUIDPrimaryKeyMixin, TimestampMixin, SimulatedMixin, Base):
    __tablename__ = "fields"
    __table_args__ = (sa.Index("ix_fields_org_farm", "organization_id", "farm_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    boundary: Mapped[Any | None] = mapped_column(GeoGeometry("POLYGON", 4326), nullable=True)
    location_point: Mapped[Any | None] = mapped_column(GeoGeometry("POINT", 4326), nullable=True)
    computed_area_ha: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    soil_type: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    irrigation_type: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)


class CropCycle(UUIDPrimaryKeyMixin, TimestampMixin, SimulatedMixin, Base):
    __tablename__ = "crop_cycles"
    __table_args__ = (sa.Index("ix_crop_cycles_org_field", "organization_id", "field_id"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    crop_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("crops.id", ondelete="RESTRICT"), nullable=False
    )
    variety: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    planting_date: Mapped[date] = mapped_column(sa.Date(), nullable=False)
    expected_harvest_date: Mapped[date | None] = mapped_column(sa.Date(), nullable=True)
    actual_harvest_date: Mapped[date | None] = mapped_column(sa.Date(), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="ACTIVE")
    yield_kg: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)


class CropCalendar(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "crop_calendars"
    __table_args__ = (
        sa.Index("ix_crop_calendars_country_crop", "country_code", "crop_id"),
    )

    country_code: Mapped[str] = mapped_column(sa.String(2), nullable=False)
    region: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    crop_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("crops.id", ondelete="CASCADE"), nullable=False
    )
    stage_code: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    stage_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    start_day_offset: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    end_day_offset: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    guidance_ref: Mapped[str | None] = mapped_column(sa.String(200), nullable=True)
    source_attribution: Mapped[str] = mapped_column(sa.Text(), nullable=False, default="")


class FarmMembership(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "farm_memberships"
    __table_args__ = (
        sa.UniqueConstraint("farm_id", "user_id", name="uq_farm_memberships_farm_user"),
    )

    farm_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    access_level: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="MANAGER")
    granted_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
