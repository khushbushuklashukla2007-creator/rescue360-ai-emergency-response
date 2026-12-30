"""Emergency SOS, lifecycle status, cancellation, and revocable tracking link endpoints."""

import json
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import utc_now
from app.core.ws_manager import ws_manager
from app.models.common import (
    AssignmentState,
    DeliveryStatus,
    EmergencyStatus,
    LocationSource,
    NotificationChannel,
    PriorityLevel,
    ResponderVerificationStatus,
    UserRole,
)
from app.models.emergencies import (
    Emergency,
    EmergencyLocation,
    EmergencyStatusHistory,
    ResponderAssignment,
)
from app.models.support import AIClassification, AuditLog, Notification
from app.models.users import EmergencyContact, ResponderProfile, User
from app.schemas.domain import (
    CancelEmergencyRequest,
    EmergencyDetailOut,
    EmergencySummaryOut,
    SOSCreateRequest,
    StatusUpdateRequest,
)
from app.services.classifier import classify_emergency, enforce_no_downgrade
from app.services.emergency_service import (
    ACTIVE_STATUSES,
    build_detail,
    build_summary,
    can_view_emergency,
    generate_reference_code,
    generate_tracking_token,
    hash_tracking_token,
)

router = APIRouter(tags=["Emergencies"])


