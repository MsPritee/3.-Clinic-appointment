import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ForbiddenError, NotFoundError
from app.core.time import local_date
from app.models.appointment import Appointment
from app.models.catalog import Doctor
from app.models.enums import AppointmentStatus, MembershipRole
from app.models.scheduling import AvailabilityImpact, ScheduleException
from app.schemas.scheduling import (
    AvailabilityImpactOut,
    AvailabilityResponse,
    CoordinationUpdate,
    DelayCreate,
    DoctorAvailabilityOut,
    ExceptionOut,
    ImpactList,
    PatientImpactList,
    PatientImpactOut,
    RestoreRequest,
    StaffAvailabilityList,
    StaffAvailabilityOut,
    UnavailableCreate,
)
from app.services.availability import generate_slots
from app.services.availability_ops import (
    _doctor_for_write,
    announce_delay,
    doctors_for_clinic,
    mark_unavailable,
    restore_availability,
    status_for_doctor,
)
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Availability"])

staff_roles = require_roles(
    MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor
)
staff_only = require_roles(MembershipRole.clinic_admin, MembershipRole.receptionist)


@router.get("/availability", response_model=AvailabilityResponse)
def availability(
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AvailabilityResponse:
    slots, _ = generate_slots(
        db,
        context.clinic,
        doctor_id,
        service_id,
        from_date=from_date,
        to_date=to_date,
        branch_id=branch_id,
        public=False,
    )
    days = sorted({local_date(slot.start_at, context.timezone) for slot in slots})
    return AvailabilityResponse(
        timezone=context.timezone,
        currency=context.clinic.currency,
        slots=slots,
        days=days,
    )


def _exception_out(exception: ScheduleException | None) -> ExceptionOut | None:
    if exception is None:
        return None
    return ExceptionOut.model_validate(exception)


def _impact_out(db: Session, impact: AvailabilityImpact, context: ClinicContext) -> AvailabilityImpactOut:
    appointment = db.get(Appointment, impact.appointment_id)
    if appointment is None:
        raise NotFoundError()
    patient_name = None
    if appointment.patient is not None:
        patient_name = appointment.patient.full_name
    return AvailabilityImpactOut(
        id=impact.id,
        appointment_id=impact.appointment_id,
        appointment_reference=appointment.reference,
        patient_name=patient_name,
        original_start_at=impact.original_start_at,
        estimated_start_at=impact.estimated_start_at,
        rescheduled_start_at=impact.rescheduled_start_at,
        appointment_status=appointment.status.value,
        coordination_status=impact.coordination_status,
        coordination_note=impact.coordination_note,
        patient_notified=impact.patient_notified_at is not None,
        timezone=context.timezone,
        link=f"/app/appointments?focus={appointment.id}",
    )


def _impacts_for_exception(
    db: Session, exception: ScheduleException | None
) -> list[AvailabilityImpact]:
    if exception is None:
        return []
    return (
        db.execute(
            select(AvailabilityImpact)
            .where(AvailabilityImpact.exception_id == exception.id)
            .order_by(AvailabilityImpact.original_start_at)
        )
        .scalars()
        .all()
    )


@router.get("/availability/status", response_model=DoctorAvailabilityOut)
def doctor_status(
    doctor_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(staff_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorAvailabilityOut:
    resolved = _doctor_for_write(db, context, doctor_id)
    doctor = db.get(Doctor, resolved)
    if doctor is None:
        raise NotFoundError()
    status, exception = status_for_doctor(db, context, resolved)
    history = (
        db.execute(
            select(ScheduleException)
            .where(
                ScheduleException.clinic_id == context.clinic_id,
                ScheduleException.doctor_id == resolved,
            )
            .order_by(ScheduleException.starts_at.desc())
            .limit(20)
        )
        .scalars()
        .all()
    )
    impacts = _impacts_for_exception(db, exception)
    return DoctorAvailabilityOut(
        doctor_id=resolved,
        doctor_name=doctor.display_name,
        status=status.value,
        active_exception=_exception_out(exception),
        upcoming=[_impact_out(db, impact, context) for impact in impacts],
        history=[_exception_out(item) for item in history],
        affected_count=len(impacts),
        timezone=context.timezone,
    )


@router.post("/availability/delay", response_model=DoctorAvailabilityOut)
def announce_doctor_delay(
    payload: DelayCreate,
    context: ClinicContext = Depends(staff_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorAvailabilityOut:
    exception = announce_delay(
        db,
        context,
        doctor_id=payload.doctor_id,
        duration_minutes=payload.duration_minutes,
        category=payload.category,
        note=payload.note,
    )
    return doctor_status(exception.doctor_id, context, db)


@router.post("/availability/unavailable", response_model=DoctorAvailabilityOut)
def mark_doctor_unavailable(
    payload: UnavailableCreate,
    context: ClinicContext = Depends(staff_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorAvailabilityOut:
    exception = mark_unavailable(
        db,
        context,
        doctor_id=payload.doctor_id,
        starts_at=payload.starts_at,
        estimated_return_at=payload.estimated_return_at,
        return_unknown=payload.return_unknown,
        category=payload.category,
        note=payload.note,
    )
    return doctor_status(exception.doctor_id, context, db)


@router.post("/availability/restore", response_model=DoctorAvailabilityOut)
def restore_doctor_availability(
    payload: RestoreRequest,
    context: ClinicContext = Depends(staff_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> DoctorAvailabilityOut:
    exception = restore_availability(
        db, context, doctor_id=payload.doctor_id, note=payload.note
    )
    resolved = exception.doctor_id if exception is not None else _doctor_for_write(
        db, context, payload.doctor_id
    )
    return doctor_status(resolved, context, db)


@router.get("/availability/doctors", response_model=StaffAvailabilityList)
def staff_doctor_statuses(
    context: ClinicContext = Depends(staff_only),
    db: Session = Depends(get_db_with_rls_context),
) -> StaffAvailabilityList:
    items: list[StaffAvailabilityOut] = []
    for doctor in doctors_for_clinic(db, context):
        status, exception = status_for_doctor(db, context, doctor.id)
        impacts = _impacts_for_exception(db, exception)
        estimates = [impact.estimated_start_at for impact in impacts if impact.estimated_start_at]
        items.append(
            StaffAvailabilityOut(
                doctor_id=doctor.id,
                doctor_name=doctor.display_name,
                status=status.value,
                active_exception=_exception_out(exception),
                affected_count=len(impacts),
                next_estimated_start_at=min(estimates) if estimates else None,
            )
        )
    return StaffAvailabilityList(items=items, timezone=context.timezone)


@router.get("/availability/affected", response_model=ImpactList)
def affected_appointments(
    doctor_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(staff_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> ImpactList:
    resolved = _doctor_for_write(db, context, doctor_id)
    _, exception = status_for_doctor(db, context, resolved)
    if exception is None:
        return ImpactList(items=[], total=0, timezone=context.timezone)
    impacts = _impacts_for_exception(db, exception)
    return ImpactList(
        items=[_impact_out(db, impact, context) for impact in impacts],
        total=len(impacts),
        timezone=context.timezone,
    )


@router.post("/availability/impacts/{impact_id}/coordination", response_model=AvailabilityImpactOut)
def update_coordination(
    impact_id: uuid.UUID,
    payload: CoordinationUpdate,
    context: ClinicContext = Depends(staff_only),
    db: Session = Depends(get_db_with_rls_context),
) -> AvailabilityImpactOut:
    impact = db.execute(
        select(AvailabilityImpact).where(
            AvailabilityImpact.id == impact_id,
            AvailabilityImpact.clinic_id == context.clinic_id,
        )
    ).scalar_one_or_none()
    if impact is None:
        raise NotFoundError()
    impact.coordination_status = payload.coordination_status
    if payload.note:
        impact.coordination_note = payload.note
    appointment = db.get(Appointment, impact.appointment_id)
    if appointment is not None and payload.coordination_status.value == "rescheduled":
        impact.rescheduled_start_at = appointment.start_at
    db.commit()
    return _impact_out(db, impact, context)


@router.get("/availability/patient-impacts", response_model=PatientImpactList)
def patient_impacts(
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PatientImpactList:
    if context.role != MembershipRole.patient or context.patient is None:
        raise ForbiddenError("This view is available to patients only.")
    rows = (
        db.execute(
            select(AvailabilityImpact, Appointment)
            .join(Appointment, AvailabilityImpact.appointment_id == Appointment.id)
            .where(
                AvailabilityImpact.clinic_id == context.clinic_id,
                Appointment.clinic_id == context.clinic_id,
                Appointment.patient_id == context.patient.id,
                Appointment.status.in_(
                    (
                        AppointmentStatus.confirmed,
                        AppointmentStatus.checked_in,
                        AppointmentStatus.in_progress,
                    )
                ),
            )
            .order_by(Appointment.start_at)
        )
        .all()
    )
    items: list[PatientImpactOut] = []
    for impact, appointment in rows:
        if impact.rescheduled_start_at is not None:
            label = "Rescheduled — new time confirmed"
        elif impact.estimated_start_at is not None:
            label = "Estimated delay — appointment still booked"
        else:
            label = "Needs attention — clinic will confirm a new time"
        doctor_name = appointment.doctor.display_name if appointment.doctor else None
        service_name = appointment.service.name if appointment.service else None
        items.append(
            PatientImpactOut(
                id=impact.id,
                appointment_id=appointment.id,
                appointment_reference=appointment.reference,
                doctor_name=doctor_name,
                service_name=service_name,
                original_start_at=impact.original_start_at,
                estimated_start_at=impact.estimated_start_at,
                rescheduled_start_at=impact.rescheduled_start_at,
                appointment_status=appointment.status.value,
                timing_label=label,
                timezone=context.timezone,
                link=f"/app/appointments?focus={appointment.id}",
            )
        )
    return PatientImpactList(items=items, timezone=context.timezone)
