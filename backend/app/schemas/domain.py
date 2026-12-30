"""Pydantic schemas for SOS emergencies, responders, family contacts, AI, and admin."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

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


# --- Emergencies ---
class SOSCreateRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=128)
    category: EmergencyCategory = EmergencyCategory.OTHER
    priority: PriorityLevel | None = None
    description: str | None = Field(default=None, max_length=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    accuracy_meters: float | None = Field(default=None, ge=0)
    manual_address: str | None = Field(default=None, max_length=400)
    location_source: LocationSource = LocationSource.GPS
    share_location_consent: bool = True
    notify_family: bool = True


class StatusUpdateRequest(BaseModel):
    status: Literal[
        "Accepted",
        "En Route",
        "Arrived",
        "Assistance Started",
        "Resolved",
    ]
    reason: str | None = Field(default=None, max_length=300)


class CancelEmergencyRequest(BaseModel):
    confirmed: bool
    reason: str = Field(default="False alarm / cancelled by user", max_length=300)


class LocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    latitude: float | None
    longitude: float | None
    accuracy_meters: float | None
    manual_address: str | None
    source: LocationSource
    captured_at: datetime


class StatusHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    previous_status: EmergencyStatus | None
    new_status: EmergencyStatus
    actor_user_id: str | None
    reason: str | None
    created_at: datetime


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    emergency_id: str
    responder_user_id: str
    responder_name: str | None = None
    assignment_state: AssignmentState
    assigned_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None
    notes: str | None


class AIClassificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    emergency_id: str
    predicted_category: EmergencyCategory
    predicted_priority: PriorityLevel
    confidence: float
    explanation: str
    model_version: str
    needs_human_review: bool
    human_override_priority: PriorityLevel | None
    human_override_reason: str | None
    created_at: datetime


class ResponderLocationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    latitude: float
    longitude: float
    accuracy_meters: float | None
    recorded_at: datetime


class EmergencySummaryOut(BaseModel):
    id: str
    reference_code: str
    creator_user_id: str
    creator_name: str | None = None
    category: EmergencyCategory
    priority: PriorityLevel
    priority_locked_by_human: bool
    description: str | None
    status: EmergencyStatus
    latest_location: LocationOut | None = None
    active_assignment: AssignmentOut | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    cancelled_at: datetime | None = None


class EmergencyDetailOut(EmergencySummaryOut):
    locations: list[LocationOut] = []
    assignments: list[AssignmentOut] = []
    status_history: list[StatusHistoryOut] = []
    latest_classification: AIClassificationOut | None = None
    latest_responder_location: ResponderLocationOut | None = None
    tracking_active: bool = False
    tracking_expires_at: datetime | None = None
    tracking_token: str | None = None  # Only returned once on initial SOS creation
    duplicate_reused: bool = False


# --- Responders ---
class ResponderAvailabilityRequest(BaseModel):
    is_available: bool
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class ResponderLocationUpdateRequest(BaseModel):
    emergency_id: str
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    accuracy_meters: float | None = Field(default=None, ge=0)


class NearbyResponderOut(BaseModel):
    user_id: str
    full_name: str
    capabilities: str | None
    verification_status: ResponderVerificationStatus
    is_available: bool
    last_latitude: float | None
    last_longitude: float | None
    last_location_at: datetime | None
    distance_km: float | None = None


# --- Family Contacts ---
class FamilyContactCreate(BaseModel):
    contact_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=7, max_length=20)
    relationship_label: str = Field(..., min_length=2, max_length=60)
    notify_consent: bool = True


class FamilyContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    contact_name: str
    phone: str
    relationship_label: str
    notify_consent: bool
    is_active: bool
    created_at: datetime


# --- AI ---
class ClassifyRequest(BaseModel):
    description: str = Field(..., min_length=3, max_length=1500)
    selected_category: EmergencyCategory | None = None
    emergency_id: str | None = None


class ClassifyResponse(BaseModel):
    predicted_category: EmergencyCategory
    predicted_priority: PriorityLevel
    confidence: float
    explanation: str
    model_version: str
    needs_human_review: bool
    note: str = "AI suggestion only — never auto-downgrades Critical emergencies."


class OverrideClassificationRequest(BaseModel):
    priority: PriorityLevel
    reason: str = Field(..., min_length=3, max_length=300)


class FirstAidRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


class FirstAidResponse(BaseModel):
    found: bool
    urgent_call_112: bool
    answer: str
    disclaimer: str
    citations: list[dict[str, str]]


# --- Admin ---
class VerifyResponderRequest(BaseModel):
    verification_status: Literal["verified", "rejected", "suspended"]
    notes: str | None = Field(default=None, max_length=300)


class AdminAssignRequest(BaseModel):
    responder_user_id: str
    notes: str | None = Field(default=None, max_length=300)


class AdminUserOut(BaseModel):
    id: str
    full_name: str
    email: str
    phone: str | None
    role: UserRole
    account_status: AccountStatus
    is_active: bool
    created_at: datetime
    verification_status: ResponderVerificationStatus | None = None
    is_available: bool | None = None
    capabilities: str | None = None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_user_id: str | None
    action: str
    target_type: str
    target_id: str | None
    metadata_json: str | None
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    emergency_id: str | None
    recipient_user_id: str | None
    recipient_contact_ref: str | None
    channel: NotificationChannel
    notification_type: str
    provider_reference: str | None
    attempts: int
    delivery_status: DeliveryStatus
    last_error: str | None
    sent_at: datetime | None
    created_at: datetime


class AnalyticsOut(BaseModel):
    total_emergencies: int
    active_emergencies: int
    resolved_emergencies: int
    cancelled_emergencies: int
    avg_resolution_minutes: float | None
    total_users: int
    verified_responders: int
    online_responders: int
    pending_responders: int
    by_category: dict[str, int]
    by_priority: dict[str, int]
    by_status: dict[str, int]
    notifications_by_status: dict[str, int]
