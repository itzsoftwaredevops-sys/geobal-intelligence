"""Field observations, secure image uploads, and honest NOT_TRAINED analysis (/crop-health)."""

from __future__ import annotations

import logging
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import sqlalchemy as sa
from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from ml.inference.quality import assess_image_quality
from sqlalchemy.orm import Session

from app.api.schemas_agriculture import (
    AnalyzeObservationResponse,
    CropImageResponse,
    ObservationCreateRequest,
    ObservationResponse,
    PresignedImageUrlResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import AuthContext, get_auth_context, get_db_session, require_farm_access
from app.core.schemas import CropVisionStatus, PaginatedResponse, PaginationMeta
from app.core.security import (
    CodedHTTPException,
    enforce_inference_rate_limits,
    enforce_rate_limit,
)
from app.db.models import (
    Crop,
    CropCycle,
    CropImage,
    Farm,
    FarmMembership,
    Field,
    InferenceRecord,
    Membership,
    Observation,
    Prediction,
)
from app.services.audit import record_audit_event
from app.services.geospatial import ewkt_to_geojson, geometry_to_ewkt, validate_geojson_point
from app.services.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_fingerprint,
    fail_idempotency,
    normalize_idempotency_key,
)
from app.services.media import sanitize_uploaded_image

logger = logging.getLogger("geobal.crop_health")
router = APIRouter(prefix="/api/v1/crop-health", tags=["Crop Health & Observations"])


def _to_image_response(img: CropImage, issues: list[str] | None = None) -> CropImageResponse:
    return CropImageResponse(
        id=img.id,
        observation_id=img.observation_id,
        mime_type=img.mime_type,
        width_px=img.width_px,
        height_px=img.height_px,
        size_bytes=img.size_bytes,
        sha256_hash=img.sha256_hash,
        quality_score=img.quality_score,
        quality_status=img.quality_status,
        quality_issues=issues or [],
        captured_at=img.captured_at,
        is_simulated=img.is_simulated,
    )


def _to_observation_response(db: Session, obs: Observation) -> ObservationResponse:
    images = db.scalars(
        sa.select(CropImage)
        .where(CropImage.observation_id == obs.id)
        .order_by(CropImage.captured_at.asc())
    ).all()
    return ObservationResponse(
        id=obs.id,
        organization_id=obs.organization_id,
        farm_id=obs.farm_id,
        field_id=obs.field_id,
        crop_cycle_id=obs.crop_cycle_id,
        submitted_by=obs.submitted_by,
        observed_at=obs.observed_at,
        location=ewkt_to_geojson(obs.location),
        notes=obs.notes,
        sync_source=obs.sync_source,
        client_idempotency_key=obs.client_idempotency_key,
        is_simulated=obs.is_simulated,
        images=[_to_image_response(img) for img in images],
        created_at=obs.created_at,
    )


@router.post(
    "/observations",
    response_model=ObservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_observation(
    payload: ObservationCreateRequest,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ObservationResponse:
    field = db.get(Field, payload.field_id)
    if field is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested field could not be found in your scope.",
        )
    farm = require_farm_access(db, auth, field.farm_id, "observations:write", write=True)

    clean_idem = normalize_idempotency_key(idempotency_key)
    idem_record = None
    if clean_idem is not None:
        decision = begin_idempotency(
            db,
            key=clean_idem,
            user_id=auth.user.id,
            organization_id=farm.organization_id,
            method="POST",
            route_path="/api/v1/crop-health/observations",
            fingerprint=compute_request_fingerprint(payload.model_dump(mode="json")),
            metrics=request.app.state.metrics,
        )
        if decision.is_replay and decision.replay_body is not None:
            response.status_code = status.HTTP_200_OK
            return ObservationResponse.model_validate(decision.replay_body)
        idem_record = decision.record

    if payload.crop_cycle_id is not None:
        cycle = db.get(CropCycle, payload.crop_cycle_id)
        if cycle is None or cycle.field_id != field.id:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Crop cycle not found on this field.",
            )

    location_ewkt: str | None = None
    if payload.location is not None:
        check_pt = validate_geojson_point(payload.location)
        if not check_pt.valid:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="; ".join(check_pt.errors),
            )
        location_ewkt = geometry_to_ewkt(payload.location)

    obs = Observation(
        organization_id=farm.organization_id,
        farm_id=farm.id,
        field_id=field.id,
        crop_cycle_id=payload.crop_cycle_id,
        submitted_by=auth.user.id,
        observed_at=payload.observed_at or datetime.now(UTC),
        location=location_ewkt,
        notes=payload.notes,
        sync_source=payload.sync_source,
        client_idempotency_key=clean_idem,
    )
    db.add(obs)
    db.flush()
    record_audit_event(
        db,
        action="observations.create",
        resource_type="observation",
        resource_id=obs.id,
        actor_user_id=auth.user.id,
        organization_id=farm.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"field_id": str(field.id), "sync_source": payload.sync_source},
    )
    db.flush()
    db.refresh(obs)
    result = _to_observation_response(db, obs)
    complete_idempotency(
        idem_record,
        status_code=status.HTTP_201_CREATED,
        response_body=result.model_dump(mode="json"),
    )
    db.commit()
    return result


