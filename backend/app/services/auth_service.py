from datetime import datetime, timezone
from typing import Optional

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import (
    ROLE_ANALYST,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.models.auth import Role, User
from app.schemas.auth import (
    AdminUserCreateRequest,
    TokenResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.audit_service import record_audit_event


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name,
        is_active=user.is_active,
        created_at=user.created_at,
        last_login_at=user.last_login_at,
    )


def _issue_tokens(user: User) -> TokenResponse:
    settings = get_settings()
    access = create_access_token(user.id, user.email, user.role.name)
    refresh = create_refresh_token(user.id, user.email, user.role.name)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=_to_user_response(user),
    )


def register_public_user(db: Session, payload: UserRegisterRequest, ip_address: Optional[str]) -> TokenResponse:
    if payload.role is not None and payload.role != ROLE_ANALYST:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration cannot assign privileged roles. Only Risk Analyst is permitted.",
        )

    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    analyst_role = db.scalar(select(Role).where(Role.name == ROLE_ANALYST))
    if analyst_role is None:
        raise HTTPException(status_code=500, detail="Default Risk Analyst role is not initialized.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=analyst_role.id,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    db.refresh(user, attribute_names=["role"])

    record_audit_event(
        db,
        actor_id=user.id,
        actor_email=user.email,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        details={"role": analyst_role.name},
    )
    db.commit()
    return _issue_tokens(user)


def login_user(db: Session, payload: UserLoginRequest, ip_address: Optional[str]) -> TokenResponse:
    email_norm = payload.email.lower()
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.email == email_norm))
    if user is None or not verify_password(payload.password, user.hashed_password):
        record_audit_event(
            db,
            actor_id=user.id if user else None,
            actor_email=email_norm,
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else None,
            ip_address=ip_address,
            details={"reason": "invalid_credentials"},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This user account is deactivated.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    record_audit_event(
        db,
        actor_id=user.id,
        actor_email=user.email,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        details={"role": user.role.name},
    )
    db.commit()
    return _issue_tokens(user)


def refresh_user_tokens(db: Session, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_refresh_token(refresh_token)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or not found.",
        )
    return _issue_tokens(user)


def update_own_profile(db: Session, user: User, payload: UserProfileUpdateRequest, ip_address: Optional[str]) -> UserResponse:
    changed = []
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changed.append("full_name")
    if payload.new_password is not None:
        if not payload.current_password or not verify_password(payload.current_password, user.hashed_password):
            raise HTTPException(status_code=400, detail="Current password is required and must match.")
        user.hashed_password = hash_password(payload.new_password)
        changed.append("password")

    if changed:
        record_audit_event(
            db,
            actor_id=user.id,
            actor_email=user.email,
            action="user.profile_updated",
            resource_type="user",
            resource_id=str(user.id),
            ip_address=ip_address,
            details={"fields": changed},
        )
    db.commit()
    db.refresh(user)
    return _to_user_response(user)


def admin_create_user(
    db: Session, admin_user: User, payload: AdminUserCreateRequest, ip_address: Optional[str]
) -> UserResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise HTTPException(status_code=409, detail="Email already registered.")

    role = db.scalar(select(Role).where(Role.name == payload.role_name))
    if role is None:
        raise HTTPException(status_code=400, detail=f"Unknown role '{payload.role_name}'.")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.refresh(user, attribute_names=["role"])

    record_audit_event(
        db,
        actor_id=admin_user.id,
        actor_email=admin_user.email,
        action="user.created_by_admin",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=ip_address,
        details={"target_email": user.email, "role": role.name},
    )
    db.commit()
    return _to_user_response(user)
