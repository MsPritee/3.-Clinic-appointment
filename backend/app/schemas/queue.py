import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.catalog import PatientMini


class QueueEntryOut(BaseModel):
    id: uuid.UUID
    clinic_id: uuid.UUID
    queue_date: str
    queue_number: int
    status: str
    checked_in_at: datetime | None
    called_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    appointment_id: uuid.UUID
    appointment_start_at: datetime
    doctor_id: uuid.UUID
    doctor_name: str
    patient: PatientMini
    timezone: str


class QueueActionRequest(BaseModel):
    reason: str | None = None


class QueueListResponse(BaseModel):
    items: list[QueueEntryOut]
    date: str
    timezone: str
