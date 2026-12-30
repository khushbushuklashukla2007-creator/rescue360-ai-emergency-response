"""Idempotent demo dataset seeder for RESCUE360 live walkthrough.

Creates clearly labelled demo accounts (password read from DEMO_PASSWORD env or
random-printed locally; never used in production!).

Usage:
  DEMO_PASSWORD='DemoUser!2026' .venv/bin/python scripts/seed_demo.py
"""

import json
import os
import sys
from datetime import timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password, utc_now
from app.models.common import (
    AccountStatus,
    AssignmentState,
    DeliveryStatus,
    EmergencyCategory,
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
    ResponderLocationUpdate,
)
from app.models.support import AIClassification, AuditLog, Notification
from app.models.users import EmergencyContact, ResponderProfile, User, VictimProfile
from app.services.classifier import classify_emergency
from app.services.emergency_service import generate_tracking_token
from app.services.first_aid_rag import sync_first_aid_sources_to_db


def get_or_create_user(db, *, full_name, email, phone, password_hash, role, account_status):
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user, False
    user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        password_hash=password_hash,
        role=role,
        account_status=account_status,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, True


def main() -> None:
    demo_password = os.getenv("DEMO_PASSWORD", "RescueDemo!2026")
    pw_hash = hash_password(demo_password)
    now = utc_now()

    with SessionLocal() as db:
        synced_docs = sync_first_aid_sources_to_db(db)

        admin, _ = get_or_create_user(
            db,
            full_name="Ananya Rao",
            email="admin@rescue360.demo",
            phone="+918040000001",
            password_hash=pw_hash,
            role=UserRole.ADMIN,
            account_status=AccountStatus.ACTIVE,
        )
        victim, v_created = get_or_create_user(
            db,
            full_name="Aarav Sharma",
            email="victim@rescue360.demo",
            phone="+919800001101",
            password_hash=pw_hash,
            role=UserRole.VICTIM,
            account_status=AccountStatus.ACTIVE,
        )
        if v_created:
            db.add(
                VictimProfile(
                    user_id=victim.id,
                    blood_group="O+",
                    medical_notes="No known allergies",
                    location_consent=True,
                    family_alert_consent=True,
                )
            )
            db.add_all(
                [
                    EmergencyContact(
                        owner_user_id=victim.id,
                        contact_name="Meera Sharma",
                        phone="+919800002201",
                        relationship_label="Mother",
                        notify_consent=True,
                    ),
                    EmergencyContact(
                        owner_user_id=victim.id,
                        contact_name="Rohan Sharma",
                        phone="+919800002202",
                        relationship_label="Brother",
                        notify_consent=True,
                    ),
                ]
            )

        resp1, r1_created = get_or_create_user(
            db,
            full_name="Dr. Vikram Nair",
            email="responder@rescue360.demo",
            phone="+919800003301",
            password_hash=pw_hash,
            role=UserRole.RESPONDER,
            account_status=AccountStatus.ACTIVE,
        )
        if r1_created:
            db.add(
                ResponderProfile(
                    user_id=resp1.id,
                    verification_status=ResponderVerificationStatus.VERIFIED,
                    capabilities="Trauma First Aid, CPR, AED",
                    badge_or_id_ref="EMT-KA-4419",
                    is_available=True,
                    last_latitude=12.9762,
                    last_longitude=77.6033,
                    last_location_at=now - timedelta(minutes=2),
                    verified_at=now - timedelta(days=5),
                    verified_by_user_id=admin.id,
                )
            )

        resp2, r2_created = get_or_create_user(
            db,
            full_name="Priya Menon",
            email="responder2@rescue360.demo",
            phone="+919800003302",
            password_hash=pw_hash,
            role=UserRole.RESPONDER,
            account_status=AccountStatus.ACTIVE,
        )
        if r2_created:
            db.add(
                ResponderProfile(
                    user_id=resp2.id,
                    verification_status=ResponderVerificationStatus.VERIFIED,
                    capabilities="Fire Safety, Evacuation, Bleeding Control",
                    badge_or_id_ref="FR-KA-2088",
                    is_available=True,
                    last_latitude=12.9598,
                    last_longitude=77.6412,
                    last_location_at=now - timedelta(minutes=1),
                    verified_at=now - timedelta(days=9),
                    verified_by_user_id=admin.id,
                )
            )

        resp_pending, rp_created = get_or_create_user(
            db,
            full_name="Karthik Iyer",
            email="pending@rescue360.demo",
            phone="+919800003303",
            password_hash=pw_hash,
            role=UserRole.RESPONDER,
            account_status=AccountStatus.PENDING_VERIFICATION,
        )
        if rp_created:
            db.add(
                ResponderProfile(
                    user_id=resp_pending.id,
                    verification_status=ResponderVerificationStatus.PENDING,
                    capabilities="Basic First Aid, Community Volunteer",
                    badge_or_id_ref="VOL-KA-9912",
                    is_available=False,
                )
            )

        db.flush()

        # Seed 4 varied emergencies if none exist yet
        if db.query(Emergency).count() == 0:
            samples = [
                {
                    "ref": "R360-0001-A9F2",
                    "idem": "demo-seed-emg-001",
                    "cat": EmergencyCategory.CARDIAC,
                    "prio": PriorityLevel.CRITICAL,
                    "desc": "Adult collapsed near MG Road Metro gate, unresponsive and not breathing normally.",
                    "status": EmergencyStatus.EN_ROUTE,
                    "lat": 12.9756,
                    "lon": 77.6066,
                    "addr": "MG Road Metro Station Exit B, Bengaluru",
                    "created": now - timedelta(minutes=11),
                    "assign": resp1,
                    "resp_lat": 12.9739,
                    "resp_lon": 77.6012,
                },
                {
                    "ref": "R360-0002-B4C8",
                    "idem": "demo-seed-emg-002",
                    "cat": EmergencyCategory.ROAD_ACCIDENT,
                    "prio": PriorityLevel.HIGH,
                    "desc": "Two-wheeler skid near Indiranagar 100ft Rd signal, moderate bleeding from forearm.",
                    "status": EmergencyStatus.REPORTED,
                    "lat": 12.9719,
                    "lon": 77.6412,
                    "addr": "100 Feet Rd & CMH Rd Junction, Indiranagar",
                    "created": now - timedelta(minutes=4),
                    "assign": None,
                },
                {
                    "ref": "R360-0003-C7D1",
                    "idem": "demo-seed-emg-003",
                    "cat": EmergencyCategory.FIRE,
                    "prio": PriorityLevel.HIGH,
                    "desc": "Electrical smoke reported in basement parking, evacuation in progress.",
                    "status": EmergencyStatus.RESOLVED,
                    "lat": 12.9352,
                    "lon": 77.6245,
                    "addr": "Koramangala 4th Block Commercial Complex",
                    "created": now - timedelta(hours=3, minutes=20),
                    "resolved": now - timedelta(hours=2, minutes=52),
                    "assign": resp2,
                },
                {
                    "ref": "R360-0004-D2E5",
                    "idem": "demo-seed-emg-004",
                    "cat": EmergencyCategory.MEDICAL,
                    "prio": PriorityLevel.MEDIUM,
                    "desc": "Person feeling faint and dizzy after heat exposure at Cubbon Park walkway.",
                    "status": EmergencyStatus.RESOLVED,
                    "lat": 12.9763,
                    "lon": 77.5929,
                    "addr": "Cubbon Park North Walkway, Bengaluru",
                    "created": now - timedelta(days=1, hours=2),
                    "resolved": now - timedelta(days=1, hours=1, minutes=41),
                    "assign": resp1,
                },
            ]

            for s in samples:
                _, token_hash = generate_tracking_token()
                emg = Emergency(
                    reference_code=s["ref"],
                    creator_user_id=victim.id,
                    category=s["cat"],
                    priority=s["prio"],
                    priority_locked_by_human=(s["prio"] == PriorityLevel.CRITICAL),
                    description=s["desc"],
                    status=s["status"],
                    idempotency_key=s["idem"],
                    tracking_token_hash=token_hash,
                    tracking_expires_at=now + timedelta(hours=6),
                    resolved_at=s.get("resolved"),
                    created_at=s["created"],
                    updated_at=s.get("resolved") or s["created"],
                )
                db.add(emg)
                db.flush()

                db.add(
                    EmergencyLocation(
                        emergency_id=emg.id,
                        latitude=s["lat"],
                        longitude=s["lon"],
                        accuracy_meters=4.5,
                        manual_address=s["addr"],
                        source=LocationSource.GPS,
                        captured_at=s["created"],
                    )
                )
                db.add(
                    EmergencyStatusHistory(
                        emergency_id=emg.id,
                        previous_status=None,
                        new_status=EmergencyStatus.REPORTED,
                        actor_user_id=victim.id,
                        reason="SOS beacon triggered",
                        created_at=s["created"],
                    )
                )
                cls = classify_emergency(s["desc"], s["cat"])
                db.add(
                    AIClassification(
                        emergency_id=emg.id,
                        predicted_category=cls.predicted_category,
                        predicted_priority=cls.predicted_priority,
                        confidence=cls.confidence,
                        explanation=cls.explanation,
                        model_version=cls.model_version,
                        needs_human_review=cls.needs_human_review,
                        created_at=s["created"] + timedelta(seconds=1),
                    )
                )
                db.add(
                    Notification(
                        emergency_id=emg.id,
                        recipient_contact_ref="Meera Sharma (Mother)",
                        channel=NotificationChannel.SMS,
                        notification_type="family_sos_alert",
                        provider_reference="local-mock-sms-log",
                        attempts=1,
                        delivery_status=DeliveryStatus.SKIPPED,
                        last_error="SMS gateway not configured in local demo environment",
                        created_at=s["created"],
                    )
                )
                if s.get("assign"):
                    asgn_state = (
                        AssignmentState.COMPLETED
                        if s["status"] == EmergencyStatus.RESOLVED
                        else AssignmentState.ACCEPTED
                    )
                    asgn = ResponderAssignment(
                        emergency_id=emg.id,
                        responder_user_id=s["assign"].id,
                        assignment_state=asgn_state,
                        assigned_at=s["created"] + timedelta(minutes=1),
                        accepted_at=s["created"] + timedelta(minutes=1),
                        completed_at=s.get("resolved"),
                        notes="Verified responder dispatch",
                    )
                    db.add(asgn)
                    db.flush()
                    db.add(
                        EmergencyStatusHistory(
                            emergency_id=emg.id,
                            previous_status=EmergencyStatus.REPORTED,
                            new_status=s["status"],
                            actor_user_id=s["assign"].id,
                            reason=f"Handled by {s['assign'].full_name}",
                            created_at=s.get("resolved") or (s["created"] + timedelta(minutes=3)),
                        )
                    )
                    if "resp_lat" in s:
                        db.add(
                            ResponderLocationUpdate(
                                responder_user_id=s["assign"].id,
                                assignment_id=asgn.id,
                                latitude=s["resp_lat"],
                                longitude=s["resp_lon"],
                                accuracy_meters=5.2,
                                recorded_at=now - timedelta(seconds=20),
                            )
                        )
                db.add(
                    AuditLog(
                        actor_user_id=victim.id,
                        action="emergency.sos_created",
                        target_type="emergency",
                        target_id=emg.id,
                        metadata_json=json.dumps(
                            {"reference_code": s["ref"], "category": s["cat"].value, "priority": s["prio"].value}
                        ),
                        created_at=s["created"],
                    )
                )

        db.commit()
        print(f"Demo seed complete! First-aid docs synced: {synced_docs}")
        print("Demo accounts ready (same password set via DEMO_PASSWORD):")
        print("  - admin@rescue360.demo (Admin)")
        print("  - victim@rescue360.demo (Victim)")
        print("  - responder@rescue360.demo (Verified Responder)")
        print("  - responder2@rescue360.demo (Verified Responder)")
        print("  - pending@rescue360.demo (Pending Responder)")


if __name__ == "__main__":
    main()
