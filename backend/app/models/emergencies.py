"""Emergency, location, responder assignment, tracking, and status history models."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import (
    AssignmentState,
    EmergencyCategory,
    EmergencyStatus,
    LocationSource,
    PriorityLevel,
    TimestampMixin,
    utc_now,
    uuid_pk,
)


class Emergency(Base, TimestampMixin):
    __tablename__ = "emergencies"
    __table_args__ = (
        Index("ix_emergencies_status_created", "status", "created_at"),
        Index("ix_emergencies_priority_status", "priority", "status"),
    )

    id: Mapped[str] = uuid_pk()
    reference_code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    creator_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category: Mapped[EmergencyCategory] = mapped_column(
        Enum(EmergencyCategory, native_enum=False, length=32),
        nullable=False,
        default=EmergencyCategory.OTHER,
    )
    priority: Mapped[PriorityLevel] = mapped_column(
        Enum(PriorityLevel, native_enum=False, length=16),
        nullable=False,
        default=PriorityLevel.HIGH,
    )
    priority_locked_by_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[EmergencyStatus] = mapped_column(
        Enum(EmergencyStatus, native_enum=False, length=24),
        nullable=False,
        default=EmergencyStatus.REPORTED,
        index=True,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    tracking_token_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tracking_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tracking_revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    locations: Mapped[list["EmergencyLocation"]] = relationship(
        back_populates="emergency", cascade="all, delete-orphan"
    )
    assignments: Mapped[list["ResponderAssignment"]] = relationship(
        back_populates="emergency", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["EmergencyStatusHistory"]] = relationship(
        back_populates="emergency", cascade="all, delete-orphan"
    )


class EmergencyLocation(Base, TimestampMixin):
    __tablename__ = "emergency_locations"
    __table_args__ = (
        CheckConstraint(
            "latitude IS NULL OR (latitude >= -90 AND latitude <= 90)",
            name="ck_emg_loc_lat_range",
        ),
        CheckConstraint(
            "longitude IS NULL OR (longitude >= -180 AND longitude <= 180)",
            name="ck_emg_loc_lon_range",
        ),
        CheckConstraint(
            "accuracy_meters IS NULL OR accuracy_meters >= 0",
            name="ck_emg_loc_accuracy_non_neg",
        ),
    )

    id: Mapped[str] = uuid_pk()
    emergency_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("emergencies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    manual_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[LocationSource] = mapped_column(
        Enum(LocationSource, native_enum=False, length=16),
        nullable=False,
        default=LocationSource.GPS,
    )
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    emergency: Mapped["Emergency"] = relationship(back_populates="locations")


class ResponderAssignment(Base, TimestampMixin):
    __tablename__ = "responder_assignments"
    __table_args__ = (
        Index("ix_assignments_emg_state", "emergency_id", "assignment_state"),
        Index("ix_assignments_responder_state", "responder_user_id", "assignment_state"),
    )

    id: Mapped[str] = uuid_pk()
    emergency_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("emergencies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    responder_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    assignment_state: Mapped[AssignmentState] = mapped_column(
        Enum(AssignmentState, native_enum=False, length=20),
        nullable=False,
        default=AssignmentState.PENDING,
        index=True,
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    emergency: Mapped["Emergency"] = relationship(back_populates="assignments")


class ResponderLocationUpdate(Base):
    __tablename__ = "responder_location_updates"
    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_resp_loc_lat_range"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_resp_loc_lon_range"),
        CheckConstraint(
            "accuracy_meters IS NULL OR accuracy_meters >= 0",
            name="ck_resp_loc_accuracy_non_neg",
        ),
        Index("ix_resp_loc_assignment_recorded", "assignment_id", "recorded_at"),
    )

    id: Mapped[str] = uuid_pk()
    responder_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assignment_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("responder_assignments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    accuracy_meters: Mapped[float | None] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EmergencyStatusHistory(Base):
    __tablename__ = "emergency_status_history"
    __table_args__ = (
        Index("ix_emg_history_emg_created", "emergency_id", "created_at"),
    )

    id: Mapped[str] = uuid_pk()
    emergency_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("emergencies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[EmergencyStatus | None] = mapped_column(
        Enum(EmergencyStatus, native_enum=False, length=24),
        nullable=True,
    )
    new_status: Mapped[EmergencyStatus] = mapped_column(
        Enum(EmergencyStatus, native_enum=False, length=24),
        nullable=False,
    )
    actor_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    emergency: Mapped["Emergency"] = relationship(back_populates="status_history")
