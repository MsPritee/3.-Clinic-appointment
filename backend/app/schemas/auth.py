import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=32)
    clinic_slug: str | None = Field(default=None, max_length=80)


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    is_verified: bool
    last_login_at: datetime | None


class ClinicAccess(BaseModel):
    clinic_id: uuid.UUID
    clinic_name: str
    clinic_slug: str
    role: str
    timezone: str
    currency: str
    doctor_id: uuid.UUID | None = None
    patient_id: uuid.UUID | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut
    clinics: list[ClinicAccess]
    is_platform_admin: bool = False


class MeResponse(BaseModel):
    user: UserOut
    clinics: list[ClinicAccess]
    is_platform_admin: bool = False


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=300)
    password: str = Field(min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=300)
