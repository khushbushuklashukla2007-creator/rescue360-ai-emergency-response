"""Shared helpers for emergency serialization, tracking tokens, and distance math."""

import hashlib
import math
import secrets

from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.common import AssignmentState, EmergencyStatus, ResponderVerificationStatus, UserRole
from app.models.emergencies import (
    Emergency,
    EmergencyLocation,
    EmergencyStatusHistory,
    ResponderAssignment,
    ResponderLocationUpdate,
)
from app.models.support import AIClassification
from app.models.users import ResponderProfile, User
from app.schemas.domain import (
    AIClassificationOut,
    AssignmentOut,
    EmergencyDetailOut,
    EmergencySummaryOut,
    LocationOut,
    ResponderLocationOut,
    StatusHistoryOut,
)

ACTIVE_STATUSES = {
    EmergencyStatus.REPORTED,
    EmergencyStatus.ACCEPTED,
    EmergencyStatus.EN_ROUTE,
    EmergencyStatus.ARRIVED,
    EmergencyStatus.ASSISTANCE_STARTED,
}


def generate_tracking_token() -> tuple[str, str]:
    """Return (raw_high_entropy_token, sha256_hash)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_tracking_token(raw)


def hash_tracking_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_reference_code(db: Session) -> str:
    count = db.query(Emergency).count() + 1
    suffix = secrets.token_hex(2).upper()
    return f"R360-{count:04d}-{suffix}"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def can_view_emergency(user: User, emergency: Emergency, db: Session) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if emergency.creator_user_id == user.id:
        return True
    if user.role == UserRole.RESPONDER:
        prof = db.query(ResponderProfile).filter(ResponderProfile.user_id == user.id).first()
        if prof and prof.verification_status == ResponderVerificationStatus.VERIFIED:
            if emergency.status == EmergencyStatus.REPORTED:
                return True
            assigned = (
                db.query(ResponderAssignment)
                .filter(
                    ResponderAssignment.emergency_id == emergency.id,
                    ResponderAssignment.responder_user_id == user.id,
                    ResponderAssignment.assignment_state.in_(
                        [AssignmentState.PENDING, AssignmentState.ACCEPTED, AssignmentState.COMPLETED]
                    ),
                )
                .first()
            )
            return assigned is not None
    return False


def build_summary(db: Session, emg: Emergency) -> EmergencySummaryOut:
    creator = db.query(User).filter(User.id == emg.creator_user_id).first()
    latest_loc = (
        db.query(EmergencyLocation)
        .filter(EmergencyLocation.emergency_id == emg.id)
        .order_by(EmergencyLocation.captured_at.desc())
        .first()
    )
    active_asgn = (
        db.query(ResponderAssignment)
        .filter(
            ResponderAssignment.emergency_id == emg.id,
            ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
        )
        .order_by(ResponderAssignment.assigned_at.desc())
        .first()
    )
    asgn_out = None
    if active_asgn:
        resp = db.query(User).filter(User.id == active_asgn.responder_user_id).first()
        asgn_out = AssignmentOut(
            id=active_asgn.id,
            emergency_id=active_asgn.emergency_id,
            responder_user_id=active_asgn.responder_user_id,
            responder_name=resp.full_name if resp else None,
            assignment_state=active_asgn.assignment_state,
            assigned_at=active_asgn.assigned_at,
            accepted_at=active_asgn.accepted_at,
            completed_at=active_asgn.completed_at,
            notes=active_asgn.notes,
        )

    return EmergencySummaryOut(
        id=emg.id,
        reference_code=emg.reference_code,
        creator_user_id=emg.creator_user_id,
        creator_name=creator.full_name if creator else None,
        category=emg.category,
        priority=emg.priority,
        priority_locked_by_human=emg.priority_locked_by_human,
        description=emg.description,
        status=emg.status,
        latest_location=LocationOut.model_validate(latest_loc) if latest_loc else None,
        active_assignment=asgn_out,
        created_at=emg.created_at,
        updated_at=emg.updated_at,
        resolved_at=emg.resolved_at,
        cancelled_at=emg.cancelled_at,
    )


def build_detail(
    db: Session,
    emg: Emergency,
    *,
    raw_tracking_token: str | None = None,
    duplicate_reused: bool = False,
) -> EmergencyDetailOut:
    summary = build_summary(db, emg)
    locs = (
        db.query(EmergencyLocation)
        .filter(EmergencyLocation.emergency_id == emg.id)
        .order_by(EmergencyLocation.captured_at.desc())
        .all()
    )
    assignments = (
        db.query(ResponderAssignment)
        .filter(ResponderAssignment.emergency_id == emg.id)
        .order_by(ResponderAssignment.assigned_at.desc())
        .all()
    )
    resp_ids = {a.responder_user_id for a in assignments}
    resp_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(resp_ids)).all()}
        if resp_ids
        else {}
    )
    asgn_outs = [
        AssignmentOut(
            id=a.id,
            emergency_id=a.emergency_id,
            responder_user_id=a.responder_user_id,
            responder_name=resp_map.get(a.responder_user_id),
            assignment_state=a.assignment_state,
            assigned_at=a.assigned_at,
            accepted_at=a.accepted_at,
            completed_at=a.completed_at,
            notes=a.notes,
        )
        for a in assignments
    ]
    history = (
        db.query(EmergencyStatusHistory)
        .filter(EmergencyStatusHistory.emergency_id == emg.id)
        .order_by(EmergencyStatusHistory.created_at.asc())
        .all()
    )
    latest_cls = (
        db.query(AIClassification)
        .filter(AIClassification.emergency_id == emg.id)
        .order_by(AIClassification.created_at.desc())
        .first()
    )
    latest_resp_loc = None
    active_asgn_ids = [a.id for a in assignments if a.assignment_state in {AssignmentState.ACCEPTED, AssignmentState.COMPLETED}]
    if active_asgn_ids:
        latest_resp_loc = (
            db.query(ResponderLocationUpdate)
            .filter(ResponderLocationUpdate.assignment_id.in_(active_asgn_ids))
            .order_by(ResponderLocationUpdate.recorded_at.desc())
            .first()
        )

    now = utc_now()
    expires = emg.tracking_expires_at
    if expires is not None and expires.tzinfo is None:
        from datetime import timezone
        expires = expires.replace(tzinfo=timezone.utc)
    tracking_active = bool(
        emg.tracking_token_hash
        and emg.tracking_revoked_at is None
        and emg.status in ACTIVE_STATUSES
        and (expires is None or expires > now)
    )

    return EmergencyDetailOut(
        **summary.model_dump(),
        locations=[LocationOut.model_validate(l) for l in locs],
        assignments=asgn_outs,
        status_history=[StatusHistoryOut.model_validate(h) for h in history],
        latest_classification=AIClassificationOut.model_validate(latest_cls) if latest_cls else None,
        latest_responder_location=ResponderLocationOut.model_validate(latest_resp_loc) if latest_resp_loc else None,
        tracking_active=tracking_active,
        tracking_expires_at=emg.tracking_expires_at,
        tracking_token=raw_tracking_token,
        duplicate_reused=duplicate_reused,
    )
