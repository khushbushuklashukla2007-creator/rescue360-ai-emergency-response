"""Export all 13 ORM models so Alembic metadata discovery sees every table."""

from app.models.emergencies import (
    Emergency,
    EmergencyLocation,
    EmergencyStatusHistory,
    ResponderAssignment,
    ResponderLocationUpdate,
)
from app.models.support import (
    AIClassification,
    AuditLog,
    FirstAidSource,
    Notification,
)
from app.models.users import (
    EmergencyContact,
    ResponderProfile,
    User,
    VictimProfile,
)

__all__ = [
    "User",
    "VictimProfile",
    "ResponderProfile",
    "EmergencyContact",
    "Emergency",
    "EmergencyLocation",
    "ResponderAssignment",
    "ResponderLocationUpdate",
    "Notification",
    "EmergencyStatusHistory",
    "AIClassification",
    "FirstAidSource",
    "AuditLog",
]
