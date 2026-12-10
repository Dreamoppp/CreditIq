from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_roles
from app.core.security import ROLE_ADMIN
from app.database.session import get_db
from app.models.auth import Role, User
from app.schemas.auth import (
    AdminUserCreateRequest,
    AdminUserRoleUpdateRequest,
    AdminUserStatusUpdateRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_event
from app.services.auth_service import _to_user_response, admin_create_user

router = APIRouter(prefix="/users", tags=["User Administration"])


@router.get("", response_model=list[UserResponse])
def list_users(
    _admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = db.scalars(select(User).options(joinedload(User.role)).order_by(User.id)).all()
    return [_to_user_response(u) for u in users]


@router.post("", response_model=UserResponse, status_code=201)
def create_user(
    payload: AdminUserCreateRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip = request.client.host if request.client else None
    return admin_create_user(db, admin, payload, ip)


@router.patch("/{user_id}/role", response_model=UserResponse)
def update_user_role(
    user_id: int,
    payload: AdminUserRoleUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    target_role = db.scalar(select(Role).where(Role.name == payload.role_name))
    if target_role is None:
        raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'.")

    old_role = user.role.name
    user.role_id = target_role.id
    ip = request.client.host if request.client else None
    record_audit_event(
        db,
        actor_id=admin.id,
        actor_email=admin.email,
        action="user.role_changed",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip,
        details={"target_email": user.email, "old_role": old_role, "new_role": target_role.name},
    )
    db.commit()
    db.refresh(user, attribute_names=["role"])
    return _to_user_response(user)


@router.patch("/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: int,
    payload: AdminUserStatusUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles(ROLE_ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    if user_id == admin.id and not payload.is_active:
        raise HTTPException(status_code=400, detail="Administrators cannot deactivate their own account.")

    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    user.is_active = payload.is_active
    ip = request.client.host if request.client else None
    record_audit_event(
        db,
        actor_id=admin.id,
        actor_email=admin.email,
        action="user.status_changed",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip,
        details={"target_email": user.email, "is_active": payload.is_active},
    )
    db.commit()
    db.refresh(user)
    return _to_user_response(user)
