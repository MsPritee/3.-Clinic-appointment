import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PlatformClinicOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    timezone: str
    currency: str
    created_at: datetime
    doctors_count: int
    patients_count: int
    appointments_30d: int
    last_appointment_at: datetime | None = None


class PlatformClinicStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")
    reason: str | None = Field(default=None, max_length=500)


class PlatformStatsOut(BaseModel):
    clinics_total: int
    clinics_active: int
    clinics_suspended: int
    doctors_total: int
    patients_total: int
    appointments_30d: int
    collections_30d_minor: int
    currency_note: str = "Mixed currencies are not converted."
