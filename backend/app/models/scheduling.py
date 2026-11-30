import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import enum_column
from app.models.enums import (
    CoordinationStatus,
    ExceptionStatus,
    ScheduleExceptionType,
)


class DoctorSchedule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "doctor_schedules"
    __table_args__ = (
        CheckConstraint("weekday >= 0 AND weekday <= 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="end_after_start"),
        Index("ix_schedule_doctor_weekday", "clinic_id", "doctor_id", "weekday"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinic_branches.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    doctor: Mapped["Doctor"] = relationship()  # noqa: F821
    branch: Mapped["ClinicBranch"] = relationship()  # noqa: F821


class ScheduleException(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "schedule_exceptions"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="end_after_start"),
        CheckConstraint(
            "status IN ('active', 'resolved')", name="ck_exception_status"
        ),
        CheckConstraint(
            "delay_minutes IS NULL OR delay_minutes > 0", name="ck_exception_delay_positive"
        ),
        Index("ix_exception_doctor_range", "clinic_id", "doctor_id", "starts_at"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinic_branches.id", ondelete="RESTRICT"), nullable=False
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    exception_type: Mapped[ScheduleExceptionType] = mapped_column(
        enum_column(ScheduleExceptionType, "schedule_exception_type"), nullable=False
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ExceptionStatus] = mapped_column(
        String(20), default=ExceptionStatus.active, nullable=False
    )
    delay_minutes: Mapped[int | None] = mapped_column(nullable=True)
    category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    return_unknown: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    doctor: Mapped["Doctor"] = relationship()  # noqa: F821
    branch: Mapped["ClinicBranch"] = relationship()  # noqa: F821


class AvailabilityImpact(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-appointment impact of a doctor availability exception.

    Times are stored separately from ``Appointment.start_at`` so an estimate or
    a delay never silently changes a confirmed booking. Rescheduling remains an
    explicit, authorized action recorded in ``rescheduled_start_at``.
    """

    __tablename__ = "availability_impacts"
    __table_args__ = (
        UniqueConstraint(
            "exception_id", "appointment_id", name="uq_impact_exception_appointment"
        ),
        Index("ix_impact_clinic_appointment", "clinic_id", "appointment_id"),
        Index("ix_impact_exception", "exception_id"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    exception_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("schedule_exceptions.id", ondelete="CASCADE"),
        nullable=False,
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False
    )
    original_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    estimated_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rescheduled_start_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    coordination_status: Mapped[CoordinationStatus] = mapped_column(
        String(30), default=CoordinationStatus.pending, nullable=False
    )
    coordination_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    patient_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    staff_notified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    exception: Mapped["ScheduleException"] = relationship()
    appointment: Mapped["Appointment"] = relationship()  # noqa: F821
