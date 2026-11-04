import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel


class ServiceOut(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    duration_minutes: int
    price_minor: int
    currency: str
    is_active: bool
    doctor_ids: list[uuid.UUID] = []


class ServiceCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None
    duration_minutes: int = Field(default=30, ge=5, le=480)
    price_minor: int = Field(default=0, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)


class ServiceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    price_minor: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class DoctorOut(ORMModel):
    id: uuid.UUID
    display_name: str
    specialty: str
    qualifications: str | None
    bio: str | None
    registration_no: str | None
    is_active: bool
    email: str | None = None
    service_ids: list[uuid.UUID] = []


class DoctorCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    password: str = Field(min_length=8, max_length=128)
    specialty: str = Field(min_length=2, max_length=120)
    qualifications: str | None = Field(default=None, max_length=160)
    bio: str | None = None
    registration_no: str | None = Field(default=None, max_length=80)
    service_ids: list[uuid.UUID] = []


class DoctorUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=160)
    specialty: str | None = Field(default=None, min_length=2, max_length=120)
    qualifications: str | None = Field(default=None, max_length=160)
    bio: str | None = None
    registration_no: str | None = Field(default=None, max_length=80)
    is_active: bool | None = None
    service_ids: list[uuid.UUID] | None = None


class PatientOut(ORMModel):
    id: uuid.UUID
    patient_number: str
    full_name: str
    phone: str | None
    email: str | None
    date_of_birth: date | None
    gender: str | None
    address: str | None
    is_active: bool
    created_at: datetime


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other|prefer_not_to_say)$")
    address: str | None = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        if value is not None and len(value.strip()) < 6:
            raise ValueError("Enter a valid phone number")
        return value.strip() if value else value


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    phone: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, pattern="^(female|male|other|prefer_not_to_say)$")
    address: str | None = None


class PatientMini(BaseModel):
    id: uuid.UUID
    patient_number: str
    full_name: str
    phone: str | None
    email: str | None
    date_of_birth: date | None = None


class PatientListResponse(BaseModel):
    items: list[PatientOut]
    total: int
    page: int
    page_size: int


class Money(BaseModel):
    amount_minor: int
    currency: str

    @property
    def amount(self) -> Decimal:
        return Decimal(self.amount_minor) / 100
