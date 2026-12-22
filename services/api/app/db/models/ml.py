"""ML infrastructure domain models (6 required entities)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, JSONType, UUIDPrimaryKeyMixin, utc_now


class Dataset(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "datasets"

    name: Mapped[str] = mapped_column(sa.String(160), nullable=False, unique=True)
    description: Mapped[str] = mapped_column(sa.Text(), nullable=False, default="")
    source_origin: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    license_name: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    license_verified: Mapped[bool] = mapped_column(sa.Boolean(), nullable=False, default=False)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    storage_tier: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="EXTERNAL")
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class DatasetVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (
        sa.UniqueConstraint("dataset_id", "version_tag", name="uq_dataset_versions_tag"),
    )

    dataset_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    version_tag: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    manifest_hash_sha256: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    split_strategy: Mapped[str] = mapped_column(
        sa.String(32), nullable=False, default="FARM_GROUPED"
    )
    class_distribution: Mapped[dict[str, int]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    record_count: Mapped[int] = mapped_column(sa.Integer(), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class TrainingExperiment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "training_experiments"

    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("dataset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    mlflow_run_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    architecture: Mapped[str] = mapped_column(sa.String(120), nullable=False)
    hyperparameters: Mapped[dict[str, Any]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    code_commit_sha: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="QUEUED")
    started_by: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class ModelVersion(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        sa.UniqueConstraint("engine", "version_tag", name="uq_model_versions_engine_tag"),
    )

    engine: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    version_tag: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    experiment_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("training_experiments.id", ondelete="SET NULL"), nullable=True
    )
    artifact_uri: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    onnx_sha256: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    model_size_bytes: Mapped[int | None] = mapped_column(sa.Integer(), nullable=True)
    lifecycle_stage: Mapped[str] = mapped_column(
        sa.String(32), nullable=False, default="NOT_TRAINED"
    )
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    promoted_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class EvaluationRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "evaluation_runs"

    model_version_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False
    )
    dataset_version_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("dataset_versions.id", ondelete="RESTRICT"), nullable=False
    )
    eval_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    accuracy: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    macro_f1: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    per_class_metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONType(), nullable=False, default=dict
    )
    confusion_matrix: Mapped[list[list[int]]] = mapped_column(
        JSONType(), nullable=False, default=list
    )
    ece_calibration: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    cpu_latency_ms_p95: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    evaluated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )


class InferenceRecord(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "inference_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    crop_image_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("crop_images.id", ondelete="SET NULL"), nullable=True
    )
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), sa.ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(sa.String(48), nullable=False, default="NOT_TRAINED")
    latency_ms: Mapped[float | None] = mapped_column(sa.Float(), nullable=True)
    request_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utc_now
    )
