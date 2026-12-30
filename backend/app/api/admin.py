"""Administrator-only endpoints: users, responder verification, dispatch, analytics, and audit logs."""

import json
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.security import utc_now
from app.core.ws_manager import ws_manager
from app.models.common import (
    AccountStatus,
    AssignmentState,
    EmergencyStatus,
    ResponderVerificationStatus,
    UserRole,
)
from app.models.emergencies import Emergency, EmergencyStatusHistory, ResponderAssignment
from app.models.support import AuditLog, Notification
from app.models.users import ResponderProfile, User
from app.schemas.domain import (
    AdminAssignRequest,
    AdminUserOut,
    AnalyticsOut,
    AuditLogOut,
    EmergencyDetailOut,
    NotificationOut,
    VerifyResponderRequest,
)
from app.services.emergency_service import ACTIVE_STATUSES, build_detail

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AdminUserOut]:
    users = db.query(User).order_by(User.created_at.desc()).all()
    resp_profiles = {rp.user_id: rp for rp in db.query(ResponderProfile).all()}
    result = []
    for u in users:
        rp = resp_profiles.get(u.id)
        result.append(
            AdminUserOut(
                id=u.id,
                full_name=u.full_name,
                email=u.email,
                phone=u.phone,
                role=u.role,
                account_status=u.account_status,
                is_active=u.is_active,
                created_at=u.created_at,
                verification_status=rp.verification_status if rp else None,
                is_available=rp.is_available if rp else None,
                capabilities=rp.capabilities if rp else None,
            )
        )
    return result


@router.get("/responders", response_model=list[AdminUserOut])
def list_responders(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AdminUserOut]:
    rows = (
        db.query(User, ResponderProfile)
        .join(ResponderProfile, ResponderProfile.user_id == User.id)
        .order_by(ResponderProfile.created_at.desc())
        .all()
    )
    return [
        AdminUserOut(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            phone=u.phone,
            role=u.role,
            account_status=u.account_status,
            is_active=u.is_active,
            created_at=u.created_at,
            verification_status=rp.verification_status,
            is_available=rp.is_available,
            capabilities=rp.capabilities,
        )
        for u, rp in rows
    ]


@router.patch("/responders/{user_id}/verify", response_model=AdminUserOut)
def verify_responder(
    user_id: str,
    payload: VerifyResponderRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    user = db.query(User).filter(User.id == user_id, User.role == UserRole.RESPONDER).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Responder not found")
    rp = db.query(ResponderProfile).filter(ResponderProfile.user_id == user_id).first()
    if rp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Responder profile missing")

    now = utc_now()
    new_v = ResponderVerificationStatus(payload.verification_status)
    rp.verification_status = new_v
    rp.verified_by_user_id = admin.id
    if new_v == ResponderVerificationStatus.VERIFIED:
        rp.verified_at = now
        user.account_status = AccountStatus.ACTIVE
    elif new_v == ResponderVerificationStatus.SUSPENDED:
        rp.is_available = False
        user.account_status = AccountStatus.SUSPENDED
    else:
        rp.is_available = False
        user.account_status = AccountStatus.PENDING_VERIFICATION

    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="admin.responder_verification_updated",
            target_type="user",
            target_id=user.id,
            metadata_json=json.dumps({"verification_status": new_v.value, "notes": payload.notes}),
            created_at=now,
        )
    )
    db.commit()
    db.refresh(user)
    db.refresh(rp)
    return AdminUserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=user.role,
        account_status=user.account_status,
        is_active=user.is_active,
        created_at=user.created_at,
        verification_status=rp.verification_status,
        is_available=rp.is_available,
        capabilities=rp.capabilities,
    )