@router.post("/emergencies/sos", response_model=EmergencyDetailOut, status_code=status.HTTP_201_CREATED)
async def create_sos(
    payload: SOSCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    """Create an SOS emergency request with idempotency protection.

    Safety guarantees:
    - AI classification never blocks or fails emergency persistence.
    - User-selected Critical priority is locked and never auto-downgraded.
    - Retrying with the same `idempotency_key` returns the existing record without duplicating.
    """
    existing = (
        db.query(Emergency)
        .filter(Emergency.idempotency_key == payload.idempotency_key)
        .first()
    )
    if existing is not None:
        if existing.creator_user_id != current_user.id and current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Idempotency key belongs to another user")
        return build_detail(db, existing, duplicate_reused=True)

    now = utc_now()
    raw_token, token_hash = generate_tracking_token()
    initial_priority = payload.priority or PriorityLevel.HIGH
    locked_by_human = payload.priority == PriorityLevel.CRITICAL

    emg = Emergency(
        reference_code=generate_reference_code(db),
        creator_user_id=current_user.id,
        category=payload.category,
        priority=initial_priority,
        priority_locked_by_human=locked_by_human,
        description=payload.description.strip() if payload.description else None,
        status=EmergencyStatus.REPORTED,
        idempotency_key=payload.idempotency_key,
        tracking_token_hash=token_hash,
        tracking_expires_at=now + timedelta(hours=6),
    )
    db.add(emg)
    db.flush()

    # Persist location only with explicit consent (or record no-location fallback honestly)
    if payload.share_location_consent and (
        (payload.latitude is not None and payload.longitude is not None) or payload.manual_address
    ):
        loc_source = (
            payload.location_source
            if payload.latitude is not None and payload.longitude is not None
            else LocationSource.MANUAL
        )
        db.add(
            EmergencyLocation(
                emergency_id=emg.id,
                latitude=payload.latitude,
                longitude=payload.longitude,
                accuracy_meters=payload.accuracy_meters,
                manual_address=payload.manual_address,
                source=loc_source,
                captured_at=now,
            )
        )
    else:
        db.add(
            EmergencyLocation(
                emergency_id=emg.id,
                manual_address=payload.manual_address or "Location unavailable / consent withheld",
                source=LocationSource.NONE,
                captured_at=now,
            )
        )

    db.add(
        EmergencyStatusHistory(
            emergency_id=emg.id,
            previous_status=None,
            new_status=EmergencyStatus.REPORTED,
            actor_user_id=current_user.id,
            reason="SOS beacon triggered",
            created_at=now,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="emergency.sos_created",
            target_type="emergency",
            target_id=emg.id,
            metadata_json=json.dumps(
                {"reference_code": emg.reference_code, "category": emg.category.value, "priority": emg.priority.value}
            ),
            created_at=now,
        )
    )

    # Queue honest notification records (mocked provider — no live FCM/SMS credentials configured)
    if payload.notify_family:
        contacts = (
            db.query(EmergencyContact)
            .filter(
                EmergencyContact.owner_user_id == current_user.id,
                EmergencyContact.is_active.is_(True),
                EmergencyContact.notify_consent.is_(True),
            )
            .all()
        )
        for contact in contacts:
            db.add(
                Notification(
                    emergency_id=emg.id,
                    recipient_contact_ref=f"{contact.contact_name} ({contact.relationship_label})",
                    channel=NotificationChannel.SMS,
                    notification_type="family_sos_alert",
                    provider_reference="local-mock-sms-log",
                    attempts=1,
                    delivery_status=DeliveryStatus.SKIPPED,
                    last_error="SMS gateway not configured in local demo environment",
                    sent_at=None,
                )
            )

    verified_responders = (
        db.query(ResponderProfile)
        .filter(
            ResponderProfile.verification_status == ResponderVerificationStatus.VERIFIED,
            ResponderProfile.is_available.is_(True),
        )
        .all()
    )
    for rp in verified_responders:
        db.add(
            Notification(
                emergency_id=emg.id,
                recipient_user_id=rp.user_id,
                channel=NotificationChannel.IN_APP,
                notification_type="responder_sos_dispatch",
                provider_reference="ws-in-app-broadcast",
                attempts=1,
                delivery_status=DeliveryStatus.SENT,
                sent_at=now,
            )
        )

    # Persist SOS FIRST before non-blocking AI classification suggestion
    db.commit()
    db.refresh(emg)

    try:
        cls_res = classify_emergency(emg.description, emg.category)
        db.add(
            AIClassification(
                emergency_id=emg.id,
                predicted_category=cls_res.predicted_category,
                predicted_priority=cls_res.predicted_priority,
                confidence=cls_res.confidence,
                explanation=cls_res.explanation,
                model_version=cls_res.model_version,
                needs_human_review=cls_res.needs_human_review,
            )
        )
        new_priority = enforce_no_downgrade(
            emg.priority, cls_res.predicted_priority, emg.priority_locked_by_human
        )
        if new_priority != emg.priority:
            emg.priority = new_priority
        db.commit()
        db.refresh(emg)
    except Exception:
        # AI failure MUST never break or undo SOS persistence
        db.rollback()

    detail = build_detail(db, emg, raw_tracking_token=raw_token)
    await ws_manager.broadcast(
        emg.id,
        {
            "event": "sos_created",
            "emergency_id": emg.id,
            "reference_code": emg.reference_code,
            "status": emg.status.value,
            "priority": emg.priority.value,
            "category": emg.category.value,
            "timestamp_utc": now.isoformat(),
        },
    )
    return detail


@router.get("/emergencies/active", response_model=list[EmergencySummaryOut])
def list_active_emergencies(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmergencySummaryOut]:
    """List active emergencies scoped to the caller's role."""
    query = db.query(Emergency).filter(Emergency.status.in_(ACTIVE_STATUSES))

    if current_user.role == UserRole.VICTIM:
        query = query.filter(Emergency.creator_user_id == current_user.id)
    elif current_user.role == UserRole.RESPONDER:
        prof = db.query(ResponderProfile).filter(ResponderProfile.user_id == current_user.id).first()
        if prof is None or prof.verification_status != ResponderVerificationStatus.VERIFIED:
            return []
        assigned_ids = [
            row.emergency_id
            for row in db.query(ResponderAssignment.emergency_id)
            .filter(
                ResponderAssignment.responder_user_id == current_user.id,
                ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
            )
            .all()
        ]
        if assigned_ids:
            query = query.filter(
                (Emergency.status == EmergencyStatus.REPORTED) | (Emergency.id.in_(assigned_ids))
            )
        else:
            query = query.filter(Emergency.status == EmergencyStatus.REPORTED)

    rows = query.order_by(Emergency.created_at.desc()).all()
    return [build_summary(db, row) for row in rows]


@router.get("/emergencies/history", response_model=list[EmergencySummaryOut])
def list_emergency_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EmergencySummaryOut]:
    """List all emergencies (active + past) scoped to the caller's role."""
    query = db.query(Emergency)
    if current_user.role == UserRole.VICTIM:
        query = query.filter(Emergency.creator_user_id == current_user.id)
    elif current_user.role == UserRole.RESPONDER:
        assigned_ids = [
            row.emergency_id
            for row in db.query(ResponderAssignment.emergency_id)
            .filter(ResponderAssignment.responder_user_id == current_user.id)
            .all()
        ]
        if not assigned_ids:
            return []
        query = query.filter(Emergency.id.in_(assigned_ids))
    rows = query.order_by(Emergency.created_at.desc()).limit(100).all()
    return [build_summary(db, row) for row in rows]


