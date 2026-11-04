import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import enum_column
from app.models.enums import (
    AppointmentSource,
    AppointmentStatus,
    QueueStatus,
)


class Appointment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "appointments"
    __table_args__ = (
        UniqueConstraint("clinic_id", "reference", name="uq_appointment_clinic_reference"),
        UniqueConstraint("clinic_id", "id", name="uq_appointment_clinic_id"),
        ForeignKeyConstraint(
            ["clinic_id", "patient_id"],
            ["patients.clinic_id", "patients.id"],
            name="fk_appointment_patient_same_clinic",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "doctor_id"],
            ["doctors.clinic_id", "doctors.id"],
            name="fk_appointment_doctor_same_clinic",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "service_id"],
            ["services.clinic_id", "services.id"],
            name="fk_appointment_service_same_clinic",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "branch_id"],
            ["clinic_branches.clinic_id", "clinic_branches.id"],
            name="fk_appointment_branch_same_clinic",
        ),
        CheckConstraint("end_at > start_at", name="end_after_start"),
        CheckConstraint("occupied_end_at > occupied_start_at", name="occupied_end_after_start"),
        CheckConstraint("fee_minor >= 0", name="fee_non_negative"),
        Index("ix_appointment_clinic_start", "clinic_id", "start_at"),
        Index("ix_appointment_clinic_doctor_start", "clinic_id", "doctor_id", "start_at"),
        Index("ix_appointment_clinic_patient_start", "clinic_id", "patient_id", "start_at"),
        Index("ix_appointment_status", "clinic_id", "status"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    doctor_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    reference: Mapped[str] = mapped_column(String(32), nullable=False)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    occupied_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    occupied_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[AppointmentStatus] = mapped_column(
        enum_column(AppointmentStatus, "appointment_status"),
        default=AppointmentStatus.confirmed,
        nullable=False,
    )
    source: Mapped[AppointmentSource] = mapped_column(
        enum_column(AppointmentSource, "appointment_source"),
        default=AppointmentSource.online,
        nullable=False,
    )
    fee_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cancelled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    rescheduled_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    patient: Mapped["Patient"] = relationship(viewonly=True)  # noqa: F821
    doctor: Mapped["Doctor"] = relationship(viewonly=True)  # noqa: F821
    service: Mapped["Service"] = relationship(viewonly=True)  # noqa: F821
    branch: Mapped["ClinicBranch"] = relationship(viewonly=True)  # noqa: F821
    invoice: Mapped["Invoice | None"] = relationship(  # noqa: F821
        back_populates="appointment", uselist=False
    )
    queue_entry: Mapped["QueueEntry | None"] = relationship(
        back_populates="appointment", uselist=False
    )
    status_history: Mapped[list["AppointmentStatusHistory"]] = relationship(
        back_populates="appointment",
        cascade="all, delete-orphan",
        order_by="AppointmentStatusHistory.created_at",
    )


class AppointmentStatusHistory(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "appointment_status_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "appointment_id"],
            ["appointments.clinic_id", "appointments.id"],
            name="fk_history_appointment_same_clinic",
        ),
        Index("ix_history_appointment", "appointment_id", "created_at"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False
    )
    appointment_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    from_status: Mapped[AppointmentStatus | None] = mapped_column(
        enum_column(AppointmentStatus, "history_from_status"), nullable=True
    )
    to_status: Mapped[AppointmentStatus] = mapped_column(
        enum_column(AppointmentStatus, "history_to_status"), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    appointment: Mapped[Appointment] = relationship(back_populates="status_history")


class QueueEntry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "queue_entries"
    __table_args__ = (
        UniqueConstraint(
            "clinic_id",
            "branch_id",
            "doctor_id",
            "queue_date",
            "queue_number",
            name="uq_queue_number_per_doctor_day",
        ),
        UniqueConstraint("clinic_id", "appointment_id", name="uq_queue_appointment"),
        ForeignKeyConstraint(
            ["clinic_id", "appointment_id"],
            ["appointments.clinic_id", "appointments.id"],
            name="fk_queue_appointment_same_clinic",
        ),
        Index("ix_queue_clinic_date", "clinic_id", "queue_date", "status"),
        Index("ix_queue_doctor_date", "clinic_id", "doctor_id", "queue_date"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    doctor_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    appointment_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    queue_date: Mapped[date] = mapped_column(Date, nullable=False)
    queue_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[QueueStatus] = mapped_column(
        enum_column(QueueStatus, "queue_status"), default=QueueStatus.waiting, nullable=False
    )
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    appointment: Mapped[Appointment] = relationship(back_populates="queue_entry")
