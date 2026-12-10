from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit, get_current_user
from app.database.session import get_db
from app.models.auth import User
from app.schemas.auth import (
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserProfileUpdateRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import (
    _to_user_response,
    login_user,
    refresh_user_tokens,
    register_public_user,
    update_own_profile,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(enforce_rate_limit)])
def register(payload: UserRegisterRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    ip = request.client.host if request.client else None
    return register_public_user(db, payload, ip)


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(enforce_rate_limit)])
def login(payload: UserLoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    ip = request.client.host if request.client else None
    return login_user(db, payload, ip)


@router.post("/refresh", response_model=TokenResponse, dependencies=[Depends(enforce_rate_limit)])
def refresh(payload: RefreshTokenRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return refresh_user_tokens(db, payload.refresh_token)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(current_user)


@router.patch("/me", response_model=UserResponse)
def patch_me(
    payload: UserProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip = request.client.host if request.client else None
    return update_own_profile(db, current_user, payload, ip)
