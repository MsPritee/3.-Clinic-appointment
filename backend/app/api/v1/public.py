import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.deps import get_anonymous_request_db
from app.core.time import local_date
from app.models.catalog import Doctor, DoctorService, Service
from app.models.clinic import ClinicBranch
from app.models.enums import AppointmentSource
from app.schemas.appointment import AppointmentOut, PublicBookingRequest
from app.schemas.clinic import (
    BranchOut,
    ClinicDirectoryItem,
    ClinicPublic,
    DoctorPublic,
    ServicePublic,
)
from app.schemas.scheduling import AvailabilityResponse
from app.services.availability import clinic_settings, generate_slots
from app.services.booking import create_booking
from app.services.patients import find_or_create_patient
from app.services.tenancy import PublicClinic, get_public_clinic

router = APIRouter(prefix="/public", tags=["Public"])


def _clinic_public(db: Session, clinic: PublicClinic) -> ClinicPublic:
    branches = (
        db.execute(
            select(ClinicBranch)
            .where(ClinicBranch.clinic_id == clinic.id, ClinicBranch.is_active.is_(True))
            .order_by(ClinicBranch.name)
        )
        .scalars()
        .all()
    )
    services = (
        db.execute(
            select(Service)
            .where(Service.clinic_id == clinic.id, Service.is_active.is_(True))
            .order_by(Service.name)
        )
        .scalars()
        .all()
    )
    doctors = (
        db.execute(
            select(Doctor)
            .where(Doctor.clinic_id == clinic.id, Doctor.is_active.is_(True))
            .order_by(Doctor.display_name)
        )
        .scalars()
        .all()
    )
    links = (
        db.execute(select(DoctorService).where(DoctorService.clinic_id == clinic.id))
        .scalars()
        .all()
    )
    by_doctor: dict[uuid.UUID, list[uuid.UUID]] = {}
    for link in links:
        by_doctor.setdefault(link.doctor_id, []).append(link.service_id)
    settings = clinic_settings(clinic)
    return ClinicPublic(
        id=clinic.id,
        name=clinic.name,
        slug=clinic.slug,
        timezone=clinic.timezone,
        currency=clinic.currency,
        phone=clinic.phone,
        email=clinic.email,
        address=clinic.address,
        about=clinic.about,
        brand_color=clinic.brand_color,
        opening_hours=getattr(settings, "opening_hours", None),
        branches=[BranchOut.model_validate(branch) for branch in branches],
        services=[ServicePublic.model_validate(service) for service in services],
        doctors=[
            DoctorPublic(
                id=doctor.id,
                display_name=doctor.display_name,
                specialty=doctor.specialty,
                qualifications=doctor.qualifications,
                bio=doctor.bio,
                is_active=doctor.is_active,
                service_ids=by_doctor.get(doctor.id, []),
            )
            for doctor in doctors
        ],
    )


@router.get("/clinics", response_model=list[ClinicDirectoryItem])
def list_public_clinics(
    db: Session = Depends(get_anonymous_request_db),
) -> list[ClinicDirectoryItem]:
    """Public directory, resolved through ``app.public_clinic_directory`` (F10c).

    No clinic context exists for an anonymous caller, so the listing and its
    active doctor/service counts come from the definer function instead of a
    direct ``clinics``/``doctors``/``services`` read. The function returns only
    active clinics and public columns.
    """
    rows = db.execute(text("SELECT * FROM app.public_clinic_directory()")).mappings().all()
    return [
        ClinicDirectoryItem(
            id=row["id"],
            name=row["name"],
            slug=row["slug"],
            timezone=row["timezone"],
            currency=row["currency"],
            phone=row["phone"],
            address=row["address"],
            about=row["about"],
            brand_color=row["brand_color"],
            opening_hours=None,
            doctors_count=int(row["doctors_count"]),
            services_count=int(row["services_count"]),
        )
        for row in rows
    ]


@router.get("/clinics/{slug}", response_model=ClinicPublic)
def get_clinic(
    slug: str, db: Session = Depends(get_anonymous_request_db)
) -> ClinicPublic:
    return _clinic_public(db, get_public_clinic(db, slug))


@router.get("/clinics/{slug}/availability", response_model=AvailabilityResponse)
def availability(
    slug: str,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_anonymous_request_db),
) -> AvailabilityResponse:
    clinic = get_public_clinic(db, slug)
    slots, _ = generate_slots(
        db,
        clinic,
        doctor_id,
        service_id,
        from_date=from_date,
        to_date=to_date,
        branch_id=branch_id,
        public=True,
    )
    days = sorted({local_date(slot.start_at, clinic.timezone) for slot in slots})
    return AvailabilityResponse(
        timezone=clinic.timezone,
        currency=clinic.currency,
        slots=slots,
        days=days,
    )


@router.post(
    "/clinics/{slug}/book",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
)
def book(
    slug: str,
    payload: PublicBookingRequest,
    db: Session = Depends(get_anonymous_request_db),
) -> AppointmentOut:
    clinic = get_public_clinic(db, slug)
    patient = find_or_create_patient(
        db,
        clinic,
        full_name=payload.patient_name,
        phone=payload.phone,
        email=str(payload.email) if payload.email else None,
    )
    return create_booking(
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
