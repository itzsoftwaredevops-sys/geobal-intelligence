"""Privacy data export (v2.0) and durable account deletion with object cleanup."""

from __future__ import annotations

import logging
import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.adapters.queue import BackgroundJob, TaskQueueBackend
from app.adapters.storage import ObjectStorageBackend
from app.api.schemas_identity import MembershipSummary, UserSummary
from app.core.observability import MetricsRegistry
from app.db.models import (
    AccountDeletionRequest,
    AdvisorySession,
    AuditLog,
    CropImage,
    Farm,
    FarmMembership,
    Field,
    IdempotencyRecord,
    Membership,
    Notification,
    Observation,
    Organization,
    Role,
    User,
)
from app.db.models import Session as AuthSession
from app.services.audit import record_audit_event
from app.services.geospatial import ewkt_to_geojson

logger = logging.getLogger("geobal.privacy")

EXPORT_SCHEMA_VERSION = "2.0"
CONFIRM_DELETION_TOKEN = "ERASE_MY_ACCOUNT"  # noqa: S105


def _page_meta(total: int, page: int, page_size: int) -> dict[str, Any]:
    total_pages = math.ceil(total / page_size) if total else 0
    return {
        "total_items": total,
        "total_pages": total_pages,
        "has_more": page < total_pages,
    }


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat()


def _user_summary(user: User) -> UserSummary:
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        preferred_language=user.preferred_language,
        mfa_enabled=user.mfa_enabled,
        status=user.status,
        is_simulated=user.is_simulated,
        created_at=user.created_at,
    )


