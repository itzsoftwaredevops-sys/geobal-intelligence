"""Audited report generation, status, and short-lived export downloads (/api/v1/reports)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.adapters.queue import BackgroundJob
from app.api.institutions import collect_regional_indicators, resolve_authorized_org_ids
from app.api.schemas_food_security import (
    ReportDownloadResponse,
    ReportGenerateRequest,
    ReportResponse,
    ReportStatusResponse,
)
from app.core.logging import request_id_ctx
from app.core.rbac import (
    AuthContext,
    get_auth_context,
    get_db_session,
    require_org_permission,
)
from app.core.schemas import PaginatedResponse, PaginationMeta, ReportFormat, ReportType
from app.db.models import Membership, Report
from app.services.audit import record_audit_event
from app.services.food_security import SIMULATED_DATA_BANNER, render_report_bytes

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Authorized Exports"])

_EXT_MAP: dict[str, tuple[str, str]] = {
    "CSV": ("text/csv; charset=utf-8", "csv"),
    "JSON": ("application/json", "json"),
    "GEOJSON": ("application/geo+json", "geojson"),
}


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _load_report_in_scope(db: Session, auth: AuthContext, report_id: UUID) -> Report:
    rep = db.get(Report, report_id)
    if rep is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The requested report could not be found in your scope.",
        )
    if auth.is_global_admin:
        return rep
    require_org_permission(db, auth, rep.organization_id, "orgs:read")
    return rep


def _to_report_resp(rep: Report) -> ReportResponse:
    report_status: Literal["READY", "PENDING"] = "READY" if rep.object_key else "PENDING"
    return ReportResponse(
        id=rep.id,
        organization_id=rep.organization_id,
        created_by=rep.created_by,
        report_type=rep.report_type,
        format=rep.format,
        scope_filters=dict(rep.scope_filters or {}),
        status=report_status,
        contains_simulated=rep.contains_simulated,
        simulated_data_banner=SIMULATED_DATA_BANNER if rep.contains_simulated else None,
        created_at=_ensure_utc(rep.created_at),
    )


@router.post("/generate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: ReportGenerateRequest,
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ReportResponse:
    settings = request.app.state.settings
    require_org_permission(db, auth, payload.organization_id, "orgs:read")

    if payload.report_type == ReportType.REGIONAL_FOOD_SECURITY:
        target_org_ids = resolve_authorized_org_ids(
            db,
            auth,
            requested_org_id=None,
            country_code=payload.country_code,
        )
        if payload.organization_id not in target_org_ids and not auth.is_global_admin:
            target_org_ids = [payload.organization_id, *target_org_ids]
    else:
        target_org_ids = [payload.organization_id]

    indicators, overview = collect_regional_indicators(
        db,
        org_ids=target_org_ids,
        k_threshold=settings.foodsecurity_k_anonymity_min_farms,
        include_simulated=payload.include_simulated,
    )
    contains_sim = bool(overview["contains_simulated"]) or any(
        i.contains_simulated for i in indicators
    )
    now = datetime.now(UTC)
    scope_filters: dict[str, object] = {
        "organization_id": str(payload.organization_id),
        "country_code": payload.country_code.upper() if payload.country_code else None,
        "include_simulated": payload.include_simulated,
        "k_anonymity_threshold": settings.foodsecurity_k_anonymity_min_farms,
        "authorized_org_count": len(target_org_ids),
    }

    content_bytes, content_type, ext = render_report_bytes(
        report_type=payload.report_type,
        report_format=payload.format,
        organization_id=str(payload.organization_id),
        generated_at=now,
        scope_filters=scope_filters,
        overview_summary=dict(overview),
        indicators=indicators,
        contains_simulated=contains_sim,
    )

    rep = Report(
        organization_id=payload.organization_id,
        created_by=auth.user.id,
        report_type=payload.report_type.value,
        scope_filters=scope_filters,
        object_key=None,
        format=payload.format.value,
        contains_simulated=contains_sim,
    )
    db.add(rep)
    db.flush()

    object_key = f"orgs/{payload.organization_id}/reports/{rep.id}.{ext}"
    request.app.state.storage.put_bytes(object_key, content_bytes, content_type)
    rep.object_key = object_key

    record_audit_event(
        db,
        action="reports.generate",
        resource_type="report",
        resource_id=rep.id,
        actor_user_id=auth.user.id,
        organization_id=payload.organization_id,
        request_id=request_id_ctx.get(),
        metadata={
            "report_type": rep.report_type,
            "format": rep.format,
            "contains_simulated": contains_sim,
            "regions_total": len(indicators),
            "regions_suppressed": sum(1 for i in indicators if i.k_anonymity_suppressed),
        },
    )
    db.commit()
    db.refresh(rep)

    request.app.state.queue.enqueue(
        BackgroundJob(
            task_name="reports.post_export_audit",
            payload={
                "report_id": str(rep.id),
                "organization_id": str(rep.organization_id),
                "report_type": rep.report_type,
                "format": rep.format,
                "contains_simulated": contains_sim,
            },
            request_id=request_id_ctx.get(),
        )
    )
    return _to_report_resp(rep)


@router.get("/", response_model=PaginatedResponse[ReportResponse])
def list_reports(
    organization_id: UUID | None = Query(default=None),
    report_type: ReportType | None = Query(default=None),
    report_format: ReportFormat | None = Query(default=None, alias="format"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> PaginatedResponse[ReportResponse]:
    stmt = sa.select(Report)
    if organization_id is not None:
        require_org_permission(db, auth, organization_id, "orgs:read")
        stmt = stmt.where(Report.organization_id == organization_id)
    elif not auth.is_global_admin:
        active_org_ids = db.scalars(
            sa.select(Membership.organization_id).where(
                Membership.user_id == auth.user.id,
                Membership.status == "ACTIVE",
            )
        ).all()
        if not active_org_ids:
            return PaginatedResponse(
                data=[],
                meta=PaginationMeta(
                    page=page,
                    page_size=page_size,
                    total_items=0,
                    total_pages=0,
                    request_id=request_id_ctx.get(),
                    contains_simulated=False,
                ),
            )
        stmt = stmt.where(Report.organization_id.in_(active_org_ids))

    if report_type is not None:
        stmt = stmt.where(Report.report_type == report_type.value)
    if report_format is not None:
        stmt = stmt.where(Report.format == report_format.value)

    total = int(db.scalar(sa.select(sa.func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(
        stmt.order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_report_resp(r) for r in rows]
    return PaginatedResponse(
        data=items,
        meta=PaginationMeta(
            page=page,
            page_size=page_size,
            total_items=total,
            total_pages=math.ceil(total / page_size) if total else 0,
            request_id=request_id_ctx.get(),
            contains_simulated=any(i.contains_simulated for i in items),
        ),
    )


@router.get("/{report_id}/status", response_model=ReportStatusResponse)
def get_report_status(
    report_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ReportStatusResponse:
    rep = _load_report_in_scope(db, auth, report_id)
    report_status: Literal["READY", "PENDING"] = "READY" if rep.object_key else "PENDING"
    return ReportStatusResponse(
        id=rep.id,
        organization_id=rep.organization_id,
        report_type=rep.report_type,
        format=rep.format,
        status=report_status,
        contains_simulated=rep.contains_simulated,
        created_at=_ensure_utc(rep.created_at),
    )


@router.get("/{report_id}/download", response_model=None)
def download_report(
    report_id: UUID,
    request: Request,
    inline: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db_session),
) -> ReportDownloadResponse | Response:
    rep = _load_report_in_scope(db, auth, report_id)
    if not rep.object_key:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report artifact is not yet ready for download.",
        )

    record_audit_event(
        db,
        action="reports.download",
        resource_type="report",
        resource_id=rep.id,
        actor_user_id=auth.user.id,
        organization_id=rep.organization_id,
        request_id=request_id_ctx.get(),
        metadata={"inline": inline, "format": rep.format},
    )
    db.commit()

    if inline:
        data = request.app.state.storage.get_bytes(rep.object_key)
        mime, ext = _EXT_MAP.get(rep.format, ("application/octet-stream", "bin"))
        return Response(
            content=data,
            media_type=mime,
            headers={
                "Content-Disposition": f'attachment; filename="geobal-{rep.id}.{ext}"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    settings = request.app.state.settings
    ttl = min(settings.report_presign_ttl_seconds, settings.s3_presign_ttl_seconds)
    url = request.app.state.storage.presign_url(rep.object_key, method="GET", expires_in=ttl)
    return ReportDownloadResponse(
        id=rep.id,
        format=rep.format,
        download_url=url,
        expires_in_seconds=ttl,
        contains_simulated=rep.contains_simulated,
        simulated_data_banner=SIMULATED_DATA_BANNER if rep.contains_simulated else None,
    )