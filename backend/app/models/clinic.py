import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import enum_column
from app.models.enums import ClinicStatus, MembershipRole, MembershipStatus


class Clinic(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "clinics"

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    status: Mapped[ClinicStatus] = mapped_column(
        enum_column(ClinicStatus, "clinic_status"), default=ClinicStatus.active, nullable=False
    )
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    about: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_color: Mapped[str] = mapped_column(String(16), default="#0E7490", nullable=False)

    branches: Mapped[list["ClinicBranch"]] = relationship(
        back_populates="clinic", cascade="all, delete-orphan", order_by="ClinicBranch.name"
    )
    settings: Mapped["ClinicSettings | None"] = relationship(
        back_populates="clinic", cascade="all, delete-orphan", uselist=False
    )
    memberships: Mapped[list["ClinicMembership"]] = relationship(
        back_populates="clinic", cascade="all, delete-orphan"
    )


class ClinicBranch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "clinic_branches"
    __table_args__ = (
        UniqueConstraint("clinic_id", "name", name="uq_branch_clinic_name"),
        UniqueConstraint("clinic_id", "id", name="uq_branch_clinic_id"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    clinic: Mapped[Clinic] = relationship(back_populates="branches")


class ClinicSettings(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "clinic_settings"
    __table_args__ = (
        UniqueConstraint("clinic_id", name="uq_settings_clinic"),
        CheckConstraint("slot_granularity_minutes >= 5", name="slot_granularity_min"),
        CheckConstraint("min_notice_minutes >= 0", name="min_notice_non_negative"),
        CheckConstraint("max_advance_days >= 1", name="max_advance_positive"),
        CheckConstraint("buffer_before_minutes >= 0", name="buffer_before_non_negative"),
        CheckConstraint("buffer_after_minutes >= 0", name="buffer_after_non_negative"),
        CheckConstraint("cancellation_cutoff_minutes >= 0", name="cutoff_non_negative"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    slot_granularity_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    min_notice_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    max_advance_days: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    buffer_before_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    buffer_after_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cancellation_cutoff_minutes: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    allow_public_booking: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    opening_hours: Mapped[str] = mapped_column(
        String(160), default="Mon-Sat, 9:00 AM - 5:00 PM", nullable=False
    )

    clinic: Mapped[Clinic] = relationship(back_populates="settings")


class ClinicMembership(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "clinic_memberships"
    __table_args__ = (UniqueConstraint("clinic_id", "user_id", name="uq_membership_clinic_user"),)

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[MembershipRole] = mapped_column(
        enum_column(MembershipRole, "membership_role"), nullable=False
    )
    status: Mapped[MembershipStatus] = mapped_column(
        enum_column(MembershipStatus, "membership_status"),
        default=MembershipStatus.active,
        nullable=False,
    )

    clinic: Mapped[Clinic] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")  # noqa: F821


class ClinicCounter(Base):
    __tablename__ = "clinic_counters"
    __table_args__ = (PrimaryKeyConstraint("clinic_id", "name"),)

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    next_value: Mapped[int] = mapped_column(BigInteger, default=1, nullable=False)