def build_user_export(
    db: Session,
    user: User,
    *,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, Any]:
    """Build a bounded, ownership-scoped privacy export excluding secrets and object keys."""
    offset = (page - 1) * page_size

    # Memberships (active or historical belonging to this user only)
    mem_base = (
        sa.select(Membership, Organization, Role)
        .join(Organization, Membership.organization_id == Organization.id)
        .join(Role, Membership.role_id == Role.id)
        .where(Membership.user_id == user.id)
    )
    mem_total = int(
        db.scalar(
            sa.select(sa.func.count())
            .select_from(Membership)
            .where(Membership.user_id == user.id)
        )
        or 0
    )
    mem_rows = db.execute(
        mem_base.order_by(Membership.joined_at.desc(), Membership.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    memberships = [
        MembershipSummary(
            id=membership.id,
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=role.name,
            status=membership.status,
            joined_at=membership.joined_at,
        )
        for membership, org, role in mem_rows
    ]

    # Farms owned directly by this user (including archived farms for portability transparency)
    farm_filter = Farm.owner_user_id == user.id
    farm_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(Farm).where(farm_filter)) or 0
    )
    farm_rows = db.scalars(
        sa.select(Farm)
        .where(farm_filter)
        .order_by(Farm.created_at.desc(), Farm.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    farms = [
        {
            "id": str(f.id),
            "organization_id": str(f.organization_id),
            "name": f.name,
            "country_code": f.country_code,
            "admin_region": f.admin_region,
            "centroid": ewkt_to_geojson(f.centroid),
            "total_area_ha": float(f.total_area_ha) if f.total_area_ha is not None else None,
            "is_simulated": f.is_simulated,
            "deleted_at": _iso(f.deleted_at),
            "created_at": _iso(f.created_at),
            "updated_at": _iso(f.updated_at),
        }
        for f in farm_rows
    ]

    # Fields on farms owned by this user
    owned_farm_ids_subq = sa.select(Farm.id).where(Farm.owner_user_id == user.id)
    field_filter = Field.farm_id.in_(owned_farm_ids_subq)
    field_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(Field).where(field_filter)) or 0
    )
    field_rows = db.scalars(
        sa.select(Field)
        .where(field_filter)
        .order_by(Field.created_at.desc(), Field.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    fields = [
        {
            "id": str(fld.id),
            "organization_id": str(fld.organization_id),
            "farm_id": str(fld.farm_id),
            "name": fld.name,
            "boundary": ewkt_to_geojson(fld.boundary),
            "location_point": ewkt_to_geojson(fld.location_point),
            "computed_area_ha": (
                float(fld.computed_area_ha) if fld.computed_area_ha is not None else None
            ),
            "soil_type": fld.soil_type,
            "irrigation_type": fld.irrigation_type,
            "is_simulated": fld.is_simulated,
            "created_at": _iso(fld.created_at),
            "updated_at": _iso(fld.updated_at),
        }
        for fld in field_rows
    ]

    # Observations submitted by this user
    obs_filter = Observation.submitted_by == user.id
    obs_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(Observation).where(obs_filter)) or 0
    )
    obs_rows = db.scalars(
        sa.select(Observation)
        .where(obs_filter)
        .order_by(Observation.observed_at.desc(), Observation.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    observations = [
        {
            "id": str(o.id),
            "organization_id": str(o.organization_id),
            "farm_id": str(o.farm_id),
            "field_id": str(o.field_id),
            "crop_cycle_id": str(o.crop_cycle_id) if o.crop_cycle_id else None,
            "observed_at": _iso(o.observed_at),
            "location": ewkt_to_geojson(o.location),
            "notes": o.notes,
            "sync_source": o.sync_source,
            "is_simulated": o.is_simulated,
            "created_at": _iso(o.created_at),
            "updated_at": _iso(o.updated_at),
        }
        for o in obs_rows
    ]

    # CropImage metadata only (NO object_key, NO signed URLs, NO credentials)
    user_obs_ids_subq = sa.select(Observation.id).where(Observation.submitted_by == user.id)
    img_filter = CropImage.observation_id.in_(user_obs_ids_subq)
    img_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(CropImage).where(img_filter)) or 0
    )
    img_rows = db.scalars(
        sa.select(CropImage)
        .where(img_filter)
        .order_by(CropImage.captured_at.desc(), CropImage.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    crop_images = [
        {
            "id": str(img.id),
            "organization_id": str(img.organization_id),
            "observation_id": str(img.observation_id),
            "mime_type": img.mime_type,
            "width_px": img.width_px,
            "height_px": img.height_px,
            "size_bytes": img.size_bytes,
            "sha256_hash": img.sha256_hash,
            "quality_score": float(img.quality_score) if img.quality_score is not None else None,
            "quality_status": img.quality_status,
            "captured_at": _iso(img.captured_at),
            "is_simulated": img.is_simulated,
        }
        for img in img_rows
    ]

    # Advisory sessions belonging to this user
    adv_filter = AdvisorySession.user_id == user.id
    adv_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(AdvisorySession).where(adv_filter)) or 0
    )
    adv_rows = db.scalars(
        sa.select(AdvisorySession)
        .where(adv_filter)
        .order_by(AdvisorySession.created_at.desc(), AdvisorySession.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    advisory_sessions = [
        {
            "id": str(s.id),
            "organization_id": str(s.organization_id),
            "farm_id": str(s.farm_id) if s.farm_id else None,
            "language_code": s.language_code,
            "messages": list(s.messages),
            "cited_sources": list(s.cited_sources),
            "escalated_to_expert": s.escalated_to_expert,
            "created_at": _iso(s.created_at),
            "updated_at": _iso(s.updated_at),
        }
        for s in adv_rows
    ]

    # Audit actions performed by this user (ip_hash intentionally omitted)
    audit_filter = AuditLog.actor_user_id == user.id
    audit_total = int(
        db.scalar(sa.select(sa.func.count()).select_from(AuditLog).where(audit_filter)) or 0
    )
    audit_rows = db.scalars(
        sa.select(AuditLog)
        .where(audit_filter)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.asc())
        .offset(offset)
        .limit(page_size)
    ).all()
    recent_audit_actions = [
        {
            "action": entry.action,
            "resource_type": entry.resource_type,
            "created_at": _iso(entry.created_at),
        }
        for entry in audit_rows
    ]

    return {
        "export_schema_version": EXPORT_SCHEMA_VERSION,
        "exported_at": datetime.now(UTC),
        "user": _user_summary(user),
        "memberships": memberships,
        "farms": farms,
        "fields": fields,
        "observations": observations,
        "crop_images": crop_images,
        "advisory_sessions": advisory_sessions,
        "recent_audit_actions": recent_audit_actions,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "memberships": _page_meta(mem_total, page, page_size),
            "farms": _page_meta(farm_total, page, page_size),
            "fields": _page_meta(field_total, page, page_size),
            "observations": _page_meta(obs_total, page, page_size),
            "crop_images": _page_meta(img_total, page, page_size),
            "advisory_sessions": _page_meta(adv_total, page, page_size),
            "recent_audit_actions": _page_meta(audit_total, page, page_size),
        },
    }


