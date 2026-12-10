from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.security import ROLE_ADMIN, ROLE_AUDITOR
from app.database.session import get_db
from app.models.auth import User
from app.models.governance import ApplicationSetting, AuditLog
from app.schemas.governance import (
    AuditLogItem,
    AuditLogListResponse,
    SettingItemResponse,
    SettingUpdateRequest,
)
from app.services.audit_service import record_audit_event

router = APIRouter(tags=["Governance, Settings & Audit Logs"])


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    action: Optional[str] = Query(default=None),
    actor_email: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _user: User = Depends(require_roles(ROLE_ADMIN, ROLE_AUDITOR)),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
        count_stmt = count_stmt.where(AuditLog.action.ilike(f"%{action.strip()}%"))
    if actor_email:
        stmt = stmt.where(AuditLog.actor_email.ilike(f"%{actor_email.strip()}%"))
        count_stmt = count_stmt.where(AuditLog.actor_email.ilike(f"%{actor_email.strip()}%"))

    total = int(db.scalar(count_stmt) or 0)
    rows = db.scalars(
        stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return AuditLogListResponse(
        items=[
            AuditLogItem(
                id=r.id,
                actor_id=r.actor_id,
                actor_email=r.actor_email,
                action=r.action,
                resource_type=r.resource_type,
                resource_id=r.resource_id,
                ip_address=r.ip_address,
                details=r.details_json,
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/settings", response_model=list[SettingItemResponse])
def list_settings(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SettingItemResponse]:
    rows = db.scalars(select(ApplicationSetting).order_by(ApplicationSetting.key)).all()
    return [
        SettingItemResponse(
            key=r.key,
            value=r.value_json,
            description=r.description,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.patch("/settings/{key}", response_model=SettingItemResponse)
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> SettingItemResponse:
    setting = db.scalar(select(ApplicationSetting).where(ApplicationSetting.key == key))
    if setting is None:
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found.")

    if key == "risk_thresholds":
        low = float(payload.value.get("low_risk_max", -1))
        med = float(payload.value.get("medium_risk_max", -1))
        if not (0.05 <= low < med <= 0.95):
            raise HTTPException(
                status_code=400,
                detail="risk_thresholds require 0.05 <= low_risk_max < medium_risk_max <= 0.95.",
            )

    old_val = setting.value_json
    setting.value_json = payload.value
    setting.updated_by = admin.id

    record_audit_event(
        db,
        actor_id=admin.id,
        actor_email=admin.email,
        action="settings.updated",
        resource_type="application_setting",
        resource_id=key,
        ip_address=request.client.host if request.client else None,
        details={"old_value": old_val, "new_value": payload.value},
    )
    db.commit()
    db.refresh(setting)
    return SettingItemResponse(
        key=setting.key,
        value=setting.value_json,
        description=setting.description,
        updated_at=setting.updated_at,
    )
