"""Public booking orchestration shared by v1 (legacy) and v2 (minimal) APIs.

This module does not implement booking rules. It resolves the clinic from the
trusted slug, validates the caller's phone, finds/creates the patient and
delegates to the single authoritative ``create_booking`` service.
"""

from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.time import to_local
from app.models.enums import AppointmentSource
from app.schemas.appointment import AppointmentOut, PublicBookingRequest
from app.services.booking import create_booking
from app.services.patients import find_or_create_patient, validate_phone_for_clinic
from app.services.tenancy import PublicClinic, get_public_clinic


def create_public_booking(
    db: Session, slug: str, payload: PublicBookingRequest
) -> tuple[AppointmentOut, PublicClinic]:
    """Return the persisted booking result and the resolved public clinic."""
    clinic = get_public_clinic(db, slug)
    try:
        validate_phone_for_clinic(payload.phone, clinic)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    patient = find_or_create_patient(
        db,
        clinic,
        full_name=payload.patient_name,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
    )
    result = create_booking(
        db,
        clinic,
        doctor_id=payload.doctor_id,
        service_id=payload.service_id,
        start_at=payload.start_at,
        patient=patient,
        source=AppointmentSource.online,
        actor_user_id=None,
        idempotency_key=payload.idempotency_key,
        public=True,
    )
    return result, clinic


def public_booking_confirmation(result: AppointmentOut, clinic: PublicClinic) -> dict:
    """Build the minimal patient-facing projection from persisted booking data."""
    return {
        "reference": result.reference,
        "status": result.status,
        "start_at": to_local(result.start_at, result.timezone),
        "end_at": to_local(result.end_at, result.timezone),
        "timezone": result.timezone,
        "fee_minor": result.fee_minor,
        "currency": result.currency,
        "doctor_name": result.doctor.display_name,
        "service_name": result.service.name,
        "clinic_name": clinic.name,
    }
