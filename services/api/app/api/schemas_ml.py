"""Pydantic v2 schemas for ML datasets, versions, experiments, models, evaluations, inference."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

EvalType = Literal["INTERNAL_VAL", "INDEPENDENT_TEST", "EXTERNAL_OOD", "SHADOW_PILOT"]
LifecycleStage = Literal[
    "NOT_TRAINED", "EXPERIMENT", "CANDIDATE", "STAGING", "PRODUCTION", "ARCHIVED"
]


class DatasetCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    source_origin: str = Field(min_length=2, max_length=255)
    license_name: str = Field(min_length=2, max_length=120)
    storage_tier: str = Field(default="EXTERNAL", max_length=32)


class DatasetResponse(BaseModel):
    id: UUID
    name: str
    description: str
    source_origin: str
    license_name: str
    license_verified: bool
    verified_by: UUID | None
    storage_tier: str
    created_at: datetime


class DatasetVersionCreateRequest(BaseModel):
    version_tag: str = Field(min_length=1, max_length=64)
    manifest_hash_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-fA-F]{64}$")
    split_strategy: str = Field(min_length=4, max_length=32)
    class_distribution: dict[str, int] = Field(default_factory=dict)
    record_count: int = Field(ge=0)


class DatasetVersionResponse(BaseModel):
    id: UUID
    dataset_id: UUID
    version_tag: str
    manifest_hash_sha256: str
    split_strategy: str
    class_distribution: dict[str, int]
    record_count: int
    created_at: datetime


class TrainingExperimentCreateRequest(BaseModel):
    dataset_version_id: UUID
    architecture: str = Field(min_length=2, max_length=120)
    code_commit_sha: str = Field(min_length=7, max_length=64)
    hyperparameters: dict[str, Any] = Field(default_factory=dict)
    mlflow_run_id: str | None = Field(default=None, max_length=128)


class TrainingExperimentResponse(BaseModel):
    id: UUID
    dataset_version_id: UUID
    mlflow_run_id: str | None
    architecture: str
    hyperparameters: dict[str, Any]
    code_commit_sha: str
    status: str
    started_by: UUID
    started_at: datetime
    completed_at: datetime | None


class ModelVersionCreateRequest(BaseModel):
    engine: str = Field(default="CropVision", max_length=32)
    version_tag: str = Field(min_length=1, max_length=64)
    experiment_id: UUID | None = None
    artifact_uri: str | None = Field(default=None, max_length=512)
    onnx_sha256: str | None = Field(default=None, max_length=64)
    model_size_bytes: int | None = Field(default=None, ge=0)
    lifecycle_stage: LifecycleStage = "EXPERIMENT"


class ModelVersionResponse(BaseModel):
    id: UUID
    engine: str
    version_tag: str
    experiment_id: UUID | None
    artifact_uri: str | None
    onnx_sha256: str | None
    model_size_bytes: int | None
    lifecycle_stage: str
    approved_by: UUID | None
    promoted_at: datetime | None


class EvaluationRunCreateRequest(BaseModel):
    dataset_version_id: UUID
    eval_type: EvalType
    # Option A: compute exact metrics from predictions via ml.evaluation.metrics
    y_true: list[str] | None = None
    y_pred: list[str] | None = None
    labels: list[str] | None = None
    y_probs: list[list[float]] | None = None
    # Option B: supply precomputed verified metrics
    accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    macro_f1: float | None = Field(default=None, ge=0.0, le=1.0)
    per_class_metrics: dict[str, Any] = Field(default_factory=dict)
    confusion_matrix: list[list[int]] = Field(default_factory=list)
    ece_calibration: float | None = Field(default=None, ge=0.0, le=1.0)
    cpu_latency_ms_p95: float | None = Field(default=None, ge=0.0)


class EvaluationRunResponse(BaseModel):
    id: UUID
    model_version_id: UUID
    dataset_version_id: UUID
    eval_type: str
    accuracy: float | None
    macro_f1: float | None
    per_class_metrics: dict[str, Any]
    confusion_matrix: list[list[int]]
    ece_calibration: float | None
    cpu_latency_ms_p95: float | None
    evaluated_at: datetime


class ModelPromoteRequest(BaseModel):
    target_stage: LifecycleStage
    agronomist_signoff: bool = False
    notes: str | None = Field(default=None, max_length=1000)


class InferenceHistoryResponse(BaseModel):
    id: UUID
    organization_id: UUID
    crop_image_id: UUID | None
    model_version_id: UUID | None
    status: str
    latency_ms: float | None
    request_id: str | None
    predicted_label: str | None = None
    confidence: float | None = None
    uncertainty_flags: list[str] = Field(default_factory=list)
    executed_at: datetime
