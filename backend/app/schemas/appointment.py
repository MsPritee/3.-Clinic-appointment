import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, model_validator

from app.schemas.catalog import PatientCreate, PatientMini
from app.schemas.common import ORMModel


class DoctorMini(BaseModel):
    id: uuid.UUID
    display_name: str
    specialty: str


class ServiceMini(BaseModel):
    id: uuid.UUID
    name: str
    duration_minutes: int
    price_minor: int
    currency: str


class BranchMini(BaseModel):
    id: uuid.UUID
    name: str


class InvoiceMini(BaseModel):
    id: uuid.UUID
    invoice_number: str
    total_minor: int
    currency: str
    status: str
    paid_minor: int = 0
    balance_minor: int = 0


class QueueMini(BaseModel):
    id: uuid.UUID
    queue_number: int
    status: str


class AppointmentOut(BaseModel):
    id: uuid.UUID
    reference: str
    clinic_id: uuid.UUID
    start_at: datetime
    end_at: datetime
    status: str
    source: str
    fee_minor: int
    currency: str
    rescheduled_count: int
    cancelled_reason: str | None
    created_at: datetime
    timezone: str
    patient: PatientMini | None = None
    doctor: DoctorMini
    service: ServiceMini
    branch: BranchMini
    invoice: InvoiceMini | None = None
    queue: QueueMini | None = None


class PublicBookingConfirmation(BaseModel):
    """Minimal, patient-facing confirmation returned by the v2 public API.

    Deliberately excludes patient PII, internal identifiers, invoice and queue
    objects. Values are derived from the persisted appointment and the
    server-resolved clinic, never from untrusted frontend input.
    """

    reference: str
    status: str
    start_at: datetime
    end_at: datetime
    timezone: str
    fee_minor: int
    currency: str
    doctor_name: str
    service_name: str
    clinic_name: str


class StatusHistoryOut(ORMModel):
    id: uuid.UUID
    from_status: str | None
    to_status: str
    reason: str | None
    created_at: datetime


class AppointmentDetail(AppointmentOut):
    history: list[StatusHistoryOut] = []


class PublicBookingRequest(BaseModel):
    doctor_id: uuid.UUID
    service_id: uuid.UUID
    start_at: datetime
    patient_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=6, max_length=32)
    email: EmailStr | None = None
    idempotency_key: str | None = Field(default=None, max_length=120)


class BookingRequest(BaseModel):
    doctor_id: uuid.UUID
    service_id: uuid.UUID
    start_at: datetime
    patient_id: uuid.UUID | None = None
    patient: PatientCreate | None = None
    idempotency_key: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def require_patient(self):
        if self.patient_id is None and self.patient is None:
            raise ValueError("Select an existing patient or provide patient details")
        if self.patient_id is not None and self.patient is not None:
            raise ValueError("Provide either an existing patient or new patient details")
        return self


class RescheduleRequest(BaseModel):
    start_at: datetime


class CancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class StatusActionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class WalkInCreate(BaseModel):
    doctor_id: uuid.UUID
    service_id: uuid.UUID
    patient_id: uuid.UUID | None = None
    patient: PatientCreate | None = None
    branch_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_patient(self):
        if self.patient_id is None and self.patient is None:
            raise ValueError("Select an existing patient or provide patient details")
        return self


class AppointmentListResponse(BaseModel):
    items: list[AppointmentOut]
    total: int
    page: int
    page_size: int
    timezone: str
