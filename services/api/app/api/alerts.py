"""Alerts & in-app notification acknowledgement routes (/api/v1/alerts)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.schemas_pest_risk import AlertAcknowledgeResponse, AlertResponse
from app.core.logging import request_id_ctx
from app.core.rbac import AuthContext, get_auth_context, get_db_session
from app.core.schemas import PaginatedResponse, PaginationMeta
from app.db.models import Alert, Membership, Notification
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api/v1/alerts", tags=["Alerts & Notifications"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


@router.get("/", response_model=PaginatedResponse[AlertResponse])
def list_alerts(
    category: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    active_only: bool = Query(default=True),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[AlertResponse]:
    stmt = sa.select(Alert)
    if not auth.is_global_admin:
        active_org_ids = db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == auth.user.id,
                Membership.status == "ACTIVE",
            )
        ).all()
        if active_org_ids:
            stmt = stmt.where(
                sa.or_(
                    Alert.organization_id.is_(None),
                    Alert.organization_id.in_(active_org_ids),
                )
            )
        else:
            stmt = stmt.where(Alert.organization_id.is_(None))

    if category is not None:
        stmt = stmt.where(Alert.category == category.strip().upper())
    if severity is not None:
        stmt = stmt.where(Alert.severity == severity.strip().upper())

    now = datetime.now(UTC)
    rows = db.scalars(stmt.order_by(Alert.issued_at.desc())).all()
    if active_only:
        rows = [
            a for a in rows if a.expires_at is None or _ensure_utc(a.expires_at) >= now
        ]

    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    notif_map: dict[UUID, Notification] = {}
    if page_rows:
        alert_ids = [a.id for a in page_rows]
        notifs = db.scalars(
            sa.select(Notification).where(
                Notification.user_id == auth.user.id,
                Notification.alert_id.in_(alert_ids),
            )
        ).all()
        for n in notifs:
            if n.alert_id is not None:
                notif_map[n.alert_id] = n

    items = []
    for a in page_rows:
        notif = notif_map.get(a.id)
        ack_at = notif.read_at if notif is not None else None
        items.append(
            AlertResponse(
                id=a.id,
                organization_id=a.organization_id,
                severity=a.severity,
                category=a.category,
                title=a.title,
                message=a.message,
                source_risk_id=a.source_risk_id,
                issued_at=a.issued_at,
                expires_at=a.expires_at,
                acknowledged=(ack_at is not None),
                acknowledged_at=ack_at,
                is_simulated=a.is_simulated,
            )
        )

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


@router.patch("/{alert_id}/acknowledge", response_model=AlertAcknowledgeResponse)
def acknowledge_alert(
    alert_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> AlertAcknowledgeResponse:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested alert could not be found in your scope.",
        )
    if alert.organization_id is not None and not auth.is_global_admin:
        membership = db.scalar(
            sa.select(Membership.id).where(
                Membership.user_id == auth.user.id,
                Membership.organization_id == alert.organization_id,
                Membership.status == "ACTIVE",
            )
        )
        if membership is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="The requested alert could not be found in your scope.",
            )

    now = datetime.now(UTC)
    notif = db.scalar(
        sa.select(Notification).where(
            Notification.user_id == auth.user.id,
            Notification.alert_id == alert.id,
        )
    )
    if notif is None:
        notif = Notification(
            organization_id=alert.organization_id,
            user_id=auth.user.id,
            alert_id=alert.id,
            channel="IN_APP",
            status="READ",
            read_at=now,
            sent_at=now,
        )
        db.add(notif)
        db.flush()
    else:
        notif.status = "READ"
        notif.read_at = now
        if notif.sent_at is None:
            notif.sent_at = now

    record_audit_event(
        db,
        action="alerts.acknowledge",
        resource_type="alert",
        resource_id=alert.id,
        actor_user_id=auth.user.id,
        organization_id=alert.organization_id,
        request_id=request_id_ctx.get(),
    )
    db.commit()
    db.refresh(notif)
    return AlertAcknowledgeResponse(
        alert_id=alert.id,
        notification_id=notif.id,
        status=notif.status,
        read_at=now,
    )
