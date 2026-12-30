"""Responder availability, nearby discovery, atomic rescue acceptance, and live GPS endpoints."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_verified_responder
from app.core.database import get_db
from app.core.security import utc_now
from app.core.ws_manager import ws_manager
from app.models.common import (
    AssignmentState,
    EmergencyStatus,
    ResponderVerificationStatus,
)
from app.models.emergencies import (
    Emergency,
    EmergencyStatusHistory,
    ResponderAssignment,
    ResponderLocationUpdate,
)
from app.models.support import AuditLog
from app.models.users import ResponderProfile, User
from app.schemas.domain import (
    EmergencyDetailOut,
    EmergencySummaryOut,
    NearbyResponderOut,
    ResponderAvailabilityRequest,
    ResponderLocationUpdateRequest,
)
from app.services.emergency_service import build_detail, build_summary, haversine_km

router = APIRouter(prefix="/responders", tags=["Responders"])


@router.get("/nearby", response_model=list[NearbyResponderOut])
def get_nearby_responders(
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[NearbyResponderOut]:
    """Return admin-verified, available responders sorted by distance when coordinates given."""
    rows = (
        db.query(ResponderProfile, User)
        .join(User, User.id == ResponderProfile.user_id)
        .filter(
            ResponderProfile.verification_status == ResponderVerificationStatus.VERIFIED,
            ResponderProfile.is_available.is_(True),
        )
        .all()
    )
    results = []
    for rp, user in rows:
        dist = None
        if (
            latitude is not None
            and longitude is not None
            and rp.last_latitude is not None
            and rp.last_longitude is not None
        ):
            dist = haversine_km(latitude, longitude, rp.last_latitude, rp.last_longitude)
        results.append(
            NearbyResponderOut(
                user_id=user.id,
                full_name=user.full_name,
                capabilities=rp.capabilities,
                verification_status=rp.verification_status,
                is_available=rp.is_available,
                last_latitude=rp.last_latitude,
                last_longitude=rp.last_longitude,
                last_location_at=rp.last_location_at,
                distance_km=dist,
            )
        )
    results.sort(key=lambda r: (r.distance_km is None, r.distance_km or 0.0))
    return results


@router.post("/availability")
def set_availability(
    payload: ResponderAvailabilityRequest,
    current_user: User = Depends(require_verified_responder),
    db: Session = Depends(get_db),
) -> dict:
    """Toggle online/offline availability (verified responders only)."""
    rp = db.query(ResponderProfile).filter(ResponderProfile.user_id == current_user.id).first()
    assert rp is not None
    rp.is_available = payload.is_available
    if payload.latitude is not None and payload.longitude is not None:
        rp.last_latitude = payload.latitude
        rp.last_longitude = payload.longitude
        rp.last_location_at = utc_now()
    db.commit()
    return {
        "ok": True,
        "is_available": rp.is_available,
        "last_latitude": rp.last_latitude,
        "last_longitude": rp.last_longitude,
    }


@router.get("/requests", response_model=list[EmergencySummaryOut])
def list_open_requests(
    _current_user: User = Depends(require_verified_responder),
    db: Session = Depends(get_db),
) -> list[EmergencySummaryOut]:
    rows = (
        db.query(Emergency)
        .filter(Emergency.status == EmergencyStatus.REPORTED)
        .order_by(Emergency.created_at.desc())
        .all()
    )
    return [build_summary(db, row) for row in rows]


@router.post("/accept/{emergency_id}", response_model=EmergencyDetailOut)
async def accept_emergency(
    emergency_id: str,
    current_user: User = Depends(require_verified_responder),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    """Atomically accept an open emergency so two responders cannot claim the same SOS."""
    now = utc_now()

    # Verify existence first for accurate 404 vs 409 response
    existing = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")

    # Atomic conditional UPDATE: succeeds for exactly one responder!
    stmt = (
        update(Emergency)
        .where(
            Emergency.id == emergency_id,
            Emergency.status == EmergencyStatus.REPORTED,
        )
        .values(status=EmergencyStatus.ACCEPTED, updated_at=now)
    )
    result = db.execute(stmt)
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Emergency has already been accepted, resolved, or cancelled",
        )

    assignment = ResponderAssignment(
        emergency_id=emergency_id,
        responder_user_id=current_user.id,
        assignment_state=AssignmentState.ACCEPTED,
        assigned_at=now,
        accepted_at=now,
        notes="Accepted by verified responder",
    )
    db.add(assignment)
    db.add(
        EmergencyStatusHistory(
            emergency_id=emergency_id,
            previous_status=EmergencyStatus.REPORTED,
            new_status=EmergencyStatus.ACCEPTED,
            actor_user_id=current_user.id,
            reason=f"Accepted by {current_user.full_name}",
            created_at=now,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="responder.accepted",
            target_type="emergency",
            target_id=emergency_id,
            metadata_json=json.dumps({"responder_name": current_user.full_name}),
            created_at=now,
        )
    )
    db.commit()

    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    assert emg is not None

    await ws_manager.broadcast(
        emergency_id,
        {
            "event": "responder_accepted",
            "emergency_id": emergency_id,
            "reference_code": emg.reference_code,
            "responder_user_id": current_user.id,
            "responder_name": current_user.full_name,
            "status": EmergencyStatus.ACCEPTED.value,
            "timestamp_utc": now.isoformat(),
        },
    )
    return build_detail(db, emg)


@router.post("/reject/{emergency_id}")
def reject_emergency(
    emergency_id: str,
    current_user: User = Depends(require_verified_responder),
    db: Session = Depends(get_db),
) -> dict:
    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")

    now = utc_now()
    db.add(
        ResponderAssignment(
            emergency_id=emergency_id,
            responder_user_id=current_user.id,
            assignment_state=AssignmentState.REJECTED,
            assigned_at=now,
            notes="Declined by responder",
        )
    )
    db.commit()
    return {"ok": True, "emergency_id": emergency_id, "state": "rejected"}


@router.post("/location")
async def update_responder_location(
    payload: ResponderLocationUpdateRequest,
    current_user: User = Depends(require_verified_responder),
    db: Session = Depends(get_db),
) -> dict:
    """Record live responder GPS update for an active rescue assignment and broadcast via WS."""
    assignment = (
        db.query(ResponderAssignment)
        .filter(
            ResponderAssignment.emergency_id == payload.emergency_id,
            ResponderAssignment.responder_user_id == current_user.id,
            ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
        )
        .first()
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No active accepted assignment for this emergency",
        )

    now = utc_now()
    loc = ResponderLocationUpdate(
        responder_user_id=current_user.id,
        assignment_id=assignment.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        recorded_at=now,
    )
    db.add(loc)

    rp = db.query(ResponderProfile).filter(ResponderProfile.user_id == current_user.id).first()
    if rp:
        rp.last_latitude = payload.latitude
        rp.last_longitude = payload.longitude
        rp.last_location_at = now
    db.commit()

    await ws_manager.broadcast(
        payload.emergency_id,
        {
            "event": "responder_location",
            "emergency_id": payload.emergency_id,
            "responder_user_id": current_user.id,
            "responder_name": current_user.full_name,
            "latitude": payload.latitude,
            "longitude": payload.longitude,
            "accuracy_meters": payload.accuracy_meters,
            "recorded_at": now.isoformat(),
        },
    )
    return {"ok": True, "recorded_at": now}
