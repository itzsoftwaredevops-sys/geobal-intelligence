"""Monitoring domain models (3 required entities)."""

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


class GrowthRecord(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "growth_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    crop_cycle_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("crop_cycles.id", ondelete="CASCADE"), nullable=False
    )
    stage_code: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    stage_label: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    observed_height_cm: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    health_note: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    source: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="FARMER")
    recorded_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class PestReport(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "pest_reports"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    crop_cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("crop_cycles.id", ondelete="SET NULL"), nullable=True
    )
    pest_code: Mapped[str] = mapped_column(sa.String(80), nullable=False)
    incidence_level: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    count_per_plot: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    location: Mapped[Any | None] = mapped_column(GeoGeometry("POINT", 4326), nullable=True)
    reporter_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class FieldActivity(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "field_activities"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    crop_cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("crop_cycles.id", ondelete="SET NULL"), nullable=True
    )
    activity_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    input_details: Mapped[dict[str, Any]] = mapped_column(JSONType(), nullable=False, default=dict)
    performed_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    performed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
