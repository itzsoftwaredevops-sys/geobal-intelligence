"""Observations domain models (5 required entities)."""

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
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utc_now,
)


class Observation(UUIDPrimaryKeyMixin, TimestampMixin, SimulatedMixin, Base):
    __tablename__ = "observations"
    __table_args__ = (
        sa.Index("ix_observations_org_created", "organization_id", "created_at"),
        sa.UniqueConstraint(
            "organization_id",
            "client_idempotency_key",
            name="uq_observations_org_idempotency",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("farms.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    crop_cycle_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("crop_cycles.id", ondelete="SET NULL"), nullable=True
    )
    submitted_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    location: Mapped[Any | None] = mapped_column(GeoGeometry("POINT", 4326), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    sync_source: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="ONLINE")
    client_idempotency_key: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)


class CropImage(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "crop_images"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    observation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("observations.id", ondelete="CASCADE"), nullable=False
    )
    object_key: Mapped[str] = mapped_column(sa.String(512), nullable=False, unique=True)
    sha256_hash: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    mime_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    width_px: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    height_px: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    size_bytes: Mapped[int] = mapped_column(sa.Integer(), nullable=False)
    quality_score: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    quality_status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="PENDING")
    captured_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class Diagnosis(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "diagnoses"
    __table_args__ = (sa.Index("ix_diagnoses_org_created", "organization_id", "created_at"),)

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    observation_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("observations.id", ondelete="CASCADE"), nullable=False
    )
    crop_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("crops.id", ondelete="RESTRICT"), nullable=False
    )
    assessment_status: Mapped[str] = mapped_column(
        sa.String(48), nullable=False, default="POSSIBLE_SYMPTOM"
    )
    condition_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    severity_level: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="UNKNOWN")
    nutrient_deficiency_flag: Mapped[bool] = mapped_column(
        sa.Boolean(), nullable=False, default=False
    )
    provenance_class: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="OBSERVED")
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class FieldReport(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "field_reports"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="CASCADE"), nullable=False
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    report_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    summary: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    structured_findings: Mapped[dict[str, Any]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    reported_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class ExpertReview(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "expert_reviews"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    diagnosis_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("diagnoses.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    decision: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    confirmed_condition_code: Mapped[str | None] = mapped_column(sa.String(80), nullable=True)
    severity_override: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    notes: Mapped[str | None] = mapped_column(sa.Text(), nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
