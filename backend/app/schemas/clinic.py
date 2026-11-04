import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


class BranchOut(ORMModel):
    id: uuid.UUID
    name: str
    address: str | None
    phone: str | None
    timezone: str | None
    is_active: bool


class ServicePublic(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    duration_minutes: int
    price_minor: int
    currency: str
    is_active: bool


class DoctorPublic(ORMModel):
    id: uuid.UUID
    display_name: str
    specialty: str
    qualifications: str | None
    bio: str | None
    is_active: bool
    service_ids: list[uuid.UUID] = []


class ClinicPublic(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str
    phone: str | None
    email: str | None
    address: str | None
    about: str | None
    brand_color: str
    opening_hours: str | None = None
    branches: list[BranchOut] = []
    services: list[ServicePublic] = []
    doctors: list[DoctorPublic] = []


class ClinicDirectoryItem(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str
    phone: str | None
    address: str | None
    about: str | None
    brand_color: str
    opening_hours: str | None = None
    doctors_count: int
    services_count: int


class SettingsOut(ORMModel):
    slot_granularity_minutes: int
    min_notice_minutes: int
    max_advance_days: int
    buffer_before_minutes: int
    buffer_after_minutes: int
    cancellation_cutoff_minutes: int
    allow_public_booking: bool
    opening_hours: str


class SettingsUpdate(BaseModel):
    slot_granularity_minutes: int | None = Field(default=None, ge=5, le=120)
    min_notice_minutes: int | None = Field(default=None, ge=0, le=10080)
    max_advance_days: int | None = Field(default=None, ge=1, le=365)
    buffer_before_minutes: int | None = Field(default=None, ge=0, le=240)
    buffer_after_minutes: int | None = Field(default=None, ge=0, le=240)
    cancellation_cutoff_minutes: int | None = Field(default=None, ge=0, le=10080)
    allow_public_booking: bool | None = None
    opening_hours: str | None = Field(default=None, max_length=160)


class ClinicUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    timezone: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    address: str | None = None
    about: str | None = None
    brand_color: str | None = Field(default=None, max_length=16)


class ClinicAdminOut(ORMModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str
    status: str
    phone: str | None
    email: str | None
    address: str | None = None
    about: str | None = None
    brand_color: str | None = None
    opening_hours: str | None = None
    created_at: datetime


class BranchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    address: str | None = None
    phone: str | None = Field(default=None, max_length=32)
    timezone: str | None = Field(default=None, max_length=64)


class MembershipOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    email: str
    phone: str | None
    role: str
    status: str
    created_at: datetime


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    role: str = Field(pattern="^(clinic_admin|receptionist|doctor)$")
    password: str = Field(min_length=8, max_length=128)
    specialty: str | None = Field(default=None, max_length=120)
    qualifications: str | None = Field(default=None, max_length=160)
    bio: str | None = None
    registration_no: str | None = Field(default=None, max_length=80)
    service_ids: list[uuid.UUID] = []


class StaffStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|inactive)$")