@router.get("/emergencies/{emergency_id}", response_model=EmergencyDetailOut)
def get_emergency(
    emergency_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")
    if not can_view_emergency(current_user, emg, db):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to view this emergency")
    return build_detail(db, emg)


@router.patch("/emergencies/{emergency_id}/status", response_model=EmergencyDetailOut)
async def update_emergency_status(
    emergency_id: str,
    payload: StatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")

    if current_user.role == UserRole.VICTIM:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only assigned responder or admin can update rescue status")
    if current_user.role == UserRole.RESPONDER:
        assigned = (
            db.query(ResponderAssignment)
            .filter(
                ResponderAssignment.emergency_id == emg.id,
                ResponderAssignment.responder_user_id == current_user.id,
                ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
            )
            .first()
        )
        if assigned is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the assigned responder may update this emergency")

    if emg.status in {EmergencyStatus.RESOLVED, EmergencyStatus.CANCELLED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Emergency is already {emg.status.value}")

    now = utc_now()
    prev_status = emg.status
    new_status = EmergencyStatus(payload.status)
    emg.status = new_status

    if new_status == EmergencyStatus.RESOLVED:
        emg.resolved_at = now
        emg.tracking_revoked_at = now
        active_asgn = (
            db.query(ResponderAssignment)
            .filter(
                ResponderAssignment.emergency_id == emg.id,
                ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
            )
            .all()
        )
        for a in active_asgn:
            a.assignment_state = AssignmentState.COMPLETED
            a.completed_at = now

    db.add(
        EmergencyStatusHistory(
            emergency_id=emg.id,
            previous_status=prev_status,
            new_status=new_status,
            actor_user_id=current_user.id,
            reason=payload.reason or f"Updated to {new_status.value}",
            created_at=now,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="emergency.status_updated",
            target_type="emergency",
            target_id=emg.id,
            metadata_json=json.dumps({"from": prev_status.value, "to": new_status.value}),
            created_at=now,
        )
    )
    db.commit()
    db.refresh(emg)

    await ws_manager.broadcast(
        emg.id,
        {
            "event": "status_updated",
            "emergency_id": emg.id,
            "reference_code": emg.reference_code,
            "previous_status": prev_status.value,
            "status": new_status.value,
            "timestamp_utc": now.isoformat(),
        },
    )
    return build_detail(db, emg)


@router.post("/emergencies/{emergency_id}/cancel", response_model=EmergencyDetailOut)
async def cancel_emergency(
    emergency_id: str,
    payload: CancelEmergencyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    if not payload.confirmed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cancellation must be explicitly confirmed")

    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")
    if emg.creator_user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only creator or admin can cancel")
    if emg.status in {EmergencyStatus.RESOLVED, EmergencyStatus.CANCELLED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Emergency is already {emg.status.value}")

    now = utc_now()
    prev_status = emg.status
    emg.status = EmergencyStatus.CANCELLED
    emg.cancelled_at = now
    emg.tracking_revoked_at = now

    active_asgn = (
        db.query(ResponderAssignment)
        .filter(
            ResponderAssignment.emergency_id == emg.id,
            ResponderAssignment.assignment_state.in_([AssignmentState.PENDING, AssignmentState.ACCEPTED]),
        )
        .all()
    )
    for a in active_asgn:
        a.assignment_state = AssignmentState.CANCELLED
        a.completed_at = now

    db.add(
        EmergencyStatusHistory(
            emergency_id=emg.id,
            previous_status=prev_status,
            new_status=EmergencyStatus.CANCELLED,
            actor_user_id=current_user.id,
            reason=payload.reason,
            created_at=now,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="emergency.cancelled",
            target_type="emergency",
            target_id=emg.id,
            metadata_json=json.dumps({"reason": payload.reason}),
            created_at=now,
        )
    )
    db.commit()
    db.refresh(emg)

    await ws_manager.broadcast(
        emg.id,
        {
            "event": "emergency_cancelled",
            "emergency_id": emg.id,
            "reference_code": emg.reference_code,
            "status": EmergencyStatus.CANCELLED.value,
            "timestamp_utc": now.isoformat(),
        },
    )
    return build_detail(db, emg)


@router.post("/emergencies/{emergency_id}/tracking-link/revoke")
def revoke_tracking_link(
    emergency_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")
    if emg.creator_user_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

    emg.tracking_revoked_at = utc_now()
    db.add(
        AuditLog(
            actor_user_id=current_user.id,
            action="tracking_link.revoked",
            target_type="emergency",
            target_id=emg.id,
        )
    )
    db.commit()
    return {"ok": True, "tracking_active": False, "revoked_at": emg.tracking_revoked_at}


@router.get("/track/{token}")
def view_public_tracking_link(token: str, db: Session = Depends(get_db)) -> dict:
    """Privacy-preserving public tracking link using SHA-256 hashed high-entropy token."""
    token_hash = hash_tracking_token(token)
    emg = db.query(Emergency).filter(Emergency.tracking_token_hash == token_hash).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking link not found")
    if emg.tracking_revoked_at is not None or emg.status not in ACTIVE_STATUSES:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Tracking link has been revoked or closed")

    expires = emg.tracking_expires_at
    if expires is not None:
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= utc_now():
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="Tracking link has expired")

    latest_loc = (
        db.query(EmergencyLocation)
        .filter(EmergencyLocation.emergency_id == emg.id)
        .order_by(EmergencyLocation.captured_at.desc())
        .first()
    )
    return {
        "reference_code": emg.reference_code,
        "category": emg.category.value,
        "priority": emg.priority.value,
        "status": emg.status.value,
        "location": (
            {
                "latitude": latest_loc.latitude,
                "longitude": latest_loc.longitude,
                "accuracy_meters": latest_loc.accuracy_meters,
                "captured_at": latest_loc.captured_at,
            }
            if latest_loc
            else None
        ),
        "expires_at": emg.tracking_expires_at,
    }
