"""Health check and Phase 1 RBAC verification endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.database import engine, get_db
from app.core.security import utc_now
from app.models.common import ResponderVerificationStatus, UserRole
from app.models.users import User
from app.schemas.auth import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API health and live database connectivity."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed",
        ) from exc

    return HealthResponse(
        status="ok",
        app=settings.APP_NAME,
        environment=settings.APP_ENV,
        database="connected",
        database_dialect=engine.dialect.name,
        timestamp_utc=utc_now(),
    )


@router.get("/rbac/victim-check", tags=["RBAC"])
def victim_check(current_user: User = Depends(require_roles(UserRole.VICTIM))) -> dict:
    return {"ok": True, "role": current_user.role.value, "user_id": current_user.id}


@router.get("/rbac/responder-check", tags=["RBAC"])
def responder_check(current_user: User = Depends(require_roles(UserRole.RESPONDER))) -> dict:
    profile = current_user.responder_profile
    verification = profile.verification_status.value if profile else "missing"
    return {
        "ok": True,
        "role": current_user.role.value,
        "user_id": current_user.id,
        "verification_status": verification,
        "eligible_for_dispatch": (
            profile is not None
            and profile.verification_status == ResponderVerificationStatus.VERIFIED
        ),
    }


@router.get("/rbac/admin-check", tags=["RBAC"])
def admin_check(current_user: User = Depends(require_roles(UserRole.ADMIN))) -> dict:
    return {"ok": True, "role": current_user.role.value, "user_id": current_user.id}
