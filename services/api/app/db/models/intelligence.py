"""Intelligence domain models (5 required entities)."""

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


class Prediction(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "predictions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    inference_record_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("inference_records.id", ondelete="CASCADE"), nullable=False
    )
    engine: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(48), nullable=False, default="NOT_TRAINED")
    predicted_label: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    calibrated_probabilities: Mapped[dict[str, float]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    uncertainty_flags: Mapped[list[str]] = mapped_column(JSONType(), nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class Recommendation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "recommendations"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    diagnosis_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("diagnoses.id", ondelete="SET NULL"), nullable=True
    )
    field_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    rule_version: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    language_code: Mapped[str] = mapped_column(sa.String(8), nullable=False, default="en")
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    body: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    requires_expert_review: Mapped[bool] = mapped_column(
        sa.Boolean(), nullable=False, default=True
    )
    safety_checked: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class RiskAssessment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "risk_assessments"

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    region_code: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    field_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("fields.id", ondelete="SET NULL"), nullable=True
    )
    risk_domain: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    risk_level: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    score: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    confidence: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    provenance_class: Mapped[str] = mapped_column(
        sa.String(32), nullable=False, default="MODEL_ESTIMATE"
    )
    limitations: Mapped[str] = mapped_column(sa.Text(), nullable=False, default="")
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    valid_from: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    valid_to: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class Alert(UUIDPrimaryKeyMixin, SimulatedMixin, Base):
    __tablename__ = "alerts"
    __table_args__ = (sa.Index("ix_alerts_org_issued", "organization_id", "issued_at"),)

    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True
    )
    severity: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    category: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    message: Mapped[str] = mapped_column(sa.Text(), nullable=False)
    target_area: Mapped[Any | None] = mapped_column(
        GeoGeometry("MULTIPOLYGON", 4326), nullable=True
    )
    source_risk_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("risk_assessments.id", ondelete="SET NULL"), nullable=True
    )
    issued_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class AdvisorySession(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "advisory_sessions"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    farm_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("farms.id", ondelete="SET NULL"), nullable=True
    )
    language_code: Mapped[str] = mapped_column(sa.String(8), nullable=False, default="en")
    messages: Mapped[list[dict[str, Any]]] = mapped_column(JSONType(), nullable=False, default=list)
    cited_sources: Mapped[list[str]] = mapped_column(JSONType(), nullable=False, default=list)
    safety_interventions: Mapped[list[str]] = mapped_column(
        JSONType(), nullable=False, default=list
    )
    escalated_to_expert: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
