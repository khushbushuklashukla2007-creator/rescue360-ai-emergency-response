"""Authentication routes: register, login, refresh, and current user."""

import json

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.common import AccountStatus, ResponderVerificationStatus, UserRole
from app.models.support import AuditLog
from app.models.users import ResponderProfile, User, VictimProfile
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


def _build_token_response(user: User) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role.value),
        refresh_token=create_refresh_token(user.id, user.role.value),
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Register a new victim or responder account.

    Responders start in `pending` verification status until an Admin verifies them.
    """
    normalized_email = payload.email.lower().strip()
    phone = payload.phone.strip() if payload.phone else None

    filters = [User.email == normalized_email]
    if phone:
        filters.append(User.phone == phone)

    existing = db.query(User).filter(or_(*filters)).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email or phone already exists",
        )

    role = UserRole(payload.role)
    account_status = (
        AccountStatus.PENDING_VERIFICATION
        if role == UserRole.RESPONDER
        else AccountStatus.ACTIVE
    )

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        phone=phone,
        password_hash=hash_password(payload.password),
        role=role,
        account_status=account_status,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if role == UserRole.VICTIM:
        db.add(VictimProfile(user_id=user.id))
    elif role == UserRole.RESPONDER:
        db.add(
            ResponderProfile(
                user_id=user.id,
                verification_status=ResponderVerificationStatus.PENDING,
                capabilities=payload.capabilities,
                badge_or_id_ref=payload.badge_or_id_ref,
                is_available=False,
            )
        )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="auth.register",
            target_type="user",
            target_id=user.id,
            metadata_json=json.dumps({"role": role.value}),
        )
    )
    db.commit()

    created_user = (
        db.query(User)
        .options(joinedload(User.victim_profile), joinedload(User.responder_profile))
        .filter(User.id == user.id)
        .first()
    )
    assert created_user is not None
    return _build_token_response(created_user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticate an existing user with email and password."""
    normalized_email = payload.email.lower().strip()
    user = (
        db.query(User)
        .options(joinedload(User.victim_profile), joinedload(User.responder_profile))
        .filter(User.email == normalized_email)
        .first()
    )

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active or user.account_status == AccountStatus.SUSPENDED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended or inactive",
        )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            action="auth.login",
            target_type="user",
            target_id=user.id,
            metadata_json=json.dumps({"role": user.role.value}),
        )
    )
    db.commit()
    return _build_token_response(user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Issue new access and refresh tokens using a valid refresh token."""
    try:
        token_data = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        ) from exc

    user_id = token_data.get("sub")
    user = (
        db.query(User)
        .options(joinedload(User.victim_profile), joinedload(User.responder_profile))
        .filter(User.id == user_id)
        .first()
    )
    if user is None or not user.is_active or user.account_status == AccountStatus.SUSPENDED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive",
        )

    return _build_token_response(user)


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    """Return the currently authenticated user's profile."""
    return UserOut.model_validate(current_user)