@router.get("/observations", response_model=PaginatedResponse[ObservationResponse])
def list_observations(
    field_id: UUID | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[ObservationResponse]:
    base_stmt = sa.select(Observation).join(Farm, Observation.farm_id == Farm.id)
    if field_id is not None:
        field = db.get(Field, field_id)
        if field is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested field could not be found in your scope.",
            )
        require_farm_access(db, auth, field.farm_id, "farms:read", write=False)
        base_stmt = base_stmt.where(Observation.field_id == field.id)
    elif not auth.is_global_admin:
        org_ids = sa.select(Membership.organization_id).where(
            Membership.user_id == auth.user.id,
            Membership.status == "ACTIVE",
        )
        member_farm_ids = sa.select(FarmMembership.farm_id).where(
            FarmMembership.user_id == auth.user.id
        )
        base_stmt = base_stmt.where(
            Observation.organization_id.in_(org_ids),
            sa.or_(Farm.owner_user_id == auth.user.id, Farm.id.in_(member_farm_ids)),
        )

    total = int(db.scalar(sa.select(sa.func.count()).select_from(base_stmt.subquery())) or 0)
    rows = db.scalars(
        base_stmt.order_by(Observation.observed_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_observation_response(db, obs) for obs in rows]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=any(i.is_simulated for i in items),
        ),
    )


