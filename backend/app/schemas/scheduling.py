import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field, model_validator

from app.models.enums import CoordinationStatus
from app.schemas.common import ORMModel


class SlotOut(BaseModel):
    start_at: datetime
    end_at: datetime
    local_label: str
    doctor_id: uuid.UUID
    service_id: uuid.UUID
    branch_id: uuid.UUID


class AvailabilityResponse(BaseModel):
    timezone: str
    currency: str
    slots: list[SlotOut]
    days: list[date]


class ScheduleOut(ORMModel):
    id: uuid.UUID
    doctor_id: uuid.UUID
    branch_id: uuid.UUID
    weekday: int
    start_time: time
    end_time: time
    effective_from: date
    effective_to: date | None
    is_active: bool


class ScheduleCreate(BaseModel):
    doctor_id: uuid.UUID
    branch_id: uuid.UUID
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    effective_from: date
    effective_to: date | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_window(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("Effective end date must not be before the start date")
        return self


class ExceptionOut(ORMModel):
    id: uuid.UUID
    doctor_id: uuid.UUID
    branch_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    exception_type: str
    reason: str | None
    # Milestone 4 operational metadata; optional for legacy callers.
    status: str = "active"
    delay_minutes: int | None = None
    category: str | None = None
    note: str | None = None
    return_unknown: bool = False
    resolved_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ExceptionCreate(BaseModel):
    doctor_id: uuid.UUID
    branch_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    exception_type: str = Field(pattern="^(leave|closed|extra)$")
    reason: str | None = None

    @model_validator(mode="after")
    def validate_range(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("End must be after start")
        return self


# --- Milestone 4: doctor operational availability -------------------------


class DelayCreate(BaseModel):
    duration_minutes: int = Field(gt=0)
    category: str | None = Field(default=None, max_length=60)
    note: str | None = Field(default=None, max_length=1000)
    # Staff may specify a doctor explicitly; a doctor's own id is always derived
    # from the trusted context and any mismatch is rejected by the service.
    doctor_id: uuid.UUID | None = None


class UnavailableCreate(BaseModel):
    starts_at: datetime | None = None
    estimated_return_at: datetime | None = None
    return_unknown: bool = False
    category: str | None = Field(default=None, max_length=60)
    note: str | None = Field(default=None, max_length=1000)
    doctor_id: uuid.UUID | None = None


class RestoreRequest(BaseModel):
    note: str | None = Field(default=None, max_length=1000)
    doctor_id: uuid.UUID | None = None


class AvailabilityImpactOut(BaseModel):
    id: uuid.UUID
    appointment_id: uuid.UUID
    appointment_reference: str | None = None
    patient_name: str | None = None
    original_start_at: datetime
    estimated_start_at: datetime | None = None
    rescheduled_start_at: datetime | None = None
    appointment_status: str
    coordination_status: CoordinationStatus
    coordination_note: str | None = None
    patient_notified: bool = False
    timezone: str
    link: str


class DoctorAvailabilityOut(BaseModel):
    doctor_id: uuid.UUID
    doctor_name: str
    status: str
    active_exception: ExceptionOut | None = None
    upcoming: list[AvailabilityImpactOut] = []
    history: list[ExceptionOut] = []
    affected_count: int = 0
    timezone: str


class StaffAvailabilityOut(BaseModel):
    doctor_id: uuid.UUID
    doctor_name: str
    status: str
    active_exception: ExceptionOut | None = None
    affected_count: int = 0
    next_estimated_start_at: datetime | None = None


class StaffAvailabilityList(BaseModel):
    items: list[StaffAvailabilityOut]
    timezone: str


class ImpactList(BaseModel):
    items: list[AvailabilityImpactOut]
    total: int
    timezone: str


class CoordinationUpdate(BaseModel):
    coordination_status: CoordinationStatus
    note: str | None = Field(default=None, max_length=1000)


class PatientImpactOut(BaseModel):
    id: uuid.UUID
    appointment_id: uuid.UUID
    appointment_reference: str | None = None
    doctor_name: str | None = None
    service_name: str | None = None
    original_start_at: datetime
    estimated_start_at: datetime | None = None
    rescheduled_start_at: datetime | None = None
    appointment_status: str
    timing_label: str
    timezone: str
    link: str


class PatientImpactList(BaseModel):
    items: list[PatientImpactOut]
    timezone: str
