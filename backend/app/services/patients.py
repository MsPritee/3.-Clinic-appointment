import re
import uuid
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models.catalog import Patient
from app.models.clinic import Clinic
from app.models.enums import Gender
from app.models.identity import User
from app.services.counters import next_reference
from app.services.tenancy import ClinicContext, ensure_patient_membership


def normalize_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    cleaned = "".join(ch for ch in phone.strip() if ch.isdigit() or ch == "+")
    return cleaned or None


_INDIAN_MOBILE = re.compile(r"^[6-9]\d{9}$")


def validate_phone_for_clinic(phone: str, clinic: object) -> None:
    """Enforce Indian mobile numbers only for INR clinics; other tenants keep the generic 6-32 rule."""
    if getattr(clinic, "currency", None) != "INR":
        return
    compact = phone.strip().replace(" ", "").replace("-", "")
    if compact.startswith("+91"):
        compact = compact[3:]
    elif len(compact) == 12 and compact.startswith("91"):
        compact = compact[2:]
    if not _INDIAN_MOBILE.fullmatch(compact):
        raise ValueError("Enter a valid 10-digit Indian mobile number starting with 6, 7, 8 or 9.")


def find_patient(
    db: Session,
    clinic_id: uuid.UUID,
    *,
    user_id: uuid.UUID | None = None,
    phone: str | None = None,
    email: str | None = None,
) -> Patient | None:
    conditions = []
    if user_id:
        conditions.append(Patient.user_id == user_id)
    if phone:
        conditions.append(Patient.phone == normalize_phone(phone))
    if email:
        conditions.append(Patient.email == email.strip().lower())
    if not conditions:
        return None
    return (
        db.execute(
            select(Patient)
            .where(Patient.clinic_id == clinic_id, Patient.is_active.is_(True), or_(*conditions))
            .order_by(Patient.created_at)
        )
        .scalars()
        .first()
    )


def create_patient(
    db: Session,
    clinic: Clinic,
    *,
    full_name: str,
    phone: str | None = None,
    email: str | None = None,
    date_of_birth: date | None = None,
    gender: Gender | str | None = None,
    address: str | None = None,
    user: User | None = None,
) -> Patient:
    patient = Patient(
        clinic_id=clinic.id,
        user_id=user.id if user else None,
        patient_number=next_reference(db, clinic.id, "patient_number", "P", 4),
        full_name=full_name.strip(),
        phone=normalize_phone(phone),
        email=email.strip().lower() if email else None,
        date_of_birth=date_of_birth,
        gender=Gender(gender) if gender is not None else None,
        address=address,
    )
    db.add(patient)
    db.flush()
    if user is not None:
        ensure_patient_membership(db, clinic, user, patient)
    return patient


def find_or_create_patient(
    db: Session,
    clinic: Clinic,
    *,
    full_name: str,
    phone: str | None = None,
    email: str | None = None,
    date_of_birth: date | None = None,
    gender: Gender | str | None = None,
    address: str | None = None,
    user: User | None = None,
) -> Patient:
    existing = find_patient(
        db,
        clinic.id,
        user_id=user.id if user else None,
        phone=phone,
        email=email,
    )
    if existing is not None:
        if user is not None and existing.user_id is None:
            existing.user_id = user.id
            ensure_patient_membership(db, clinic, user, existing)
        if full_name and not existing.full_name:
            existing.full_name = full_name.strip()
        if email and not existing.email:
            existing.email = email.strip().lower()
        if phone and not existing.phone:
            existing.phone = normalize_phone(phone)
        db.flush()
        return existing
    return create_patient(
        db,
        clinic,
        full_name=full_name,
        phone=phone,
        email=email,
        date_of_birth=date_of_birth,
        gender=gender,
        address=address,
        user=user,
    )


def get_patient(db: Session, clinic_id: uuid.UUID, patient_id: uuid.UUID) -> Patient:
    patient = db.execute(
        select(Patient).where(Patient.id == patient_id, Patient.clinic_id == clinic_id)
    ).scalar_one_or_none()
    if patient is None:
        raise NotFoundError("Patient not found.")
    return patient


def patient_for_context(db: Session, context: ClinicContext, patient_id: uuid.UUID) -> Patient:
    patient = get_patient(db, context.clinic_id, patient_id)
    if context.role.value == "patient" and context.patient and patient.id != context.patient.id:
        raise NotFoundError("Patient not found.")
    return patient
