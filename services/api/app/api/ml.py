"""ML governance, dataset registry, evaluation runs, promotion gates, and inference history."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, status
from ml.datasets.splitting import SplitStrategy
from ml.evaluation.metrics import (
    compute_classification_metrics,
    report_to_json_dict,
    validate_promotion_gate,
)
from sqlalchemy.orm import Session

from app.api.schemas_ml import (
    DatasetCreateRequest,
    DatasetResponse,
    DatasetVersionCreateRequest,
    DatasetVersionResponse,
    EvaluationRunCreateRequest,
    EvaluationRunResponse,
    InferenceHistoryResponse,
    ModelPromoteRequest,
    ModelVersionCreateRequest,
    ModelVersionResponse,
    TrainingExperimentCreateRequest,
    TrainingExperimentResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    get_org_permissions,
    require_org_permission,
)
from app.core.schemas import (
    CropModelStatusItem,
    CropVisionBaselineStatusResponse,
    CropVisionStatus,
)
from app.db.models import (
    Dataset,
    DatasetVersion,
    EvaluationRun,
    InferenceRecord,
    Membership,
    ModelVersion,
    Prediction,
    TrainingExperiment,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/v1/ml", tags=["ML & CropVision Registry"])


def _require_ml_reader(db: Session, auth: AuthContext) -> None:
    """Require GLOBAL_ADMIN or active membership with ml:read permission (RESEARCHER)."""
    if auth.is_global_admin:
        return
    org_ids = db.scalars(
        sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
    ).all()
    for org_id in org_ids:
        if "ml:read" in get_org_permissions(db, auth.user.id, org_id):
            return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="RESEARCHER or GLOBAL_ADMIN role required to access ML registry.",
    )


def _require_global_admin_mfa(auth: AuthContext) -> None:
    if not auth.is_global_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="GLOBAL_ADMIN role required for this governance action.",
        )
    if not auth.mfa_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MFA_REQUIRED: Verified MFA session required.",
        )


def _to_dataset_resp(d: Dataset) -> DatasetResponse:
    return DatasetResponse(
        id=d.id,
        name=d.name,
        description=d.description,
        source_origin=d.source_origin,
        license_name=d.license_name,
        license_verified=d.license_verified,
        verified_by=d.verified_by,
        storage_tier=d.storage_tier,
        created_at=d.created_at,
    )


def _to_model_resp(m: ModelVersion) -> ModelVersionResponse:
    return ModelVersionResponse(
        id=m.id,
        engine=m.engine,
        version_tag=m.version_tag,
        experiment_id=m.experiment_id,
        artifact_uri=m.artifact_uri,
        onnx_sha256=m.onnx_sha256,
        model_size_bytes=m.model_size_bytes,
        lifecycle_stage=m.lifecycle_stage,
        approved_by=m.approved_by,
        promoted_at=m.promoted_at,
    )


@router.get("/status", response_model=CropVisionBaselineStatusResponse)
def ml_status(db: Session = Depends(get_db_session)) -> CropVisionBaselineStatusResponse:
    """Reflect promoted PRODUCTION CropVision models, defaulting honestly to NOT_TRAINED."""
    prod_model = db.scalar(
        sa.select(ModelVersion)
        .where(
            ModelVersion.engine == "CropVision",
            ModelVersion.lifecycle_stage == "PRODUCTION",
        )
        .order_by(ModelVersion.promoted_at.desc())
        .limit(1)
    )
    if prod_model is not None:
        return CropVisionBaselineStatusResponse(
            default_status=CropVisionStatus.PREDICTED,
            models=[
                CropModelStatusItem(
                    crop_code=crop,
                    model_version=prod_model.version_tag,
                    status=CropVisionStatus.PREDICTED,
                    independent_eval_completed=True,
                    note="Promoted PRODUCTION model registered; screening output only.",
                )
                for crop in ("maize", "rice", "sorghum")
            ],
        )
    return CropVisionBaselineStatusResponse(
        default_status=CropVisionStatus.NOT_TRAINED,
        models=[
            CropModelStatusItem(
                crop_code=crop,
                note="No validated CropVision model promoted yet.",
            )
            for crop in ("maize", "rice", "sorghum")
        ],
    )


@router.post("/datasets", response_model=DatasetResponse, status_code=status.HTTP_201_CREATED)
def create_dataset(
    payload: DatasetCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DatasetResponse:
    _require_ml_reader(db, auth)
    if db.scalar(sa.select(Dataset).where(Dataset.name == payload.name.strip())) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A dataset with this name already exists.",
        )
    ds = Dataset(
        name=payload.name.strip(),
        description=payload.description,
        source_origin=payload.source_origin,
        license_name=payload.license_name,
        license_verified=False,
        storage_tier=payload.storage_tier.upper(),
    )
    db.add(ds)
    db.flush()
    record_audit_event(
        db,
        action="ml.datasets.create",
        resource_type="dataset",
        resource_id=ds.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(ds)
    return _to_dataset_resp(ds)


@router.get("/datasets", response_model=list[DatasetResponse])
def list_datasets(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[DatasetResponse]:
    _require_ml_reader(db, auth)
    rows = db.scalars(sa.select(Dataset).order_by(Dataset.created_at.desc())).all()
    return [_to_dataset_resp(d) for d in rows]


@router.post("/datasets/{dataset_id}/verify-license", response_model=DatasetResponse)
def verify_dataset_license(
    dataset_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DatasetResponse:
    _require_global_admin_mfa(auth)
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    ds.license_verified = True
    ds.verified_by = auth.user.id
    record_audit_event(
        db,
        action="ml.datasets.license_verified",
        resource_type="dataset",
        resource_id=ds.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(ds)
    return _to_dataset_resp(ds)


@router.post(
    "/datasets/{dataset_id}/versions",
    response_model=DatasetVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset_version(
    dataset_id: UUID,
    payload: DatasetVersionCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> DatasetVersionResponse:
    _require_ml_reader(db, auth)
    if db.get(Dataset, dataset_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    try:
        strategy = SplitStrategy(payload.split_strategy.upper())
    except ValueError as exc:
        allowed = [s.value for s in SplitStrategy]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid split_strategy {payload.split_strategy!r}. "
                f"Allowed: {allowed}. Random splits are prohibited."
            ),
        ) from exc

    dv = DatasetVersion(
        dataset_id=dataset_id,
        version_tag=payload.version_tag,
        manifest_hash_sha256=payload.manifest_hash_sha256.lower(),
        split_strategy=strategy.value,
        class_distribution=payload.class_distribution,
        record_count=payload.record_count,
    )
    db.add(dv)
    db.flush()
    record_audit_event(
        db,
        action="ml.dataset_versions.create",
        resource_type="dataset_version",
        resource_id=dv.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={"split_strategy": strategy.value},
    )
    db.commit()
    db.refresh(dv)
    return DatasetVersionResponse(
        id=dv.id,
        dataset_id=dv.dataset_id,
        version_tag=dv.version_tag,
        manifest_hash_sha256=dv.manifest_hash_sha256,
        split_strategy=dv.split_strategy,
        class_distribution=dv.class_distribution,
        record_count=dv.record_count,
        created_at=dv.created_at,
    )


@router.get("/datasets/{dataset_id}/versions", response_model=list[DatasetVersionResponse])
def list_dataset_versions(
    dataset_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[DatasetVersionResponse]:
    _require_ml_reader(db, auth)
    rows = db.scalars(
        sa.select(DatasetVersion)
        .where(DatasetVersion.dataset_id == dataset_id)
        .order_by(DatasetVersion.created_at.desc())
    ).all()
    return [
        DatasetVersionResponse(
            id=dv.id,
            dataset_id=dv.dataset_id,
            version_tag=dv.version_tag,
            manifest_hash_sha256=dv.manifest_hash_sha256,
            split_strategy=dv.split_strategy,
            class_distribution=dv.class_distribution,
            record_count=dv.record_count,
            created_at=dv.created_at,
        )
        for dv in rows
    ]


@router.post(
    "/experiments",
    response_model=TrainingExperimentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment(
    payload: TrainingExperimentCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> TrainingExperimentResponse:
    _require_ml_reader(db, auth)
    dv = db.get(DatasetVersion, payload.dataset_version_id)
    if dv is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version not found."
        )
    ds = db.get(Dataset, dv.dataset_id)
    if ds is None or not ds.license_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="LICENSE_UNVERIFIED: Training experiments require a license-verified dataset.",
        )

    exp = TrainingExperiment(
        dataset_version_id=dv.id,
        mlflow_run_id=payload.mlflow_run_id,
        architecture=payload.architecture,
        hyperparameters=payload.hyperparameters,
        code_commit_sha=payload.code_commit_sha,
        status="QUEUED",
        started_by=auth.user.id,
    )
    db.add(exp)
    db.flush()
    record_audit_event(
        db,
        action="ml.experiments.create",
        resource_type="training_experiment",
        resource_id=exp.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(exp)
    return TrainingExperimentResponse(
        id=exp.id,
        dataset_version_id=exp.dataset_version_id,
        mlflow_run_id=exp.mlflow_run_id,
        architecture=exp.architecture,
        hyperparameters=exp.hyperparameters,
        code_commit_sha=exp.code_commit_sha,
        status=exp.status,
        started_by=exp.started_by,
        started_at=exp.started_at,
        completed_at=exp.completed_at,
    )


@router.get("/experiments", response_model=list[TrainingExperimentResponse])
def list_experiments(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[TrainingExperimentResponse]:
    _require_ml_reader(db, auth)
    rows = db.scalars(
        sa.select(TrainingExperiment).order_by(TrainingExperiment.started_at.desc())
    ).all()
    return [
        TrainingExperimentResponse(
            id=e.id,
            dataset_version_id=e.dataset_version_id,
            mlflow_run_id=e.mlflow_run_id,
            architecture=e.architecture,
            hyperparameters=e.hyperparameters,
            code_commit_sha=e.code_commit_sha,
            status=e.status,
            started_by=e.started_by,
            started_at=e.started_at,
            completed_at=e.completed_at,
        )
        for e in rows
    ]


@router.post("/models", response_model=ModelVersionResponse, status_code=status.HTTP_201_CREATED)
def register_model(
    payload: ModelVersionCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ModelVersionResponse:
    _require_ml_reader(db, auth)
    if payload.lifecycle_stage not in {"EXPERIMENT", "NOT_TRAINED"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "New models must register as EXPERIMENT or NOT_TRAINED; "
                "use /promote to advance."
            ),
        )
    mv = ModelVersion(
        engine=payload.engine,
        version_tag=payload.version_tag,
        experiment_id=payload.experiment_id,
        artifact_uri=payload.artifact_uri,
        onnx_sha256=payload.onnx_sha256.lower() if payload.onnx_sha256 else None,
        model_size_bytes=payload.model_size_bytes,
        lifecycle_stage=payload.lifecycle_stage,
    )
    db.add(mv)
    db.flush()
    record_audit_event(
        db,
        action="ml.models.register",
        resource_type="model_version",
        resource_id=mv.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={"engine": mv.engine, "version_tag": mv.version_tag},
    )
    db.commit()
    db.refresh(mv)
    return _to_model_resp(mv)


@router.get("/models", response_model=list[ModelVersionResponse])
def list_models(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[ModelVersionResponse]:
    _require_ml_reader(db, auth)
    rows = db.scalars(sa.select(ModelVersion).order_by(ModelVersion.version_tag.desc())).all()
    return [_to_model_resp(m) for m in rows]


@router.post(
    "/models/{model_id}/evaluations",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_evaluation(
    model_id: UUID,
    payload: EvaluationRunCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> EvaluationRunResponse:
    _require_ml_reader(db, auth)
    if db.get(ModelVersion, model_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.")
    if db.get(DatasetVersion, payload.dataset_version_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version not found."
        )

    accuracy = payload.accuracy
    macro_f1 = payload.macro_f1
    per_class = payload.per_class_metrics
    matrix = payload.confusion_matrix
    ece = payload.ece_calibration

    if payload.y_true is not None and payload.y_pred is not None and payload.labels is not None:
        try:
            report = compute_classification_metrics(
                payload.y_true,
                payload.y_pred,
                payload.labels,
                y_probs=payload.y_probs,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        accuracy = report.accuracy
        macro_f1 = report.macro_f1
        per_class = report_to_json_dict(report)
        matrix = report.confusion_matrix
        ece = report.ece_calibration

    ev = EvaluationRun(
        model_version_id=model_id,
        dataset_version_id=payload.dataset_version_id,
        eval_type=payload.eval_type,
        accuracy=accuracy,
        macro_f1=macro_f1,
        per_class_metrics=per_class,
        confusion_matrix=matrix,
        ece_calibration=ece,
        cpu_latency_ms_p95=payload.cpu_latency_ms_p95,
    )
    db.add(ev)
    db.flush()
    record_audit_event(
        db,
        action="ml.evaluations.create",
        resource_type="evaluation_run",
        resource_id=ev.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={"model_id": str(model_id), "eval_type": ev.eval_type},
    )
    db.commit()
    db.refresh(ev)
    return EvaluationRunResponse(
        id=ev.id,
        model_version_id=ev.model_version_id,
        dataset_version_id=ev.dataset_version_id,
        eval_type=ev.eval_type,
        accuracy=ev.accuracy,
        macro_f1=ev.macro_f1,
        per_class_metrics=ev.per_class_metrics,
        confusion_matrix=ev.confusion_matrix,
        ece_calibration=ev.ece_calibration,
        cpu_latency_ms_p95=ev.cpu_latency_ms_p95,
        evaluated_at=ev.evaluated_at,
    )


@router.get("/models/{model_id}/evaluations", response_model=list[EvaluationRunResponse])
def list_evaluations(
    model_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> list[EvaluationRunResponse]:
    _require_ml_reader(db, auth)
    rows = db.scalars(
        sa.select(EvaluationRun)
        .where(EvaluationRun.model_version_id == model_id)
        .order_by(EvaluationRun.evaluated_at.desc())
    ).all()
    return [
        EvaluationRunResponse(
            id=ev.id,
            model_version_id=ev.model_version_id,
            dataset_version_id=ev.dataset_version_id,
            eval_type=ev.eval_type,
            accuracy=ev.accuracy,
            macro_f1=ev.macro_f1,
            per_class_metrics=ev.per_class_metrics,
            confusion_matrix=ev.confusion_matrix,
            ece_calibration=ev.ece_calibration,
            cpu_latency_ms_p95=ev.cpu_latency_ms_p95,
            evaluated_at=ev.evaluated_at,
        )
        for ev in rows
    ]


@router.post("/models/{model_id}/promote", response_model=ModelVersionResponse)
def promote_model(
    model_id: UUID,
    payload: ModelPromoteRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ModelVersionResponse:
    _require_global_admin_mfa(auth)
    mv = db.get(ModelVersion, model_id)
    if mv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found.")

    eval_types = {
        str(ev_type)
        for ev_type in db.scalars(
            sa.select(EvaluationRun.eval_type).where(EvaluationRun.model_version_id == mv.id)
        ).all()
    }
    errors = validate_promotion_gate(
        mv.lifecycle_stage,
        payload.target_stage,
        artifact_uri=mv.artifact_uri,
        onnx_sha256=mv.onnx_sha256,
        eval_types_present=eval_types,
        agronomist_signoff=payload.agronomist_signoff,
    )
    if errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="; ".join(errors),
        )

    previous_stage = mv.lifecycle_stage
    mv.lifecycle_stage = payload.target_stage
    mv.approved_by = auth.user.id
    mv.promoted_at = datetime.now(UTC)

    record_audit_event(
        db,
        action="ml.models.promote",
        resource_type="model_version",
        resource_id=mv.id,
        actor_user_id=auth.user.id,
        request_id=request_id_ctx.get(),
        metadata={
            "from_stage": previous_stage,
            "to_stage": payload.target_stage,
            "agronomist_signoff": payload.agronomist_signoff,
        },
    )
    db.commit()
    db.refresh(mv)
    return _to_model_resp(mv)


@router.get("/inference/{record_id}", response_model=InferenceHistoryResponse)
def get_inference_record(
    record_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> InferenceHistoryResponse:
    rec = db.get(InferenceRecord, record_id)
    if rec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested inference record could not be found in your scope.",
        )
    require_org_permission(db, auth, rec.organization_id, "farms:read")
    pred = db.scalar(
        sa.select(Prediction)
        .where(Prediction.inference_record_id == rec.id)
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    return InferenceHistoryResponse(
        id=rec.id,
        organization_id=rec.organization_id,
        crop_image_id=rec.crop_image_id,
        model_version_id=rec.model_version_id,
        status=rec.status,
        latency_ms=rec.latency_ms,
        request_id=rec.request_id,
        predicted_label=pred.predicted_label if pred else None,
        confidence=pred.confidence if pred else None,
        uncertainty_flags=pred.uncertainty_flags if pred else [],
        executed_at=rec.executed_at,
    )
