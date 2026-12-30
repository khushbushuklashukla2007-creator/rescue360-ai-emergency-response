"""Shared enums and column helpers for RESCUE360 ORM models."""

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column


def generate_uuid() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    """UTC created_at and updated_at columns for database tables."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class UserRole(StrEnum):
    VICTIM = "victim"
    RESPONDER = "responder"
    ADMIN = "admin"


class AccountStatus(StrEnum):
    ACTIVE = "active"
    PENDING_VERIFICATION = "pending_verification"
    SUSPENDED = "suspended"


class ResponderVerificationStatus(StrEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class EmergencyCategory(StrEnum):
    ROAD_ACCIDENT = "Road Accident"
    FIRE = "Fire"
    MEDICAL = "Medical"
    CARDIAC = "Cardiac"
    PERSONAL_SAFETY = "Personal Safety"
    NATURAL_DISASTER = "Natural Disaster"
    OTHER = "Other"


class PriorityLevel(StrEnum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class EmergencyStatus(StrEnum):
    REPORTED = "Reported"
    ACCEPTED = "Accepted"
    EN_ROUTE = "En Route"
    ARRIVED = "Arrived"
    ASSISTANCE_STARTED = "Assistance Started"
    RESOLVED = "Resolved"
    CANCELLED = "Cancelled"


class AssignmentState(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class LocationSource(StrEnum):
    GPS = "gps"
    MANUAL = "manual"
    NONE = "none"


class NotificationChannel(StrEnum):
    PUSH = "push"
    SMS = "sms"
    IN_APP = "in_app"
    EMAIL = "email"


class DeliveryStatus(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    SKIPPED = "skipped"


def uuid_pk() -> Mapped[str]:
    return mapped_column(String(36), primary_key=True, default=generate_uuid)