def _scrub_user_database_records(db: Session, user: User, now: datetime) -> dict[str, Any]:
    """Anonymize user PII and owned personal records while documenting shared-org retention."""
    user.email = f"deleted-{user.id}@anonymized.invalid"
    user.full_name = ""
    user.phone_number = None
    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    user.password_hash = "ERASED_ACCOUNT"  # noqa: S105

    obs_rows = db.scalars(sa.select(Observation).where(Observation.submitted_by == user.id)).all()
    for obs in obs_rows:
        obs.notes = None
        obs.location = None

    adv_rows = db.scalars(
        sa.select(AdvisorySession).where(AdvisorySession.user_id == user.id)
    ).all()
    for adv in adv_rows:
        adv.messages = []

    notif_result = db.execute(sa.delete(Notification).where(Notification.user_id == user.id))
    notifications_deleted = int(getattr(notif_result, "rowcount", 0) or 0)

    idem_result = db.execute(
        sa.delete(IdempotencyRecord).where(IdempotencyRecord.user_id == user.id)
    )
    idempotency_records_deleted = int(getattr(idem_result, "rowcount", 0) or 0)

    owned_farms = db.scalars(sa.select(Farm).where(Farm.owner_user_id == user.id)).all()
    farms_anonymized = 0
    fields_anonymized = 0
    shared_farms_retained = 0
    for farm in owned_farms:
        other_member_exists = db.scalar(
            sa.select(FarmMembership.id)
            .where(
                FarmMembership.farm_id == farm.id,
                FarmMembership.user_id != user.id,
            )
            .limit(1)
        )
        if other_member_exists is not None:
            shared_farms_retained += 1
            continue
        farm.name = f"anonymized-farm-{farm.id}"
        farm.centroid = None
        farm.deleted_at = now
        farms_anonymized += 1
        farm_fields = db.scalars(sa.select(Field).where(Field.farm_id == farm.id)).all()
        for fld in farm_fields:
            fld.name = f"anonymized-field-{fld.id}"
            fld.boundary = None
            fld.location_point = None
            fields_anonymized += 1

    return {
        "observations_scrubbed": len(obs_rows),
        "advisory_sessions_scrubbed": len(adv_rows),
        "notifications_deleted": notifications_deleted,
        "idempotency_records_deleted": idempotency_records_deleted,
        "farms_anonymized": farms_anonymized,
        "fields_anonymized": fields_anonymized,
        "shared_farms_retained_for_org_integrity": shared_farms_retained,
        "audit_logs_retained_anonymized": True,
        "backups_manual_expiry_policy": "Pending DR-003 backup retention approval",
    }


def _cleanup_storage_objects(
    db: Session,
    storage: ObjectStorageBackend,
    req: AccountDeletionRequest,
) -> tuple[list[str], list[str], int, str | None]:
    """Delete pending CropImage blobs one by one; retain failed keys for safe retry."""
    pending = list(req.pending_object_keys or [])
    still_pending: list[str] = []
    failed: list[str] = []
    deleted_now = 0
    last_error_code: str | None = None

    for key in pending:
        try:
            storage.delete(key)
        except Exception as exc:
            still_pending.append(key)
            failed.append(key)
            last_error_code = type(exc).__name__
            logger.warning(
                "privacy_deletion_object_failed",
                extra={
                    "extra_fields": {
                        "deletion_request_id": str(req.id),
                        "error_type": last_error_code,
                    }
                },
            )
            continue

        img_row = db.scalar(sa.select(CropImage).where(CropImage.object_key == key))
        if img_row is not None:
            db.delete(img_row)
        deleted_now += 1

    return still_pending, failed, deleted_now, last_error_code


