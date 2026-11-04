import uuid
from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, Query, status, Request
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ForbiddenError, ValidationError
from app.core.time import combine_local
from app.models.enums import AppointmentSource, AppointmentStatus, MembershipRole
from app.schemas.appointment import (
    AppointmentDetail,
    AppointmentListResponse,
    AppointmentOut,
    BookingRequest,
    CancelRequest,
    RescheduleRequest,
    StatusActionRequest,
    WalkInCreate,
)
from app.services.booking import (
    cancel_appointment,
    change_status,
    create_booking,
    create_walk_in,
    get_appointment_for_context,
    list_appointments,
    list_patient_appointments,
    reschedule_appointment,
)
from app.services.patients import find_or_create_patient, patient_for_context
from app.services.serializers import appointment_out
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Appointments"])


def _require_roles_with_rls(*roles: MembershipRole):
    """Helper to create role requirement with RLS context."""
    allowed = set(roles)
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


staff_only = _require_roles_with_rls(
    MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor
)


@router.get("/appointments", response_model=AppointmentListResponse)
def list_route(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    doctor_id: uuid.UUID | None = Query(default=None),
    patient_id: uuid.UUID | None = Query(default=None),
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentListResponse:
    start = combine_local(date_from, time.min, context.timezone) if date_from else None
    end = (
        combine_local(date_to + timedelta(days=1), time.min, context.timezone) if date_to else None
    )
    return list_appointments(
        db,
        context,
        date_from=start,
        date_to=end,
        doctor_id=doctor_id,
        patient_id=patient_id,
        status=status_filter,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/appointments", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_route(
    payload: BookingRequest,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentOut:
    if context.role == MembershipRole.patient:
        if context.patient is None:
            raise ForbiddenError("Patient profile not found.")
        if payload.patient is not None or payload.patient_id != context.patient.id:
            raise ForbiddenError("You can only book for your own patient profile.")
        patient = context.patient
        source = AppointmentSource.online
    else:
        source = AppointmentSource.reception
        if payload.patient_id:
            patient = patient_for_context(db, context, payload.patient_id)
        elif payload.patient:
            patient = find_or_create_patient(
                db,
                context.clinic,
                full_name=payload.patient.full_name,
                phone=payload.patient.phone,
                email=str(payload.patient.email) if payload.patient.email else None,
                date_of_birth=payload.patient.date_of_birth,
                gender=payload.patient.gender,
                address=payload.patient.address,
            )
        else:
            raise ValidationError("Select an existing patient or provide patient details.")
    return create_booking(
        db,
        context.clinic,
        doctor_id=payload.doctor_id,
        service_id=payload.service_id,
        start_at=payload.start_at,
        patient=patient,
        source=source,
        actor_user_id=context.user_id,
        idempotency_key=payload.idempotency_key,
        public=context.role == MembershipRole.patient,
    )


@router.post(
    "/appointments/walk-in",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
)
def walk_in_route(
    payload: WalkInCreate,
    context: ClinicContext = Depends(staff_only),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentOut:
    return create_walk_in(
        db,
        context,
        doctor_id=payload.doctor_id,
        service_id=payload.service_id,
        patient_id=payload.patient_id,
        patient_payload=payload.patient,
        branch_id=payload.branch_id,
    )


@router.get("/appointments/{appointment_id}", response_model=AppointmentDetail)
def get_route(
    appointment_id: uuid.UUID,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentDetail:
    appointment = get_appointment_for_context(db, context, appointment_id)
    return appointment_out(db, appointment, context.clinic, detail=True)


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule_route(
    appointment_id: uuid.UUID,
    payload: RescheduleRequest,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentOut:
    return reschedule_appointment(db, context, appointment_id, payload.start_at)


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_route(
    appointment_id: uuid.UUID,
    payload: CancelRequest,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentOut:
    return cancel_appointment(db, context, appointment_id, payload.reason)


@router.post("/appointments/{appointment_id}/status/{action}", response_model=AppointmentOut)
def status_route(
    appointment_id: uuid.UUID,
    action: str,
    payload: StatusActionRequest,
    context: ClinicContext = Depends(staff_only),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentOut:
    return change_status(db, context, appointment_id, action, payload.reason)


@router.get("/patients/{patient_id}/appointments", response_model=AppointmentListResponse)
def patient_appointments_route(
    patient_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentListResponse:
    return list_patient_appointments(db, context, patient_id, page=page, page_size=page_size)
