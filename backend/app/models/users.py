"""User, victim profile, responder profile, and emergency contact models."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.common import (
    AccountStatus,
    ResponderVerificationStatus,
    TimestampMixin,
    UserRole,
    uuid_pk,
)


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_role_status", "role", "account_status"),
    )

    id: Mapped[str] = uuid_pk()
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=20),
        nullable=False,
        default=UserRole.VICTIM,
        index=True,
    )
    account_status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus, native_enum=False, length=32),
        nullable=False,
        default=AccountStatus.ACTIVE,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    victim_profile: Mapped["VictimProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    responder_profile: Mapped["ResponderProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="ResponderProfile.user_id",
    )
    emergency_contacts: Mapped[list["EmergencyContact"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )


class VictimProfile(Base, TimestampMixin):
    __tablename__ = "victim_profiles"

    id: Mapped[str] = uuid_pk()
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    blood_group: Mapped[str | None] = mapped_column(String(10), nullable=True)
    medical_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    location_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    family_alert_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="victim_profile")


class ResponderProfile(Base, TimestampMixin):
    __tablename__ = "responder_profiles"
    __table_args__ = (
        CheckConstraint(
            "last_latitude IS NULL OR (last_latitude >= -90 AND last_latitude <= 90)",
            name="ck_responder_last_lat_range",
        ),
        CheckConstraint(
            "last_longitude IS NULL OR (last_longitude >= -180 AND last_longitude <= 180)",
            name="ck_responder_last_lon_range",
        ),
        Index("ix_responder_eligibility", "verification_status", "is_available"),
    )

    id: Mapped[str] = uuid_pk()
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    verification_status: Mapped[ResponderVerificationStatus] = mapped_column(
        Enum(ResponderVerificationStatus, native_enum=False, length=24),
        nullable=False,
        default=ResponderVerificationStatus.PENDING,
        index=True,
    )
    capabilities: Mapped[str | None] = mapped_column(String(255), nullable=True)
    badge_or_id_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    last_latitude: Mapped[float | None] = mapped_column(nullable=True)
    last_longitude: Mapped[float | None] = mapped_column(nullable=True)
    last_location_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    user: Mapped["User"] = relationship(
        back_populates="responder_profile", foreign_keys=[user_id]
    )


class EmergencyContact(Base, TimestampMixin):
    __tablename__ = "emergency_contacts"
    __table_args__ = (
        Index("ix_emergency_contacts_owner_active", "owner_user_id", "is_active"),
    )

    id: Mapped[str] = uuid_pk()
    owner_user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    relationship_label: Mapped[str] = mapped_column(String(60), nullable=False)
    notify_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    owner: Mapped["User"] = relationship(back_populates="emergency_contacts")