@router.get("/observations/{obs_id}", response_model=ObservationResponse)
def get_observation(
    obs_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ObservationResponse:
    obs = db.get(Observation, obs_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested observation could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "farms:read", write=False)
    return _to_observation_response(db, obs)


@router.post(
    "/observations/{obs_id}/images",
    response_model=CropImageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_observation_image(
    obs_id: UUID,
    request: Request,
    response: Response,
    file: UploadFile = File(...),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> CropImageResponse:
    obs = db.get(Observation, obs_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested observation could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "observations:write", write=True)

    settings = request.app.state.settings
    enforce_rate_limit(
        request.app.state.cache,
        f"upload:{auth.user.id}",
        max_attempts=30,
        window_seconds=300,
    )

    clean_idem = normalize_idempotency_key(idempotency_key)
    # Read up to max_upload_bytes + 1 to reject oversized payloads safely without unbounded RAM.
    raw = await file.read(settings.max_upload_bytes + 1)

    idem_record = None
    if clean_idem is not None:
        fingerprint = compute_request_fingerprint(
            {"obs_id": str(obs.id), "raw_sha256": compute_request_fingerprint(raw)}
        )
        decision = begin_idempotency(
            db,
            key=clean_idem,
            user_id=auth.user.id,
            organization_id=obs.organization_id,
            method="POST",
            route_path=f"/api/v1/crop-health/observations/{obs.id}/images",
            fingerprint=fingerprint,
            metrics=request.app.state.metrics,
        )
        if decision.is_replay and decision.replay_body is not None:
            response.status_code = status.HTTP_200_OK
            return CropImageResponse.model_validate(decision.replay_body)
        idem_record = decision.record

    upload_controller = getattr(request.app.state, "upload_controller", None)
    metrics = getattr(request.app.state, "metrics", None)
    upload_permit = None
    if upload_controller is not None:
        upload_permit, up_reason = upload_controller.try_acquire()
        if upload_permit is None:
            if metrics is not None:
                metrics.record_upload_admission(up_reason)
            fail_idempotency(db, idem_record)
            err_code = (
                "UPLOAD_UNAVAILABLE"
                if up_reason == "rejected_unconfigured"
                else "UPLOAD_OVERLOADED"
            )
            raise CodedHTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Image upload processing is temporarily unavailable.",
                error_code=err_code,
                headers={"Cache-Control": "no-store"},
            )
        if metrics is not None:
            metrics.record_upload_admission("admitted")

    def _process_and_store() -> tuple[str, Any, Any]:
        san = sanitize_uploaded_image(raw, max_bytes=settings.max_upload_bytes)
        obj_key = f"orgs/{obs.organization_id}/obs/{obs.id}/{uuid4()}.{san.extension}"
        request.app.state.storage.put_bytes(obj_key, san.content, san.mime_type)
        qual = assess_image_quality(san.content)
        return obj_key, san, qual

    object_key: str | None = None
    try:
        if upload_controller is not None and upload_permit is not None:
            object_key, sanitized, quality = await upload_controller.run_bounded(
                upload_permit, _process_and_store
            )
        else:
            object_key, sanitized, quality = _process_and_store()
    except Exception:
        if upload_permit is not None and not upload_permit.transferred:
            upload_permit.release()
        if metrics is not None:
            metrics.record_upload_admission("failed")
        fail_idempotency(db, idem_record)
        raise

    crop_image = CropImage(
        organization_id=obs.organization_id,
        observation_id=obs.id,
        object_key=object_key,
        sha256_hash=sanitized.sha256_hash,
        mime_type=sanitized.mime_type,
        width_px=sanitized.width_px,
        height_px=sanitized.height_px,
        size_bytes=sanitized.size_bytes,
        quality_score=quality.quality_score,
        quality_status=quality.quality_status,
    )
    try:
        db.add(crop_image)
        db.flush()
        record_audit_event(
            db,
            action="crop_images.upload",
            resource_type="crop_image",
            resource_id=crop_image.id,
            actor_user_id=auth.user.id,
            organization_id=obs.organization_id,
            request_id=request_id_ctx.get(),
            metadata={
                "observation_id": str(obs.id),
                "mime_type": sanitized.mime_type,
                "size_bytes": sanitized.size_bytes,
                "quality_status": quality.quality_status,
            },
        )
        db.flush()
        db.refresh(crop_image)
        result = _to_image_response(crop_image, issues=quality.issues)
        complete_idempotency(
            idem_record,
            status_code=status.HTTP_201_CREATED,
            response_body=result.model_dump(mode="json"),
        )
        db.commit()
    except Exception:
        db.rollback()
        if object_key is not None:
            try:
                request.app.state.storage.delete(object_key)
            except Exception:  # noqa: BLE001
                logger.warning("Compensating delete failed for orphaned upload object")
        raise
    return result


@router.get(
    "/observations/{obs_id}/images/{image_id}/url",
    response_model=PresignedImageUrlResponse,
)
def get_observation_image_url(
    obs_id: UUID,
    image_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PresignedImageUrlResponse:
    obs = db.get(Observation, obs_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested observation could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "farms:read", write=False)

    crop_image = db.scalar(
        sa.select(CropImage).where(
            CropImage.id == image_id,
            CropImage.observation_id == obs.id,
        )
    )
    if crop_image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested image could not be found.",
        )

    ttl = min(int(request.app.state.settings.s3_presign_ttl_seconds), 900)
    url = request.app.state.storage.presign_url(crop_image.object_key, method="GET", expires_in=ttl)
    return PresignedImageUrlResponse(image_id=crop_image.id, url=url, expires_in_seconds=ttl)


@router.post(
    "/observations/{obs_id}/analyze",
    response_model=AnalyzeObservationResponse,
)
def analyze_observation(
    obs_id: UUID,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AnalyzeObservationResponse:
    """Invoke replaceable CropVision backend and persist InferenceRecord + Prediction."""
    obs = db.get(Observation, obs_id)
    if obs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested observation could not be found in your scope.",
        )
    require_farm_access(db, auth, obs.farm_id, "observations:write", write=True)

    # Mandatory atomic user + tenant quota admission strictly AFTER auth/RBAC/ownership
    # and strictly BEFORE image storage retrieval, decoding, or inference execution.
    enforce_inference_rate_limits(
        request.app.state.cache,
        request.app.state.settings,
        user_id=auth.user.id,
        organization_id=obs.organization_id,
        metrics=request.app.state.metrics,
    )

    first_image = db.scalar(
        sa.select(CropImage)
        .where(CropImage.observation_id == obs.id)
        .order_by(CropImage.captured_at.asc())
        .limit(1)
    )
    image_bytes: bytes | None = None
    if first_image is not None:
        settings = request.app.state.settings
        metrics = getattr(request.app.state, "metrics", None)
        expected_digest = (first_image.sha256_hash or "").strip().lower()
        if not expected_digest and settings.is_production_like:
            if metrics is not None:
                metrics.record_storage_error("get_bytes", "missing_authoritative_digest")
                metrics.record_storage_request("get_bytes", "integrity_rejected")
            raise CodedHTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Stored observation image lacks authoritative integrity metadata.",
                error_code="STORAGE_INTEGRITY_ERROR",
                headers={"Cache-Control": "no-store"},
            )
        try:
            image_bytes = request.app.state.storage.get_bytes(
                first_image.object_key,
                expected_sha256=expected_digest or None,
            )
            if len(image_bytes) > settings.max_upload_bytes:
                raise ValueError("Stored object exceeds maximum allowed upload bytes.")
            if metrics is not None:
                metrics.record_storage_request("get_bytes", "ok")
        except ValueError as exc:
            if metrics is not None:
                metrics.record_storage_error("get_bytes", "integrity_error")
                metrics.record_storage_request("get_bytes", "integrity_rejected")
            raise CodedHTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Stored observation image failed integrity verification.",
                error_code="STORAGE_INTEGRITY_ERROR",
                headers={"Cache-Control": "no-store"},
            ) from exc
        except OSError as exc:
            if metrics is not None:
                metrics.record_storage_error("get_bytes", type(exc).__name__)
                metrics.record_storage_request("get_bytes", "error")
            raise CodedHTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Stored observation image is temporarily unavailable.",
                error_code="STORAGE_UNAVAILABLE",
                headers={"Cache-Control": "no-store"},
            ) from exc

    crop_code: str | None = None
    if obs.crop_cycle_id is not None:
        cycle = db.get(CropCycle, obs.crop_cycle_id)
        if cycle is not None:
            crop = db.get(Crop, cycle.crop_id)
            crop_code = crop.code if crop is not None else None

    out = request.app.state.inference_backend.predict(image_bytes, crop_code=crop_code)
    status_enum = CropVisionStatus(out.status)

    record = InferenceRecord(
        organization_id=obs.organization_id,
        crop_image_id=first_image.id if first_image is not None else None,
        model_version_id=None,
        status=status_enum.value,
        latency_ms=out.latency_ms,
        request_id=request_id_ctx.get(),
    )
    db.add(record)
    db.flush()

    prediction = Prediction(
        organization_id=obs.organization_id,
        inference_record_id=record.id,
        engine="CROPVISION",
        status=status_enum.value,
        predicted_label=out.predicted_label,
        confidence=out.confidence,
        calibrated_probabilities=out.calibrated_probabilities,
        uncertainty_flags=out.uncertainty_flags,
    )
    db.add(prediction)
    db.flush()

    record_audit_event(
        db,
        action="cropvision.analyze",
        resource_type="inference_record",
        resource_id=record.id,
        actor_user_id=auth.user.id,
        organization_id=obs.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"status": status_enum.value, "model_version": out.model_version},
    )
    db.commit()
    db.refresh(record)
    return AnalyzeObservationResponse(
        inference_record_id=record.id,
        prediction_id=prediction.id,
        observation_id=obs.id,
        status=status_enum,
        model_version=out.model_version,
        predicted_label=out.predicted_label,
        confidence=out.confidence,
        calibrated_probabilities=out.calibrated_probabilities,
        uncertainty_flags=out.uncertainty_flags,
        latency_ms=out.latency_ms,
        quality_score=out.quality.quality_score if out.quality else None,
        quality_status=out.quality.quality_status if out.quality else None,
        quality_issues=out.quality.issues if out.quality else [],
        message=out.message,
        executed_at=record.executed_at,
    )