@router.post("/emergencies/{emergency_id}/assign", response_model=EmergencyDetailOut)
async def assign_responder(
    emergency_id: str,
    payload: AdminAssignRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> EmergencyDetailOut:
    emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
    if emg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Emergency not found")
    if emg.status in {EmergencyStatus.RESOLVED, EmergencyStatus.CANCELLED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot assign a closed emergency")

    resp_user = db.query(User).filter(User.id == payload.responder_user_id, User.role == UserRole.RESPONDER).first()
    rp = db.query(ResponderProfile).filter(ResponderProfile.user_id == payload.responder_user_id).first()
    if resp_user is None or rp is None or rp.verification_status != ResponderVerificationStatus.VERIFIED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only verified responders can be assigned")

    now = utc_now()
    # Mark any previous accepted assignment as cancelled on reassignment
    prev_asgns = (
        db.query(ResponderAssignment)
        .filter(
            ResponderAssignment.emergency_id == emergency_id,
            ResponderAssignment.assignment_state == AssignmentState.ACCEPTED,
        )
        .all()
    )
    for pa in prev_asgns:
        pa.assignment_state = AssignmentState.CANCELLED
        pa.completed_at = now

    prev_status = emg.status
    if emg.status == EmergencyStatus.REPORTED:
        emg.status = EmergencyStatus.ACCEPTED

    db.add(
        ResponderAssignment(
            emergency_id=emergency_id,
            responder_user_id=resp_user.id,
            assignment_state=AssignmentState.ACCEPTED,
            assigned_at=now,
            accepted_at=now,
            notes=payload.notes or f"Assigned by admin {admin.full_name}",
        )
    )
    db.add(
        EmergencyStatusHistory(
            emergency_id=emergency_id,
            previous_status=prev_status,
            new_status=emg.status,
            actor_user_id=admin.id,
            reason=f"Admin assigned responder {resp_user.full_name}",
            created_at=now,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            action="admin.responder_assigned",
            target_type="emergency",
            target_id=emergency_id,
            metadata_json=json.dumps({"responder_id": resp_user.id, "responder_name": resp_user.full_name}),
            created_at=now,
        )
    )
    db.commit()
    db.refresh(emg)

    await ws_manager.broadcast(
        emergency_id,
        {
            "event": "responder_assigned",
            "emergency_id": emergency_id,
            "responder_name": resp_user.full_name,
            "status": emg.status.value,
            "timestamp_utc": now.isoformat(),
        },
    )
    return build_detail(db, emg)


@router.get("/analytics", response_model=AnalyticsOut)
def get_analytics(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> AnalyticsOut:
    emergencies = db.query(Emergency).all()
    total = len(emergencies)
    active = sum(1 for e in emergencies if e.status in ACTIVE_STATUSES)
    resolved = sum(1 for e in emergencies if e.status == EmergencyStatus.RESOLVED)
    cancelled = sum(1 for e in emergencies if e.status == EmergencyStatus.CANCELLED)

    durations = []
    for e in emergencies:
        if e.resolved_at and e.created_at:
            diff_sec = (e.resolved_at.replace(tzinfo=None) - e.created_at.replace(tzinfo=None)).total_seconds()
            if diff_sec >= 0:
                durations.append(diff_sec / 60.0)
    avg_res = round(sum(durations) / len(durations), 1) if durations else None

    profiles = db.query(ResponderProfile).all()
    notifications = db.query(Notification).all()

    return AnalyticsOut(
        total_emergencies=total,
        active_emergencies=active,
        resolved_emergencies=resolved,
        cancelled_emergencies=cancelled,
        avg_resolution_minutes=avg_res,
        total_users=db.query(User).count(),
        verified_responders=sum(1 for p in profiles if p.verification_status == ResponderVerificationStatus.VERIFIED),
        online_responders=sum(
            1 for p in profiles if p.verification_status == ResponderVerificationStatus.VERIFIED and p.is_available
        ),
        pending_responders=sum(1 for p in profiles if p.verification_status == ResponderVerificationStatus.PENDING),
        by_category=dict(Counter(e.category.value for e in emergencies)),
        by_priority=dict(Counter(e.priority.value for e in emergencies)),
        by_status=dict(Counter(e.status.value for e in emergencies)),
        notifications_by_status=dict(Counter(n.delivery_status.value for n in notifications)),
    )


@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
    return [AuditLogOut.model_validate(r) for r in rows]


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    _admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(100).all()
    return [NotificationOut.model_validate(r) for r in rows]
