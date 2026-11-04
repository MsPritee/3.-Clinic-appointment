import uuid
from datetime import date

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.db.types import enum_column
from app.models.enums import Gender


class Patient(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("clinic_id", "patient_number", name="uq_patient_clinic_number"),
        UniqueConstraint("clinic_id", "id", name="uq_patient_clinic_id"),
        Index("ix_patient_clinic_name", "clinic_id", "full_name"),
        Index("ix_patient_clinic_phone", "clinic_id", "phone"),
        Index(
            "uq_patient_clinic_user",
            "clinic_id",
            "user_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    patient_number: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[Gender | None] = mapped_column(
        enum_column(Gender, "patient_gender"), nullable=True
    )
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User | None"] = relationship()  # noqa: F821


class Doctor(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "doctors"
    __table_args__ = (
        UniqueConstraint("clinic_id", "user_id", name="uq_doctor_clinic_user"),
        UniqueConstraint("clinic_id", "id", name="uq_doctor_clinic_id"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    specialty: Mapped[str] = mapped_column(String(120), nullable=False)
    qualifications: Mapped[str | None] = mapped_column(String(160), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    registration_no: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship()  # noqa: F821
    services: Mapped[list["DoctorService"]] = relationship(
        back_populates="doctor", cascade="all, delete-orphan"
    )


class Service(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("clinic_id", "name", name="uq_service_clinic_name"),
        UniqueConstraint("clinic_id", "id", name="uq_service_clinic_id"),
        CheckConstraint("duration_minutes > 0", name="duration_positive"),
        CheckConstraint("price_minor >= 0", name="price_non_negative"),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    doctors: Mapped[list["DoctorService"]] = relationship(back_populates="service")


class DoctorService(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "doctor_services"
    __table_args__ = (
        UniqueConstraint("clinic_id", "doctor_id", "service_id", name="uq_doctor_service"),
        CheckConstraint(
            "duration_override_minutes IS NULL OR duration_override_minutes > 0",
            name="override_duration_positive",
        ),
        CheckConstraint(
            "price_override_minor IS NULL OR price_override_minor >= 0",
            name="override_price_non_negative",
        ),
    )

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doctor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True
    )
    duration_override_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_override_minor: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    doctor: Mapped[Doctor] = relationship(back_populates="services")
    service: Mapped[Service] = relationship(back_populates="doctors")