def initiate_and_process_account_deletion(
    db: Session,
    storage: ObjectStorageBackend,
    user: User,
    *,
    queue: TaskQueueBackend | None = None,
    request_id: str | None = None,
    metrics: MetricsRegistry | None = None,
) -> AccountDeletionRequest:
    """Create or resume durable account deletion, revoking access before storage cleanup."""
    now = datetime.now(UTC)
    existing = db.scalar(
        sa.select(AccountDeletionRequest)
        .where(AccountDeletionRequest.user_id == user.id)
        .order_by(AccountDeletionRequest.requested_at.desc())
        .limit(1)
    )
    if existing is not None and existing.status == "COMPLETED":
        return existing

    if existing is None:
        user_obs_ids = sa.select(Observation.id).where(Observation.submitted_by == user.id)
        img_keys = [
            str(k)
            for k in db.scalars(
                sa.select(CropImage.object_key).where(CropImage.observation_id.in_(user_obs_ids))
            ).all()
        ]
        active_sessions = db.scalars(
            sa.select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        for sess in active_sessions:
            sess.revoked_at = now

        # Immediately block further logins, token refreshes, uploads, and reads.
        user.status = "PENDING_DELETION"
        retention_summary = _scrub_user_database_records(db, user, now)

        req = AccountDeletionRequest(
            user_id=user.id,
            status="PROCESSING",
            requested_at=now,
            attempts=0,
            max_attempts=5,
            total_objects=len(img_keys),
            deleted_objects=0,
            pending_object_keys=img_keys,
            failed_object_keys=[],
            sessions_revoked=len(active_sessions),
            db_scrubbed=True,
            retention_summary=retention_summary,
            updated_at=now,
        )
        db.add(req)
        db.commit()
        db.refresh(req)
    else:
        req = existing
        # Guarantee any stray active sessions are revoked and account remains blocked.
        active_sessions = db.scalars(
            sa.select(AuthSession).where(
                AuthSession.user_id == user.id,
                AuthSession.revoked_at.is_(None),
            )
        ).all()
        for sess in active_sessions:
            sess.revoked_at = now
        if active_sessions:
            req.sessions_revoked += len(active_sessions)
        if not req.db_scrubbed:
            req.retention_summary = _scrub_user_database_records(db, user, now)
            req.db_scrubbed = True
        if req.status != "COMPLETED":
            user.status = "PENDING_DELETION"
            req.status = "PROCESSING"
        db.commit()

    return process_account_deletion(
        db,
        storage,
        req.id,
        queue=queue,
        request_id=request_id,
        metrics=metrics,
    )


def process_account_deletion(
    db: Session,
    storage: ObjectStorageBackend,
    deletion_request_id: UUID,
    *,
    queue: TaskQueueBackend | None = None,
    request_id: str | None = None,
    metrics: MetricsRegistry | None = None,
) -> AccountDeletionRequest:
    """Execute one idempotent storage-cleanup attempt for an AccountDeletionRequest."""
    req = db.get(AccountDeletionRequest, deletion_request_id)
    if req is None:
        raise ValueError(f"Deletion request not found: {deletion_request_id}")
    if req.status == "COMPLETED":
        return req

    user = db.get(User, req.user_id)
    if user is None:
        req.status = "FAILED"
        req.last_error_code = "USER_NOT_FOUND"
        db.commit()
        return req

    now = datetime.now(UTC)
    req.attempts += 1
    req.status = "PROCESSING"
    req.updated_at = now

    still_pending, failed_keys, deleted_now, last_error_code = _cleanup_storage_objects(
        db, storage, req
    )
    req.pending_object_keys = still_pending
    req.failed_object_keys = failed_keys
    req.deleted_objects += deleted_now
    req.last_error_code = last_error_code
    req.updated_at = datetime.now(UTC)

    if not still_pending:
        req.status = "COMPLETED"
        req.completed_at = datetime.now(UTC)
        user.status = "ERASED"
        record_audit_event(
            db,
            action="users.erased",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            request_id=request_id,
            metadata={
                "deletion_request_id": str(req.id),
                "revoked_sessions": req.sessions_revoked,
                "objects_total": req.total_objects,
                "objects_deleted": req.deleted_objects,
                "attempts": req.attempts,
            },
        )
        db.commit()
        if metrics is not None:
            metrics.record_privacy_deletion("COMPLETED")
        return req

    # Never falsely mark ERASED while any object cleanup remains pending.
    req.status = "FAILED" if req.attempts >= req.max_attempts else "PARTIAL_FAILURE"
    user.status = "PENDING_DELETION"
    record_audit_event(
        db,
        action="users.erasure_partial",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        request_id=request_id,
        metadata={
            "deletion_request_id": str(req.id),
            "status": req.status,
            "objects_total": req.total_objects,
            "objects_deleted": req.deleted_objects,
            "objects_pending": len(still_pending),
            "error_type": last_error_code,
            "attempts": req.attempts,
        },
    )
    db.commit()
    if metrics is not None:
        metrics.record_privacy_deletion(req.status)

    if queue is not None and req.status == "PARTIAL_FAILURE":
        try:
            queue.enqueue(
                BackgroundJob(
                    task_name="privacy.process_account_deletion",
                    payload={"deletion_request_id": str(req.id)},
                    request_id=request_id,
                    correlation_id=str(req.id),
                    max_attempts=3,
                )
            )
        except Exception as exc:  # noqa: BLE001
            # PostgreSQL holds authoritative PARTIAL_FAILURE state; do not turn HTTP 202 into 500
            # when Redis is transiently unavailable during retry scheduling.
            logger.warning(
                "privacy_deletion_enqueue_failed",
                extra={
                    "extra_fields": {
                        "deletion_request_id": str(req.id),
                        "error_type": type(exc).__name__,
                    }
                },
            )
    return req
