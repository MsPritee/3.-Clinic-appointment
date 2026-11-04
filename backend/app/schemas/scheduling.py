import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field, model_validator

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
