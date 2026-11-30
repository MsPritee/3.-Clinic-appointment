"""Doctor availability operations (Milestone 4).

All functions are clinic-scoped through ``ClinicContext`` and the request's RLS
session. They never trust doctor/patient identifiers supplied by the frontend
beyond an authorization check against the trusted context.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.security import utcnow
from app.core.time import combine_local, to_local
from app.models.appointment import Appointment
from app.models.enums import (
    ACTIVE_DOCTOR_EXCEPTION_TYPES,
    AppointmentStatus,
    AvailabilityStatus,
    CoordinationStatus,
    ExceptionStatus,
    MembershipRole,
    NotificationType,
    ScheduleExceptionType,
)
from app.models.clinic import ClinicMembership
from app.models.catalog import Doctor
from app.models.platform import NotificationRead
from app.models.scheduling import AvailabilityImpact, ScheduleException
from app.services.audit import write_audit
from app.services.notifications import (
    notify_user_once,
    record_simulated_delivery,
)
from app.services.tenancy import ClinicContext

logger = logging.getLogger(__name__)


def _doctor_label(doctor: Doctor) -> str:
    """Display name without a duplicated 'Dr.' prefix."""
    name = doctor.display_name.strip()
    return name[4:].strip() if name.lower().startswith("dr.") else name


ALLOWED_DELAY_MINUTES = frozenset({15, 30, 45, 60})
MAX_CUSTOM_DELAY_MINUTES = 480
MIN_CUSTOM_DELAY_MINUTES = 5
UNKNOWN_RETURN_HORIZON_MINUTES = 8 * 60
AFFECTED_STATUSES = (
    AppointmentStatus.confirmed,
    AppointmentStatus.checked_in,
    AppointmentStatus.in_progress,
)


def _accepted_delay(duration_minutes: int) -> bool:
    if duration_minutes in ALLOWED_DELAY_MINUTES:
        return True
    return (
        MIN_CUSTOM_DELAY_MINUTES <= duration_minutes <= MAX_CUSTOM_DELAY_MINUTES
        and duration_minutes % 5 == 0
    )


def _resolve_datetime(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is None:
        return combine_local(value.date(), value.time(), timezone_name)
    return value.astimezone(timezone.utc)


def _doctor_for_write(
    db: Session, context: ClinicContext, doctor_id: uuid.UUID | None
) -> uuid.UUID:
    """Return the doctor the caller may act for, or raise a generic NotFound."""
    if context.role == MembershipRole.doctor:
        if context.doctor is None:
            raise NotFoundError()
        if doctor_id is not None and doctor_id != context.doctor.id:
            raise NotFoundError()
        return context.doctor.id
    if context.role not in {MembershipRole.clinic_admin, MembershipRole.receptionist}:
        raise NotFoundError()
    if doctor_id is None:
        raise ValidationError("Select a doctor.")
    doctor = db.execute(
        select(Doctor).where(
            Doctor.id == doctor_id,
            Doctor.clinic_id == context.clinic_id,
            Doctor.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if doctor is None:
        raise NotFoundError()
    return doctor.id


def _branch_for_doctor(
    db: Session, context: ClinicContext, doctor_id: uuid.UUID
) -> uuid.UUID:
    from app.models.scheduling import DoctorSchedule

    row = db.execute(
        select(DoctorSchedule.branch_id).where(
            DoctorSchedule.clinic_id == context.clinic_id,
            DoctorSchedule.doctor_id == doctor_id,
            DoctorSchedule.is_active.is_(True),
        )
    ).scalars().first()
    if row is not None:
        return row
    from app.models.clinic import ClinicBranch

    branch_id = db.execute(
        select(ClinicBranch.id).where(
            ClinicBranch.clinic_id == context.clinic_id, ClinicBranch.is_active.is_(True)
        )
    ).scalars().first()
    if branch_id is None:
        raise ConflictError("NO_ACTIVE_BRANCH", "The clinic has no active branch.")
    return branch_id


def _active_exception(
    db: Session, clinic_id: uuid.UUID, doctor_id: uuid.UUID, *, at: datetime | None = None
) -> ScheduleException | None:
    now = at or utcnow()
    return db.execute(
        select(ScheduleException)
        .where(
            ScheduleException.clinic_id == clinic_id,
            ScheduleException.doctor_id == doctor_id,
            ScheduleException.status == ExceptionStatus.active,
            ScheduleException.resolved_at.is_(None),
            ScheduleException.exception_type.in_(ACTIVE_DOCTOR_EXCEPTION_TYPES),
            ScheduleException.ends_at > now,
        )
        .order_by(ScheduleException.starts_at.desc())
    ).scalars().first()


def _expire_stale(db: Session, context: ClinicContext, doctor_id: uuid.UUID) -> None:
    """Resolve exceptions whose operational window has elapsed (preserves history)."""
    now = utcnow()
    stale = (
        db.execute(
            select(ScheduleException).where(
                ScheduleException.clinic_id == context.clinic_id,
                ScheduleException.doctor_id == doctor_id,
                ScheduleException.status == ExceptionStatus.active,
                ScheduleException.resolved_at.is_(None),
                ScheduleException.exception_type.in_(ACTIVE_DOCTOR_EXCEPTION_TYPES),
                ScheduleException.ends_at <= now,
            )
        )
        .scalars()
        .all()
    )
    for exception in stale:
        exception.status = ExceptionStatus.resolved
        exception.resolved_at = exception.ends_at
        exception.updated_by_user_id = context.user_id
    if stale:
        db.flush()


def _upsert_impact(
    db: Session,
    *,
    clinic_id: uuid.UUID,
    exception_id: uuid.UUID,
    appointment: Appointment,
    estimated_start_at: datetime | None,
) -> AvailabilityImpact:
    impact_id = uuid.uuid4()
    stmt = (
        pg_insert(AvailabilityImpact)
        .values(
            id=impact_id,
            clinic_id=clinic_id,
            exception_id=exception_id,
            appointment_id=appointment.id,
            original_start_at=appointment.start_at,
            estimated_start_at=estimated_start_at,
            coordination_status=CoordinationStatus.pending,
        )
        .on_conflict_do_nothing(index_elements=["exception_id", "appointment_id"])
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        existing = db.execute(
            select(AvailabilityImpact).where(
                AvailabilityImpact.exception_id == exception_id,
                AvailabilityImpact.appointment_id == appointment.id,
            )
        ).scalar_one()
        if estimated_start_at is not None and existing.estimated_start_at != estimated_start_at:
            existing.estimated_start_at = estimated_start_at
        return existing
    return db.get(AvailabilityImpact, impact_id)


def _estimate_times(
    appointments: list[Appointment], *, offset_minutes: int | None, floor: datetime | None = None
) -> dict[uuid.UUID, datetime | None]:
    """Estimate revised starts using existing durations and appointment order.

    A delay is not applied as a blind equal shift: each estimate is at least the
    previous estimate's end, preserving the clinic's sequence. When a return
    time is unknown, no estimate is invented.
    """
    if offset_minutes is None:
        return {appointment.id: None for appointment in appointments}
    estimates: dict[uuid.UUID, datetime | None] = {}
    previous_end: datetime | None = None
    for appointment in sorted(appointments, key=lambda a: a.start_at):
        duration = max(appointment.end_at - appointment.start_at, timedelta(minutes=1))
        candidate = appointment.start_at + timedelta(minutes=offset_minutes)
        if floor is not None and candidate < floor:
            candidate = floor
        if previous_end is not None and candidate < previous_end:
            candidate = previous_end
        estimates[appointment.id] = candidate
        previous_end = candidate + duration
    return estimates


def _affected_appointments(
    db: Session,
    context: ClinicContext,
    doctor_id: uuid.UUID,
    *,
    window_start: datetime,
    window_end: datetime,
) -> list[Appointment]:
    return (
        db.execute(
            select(Appointment)
            .where(
                Appointment.clinic_id == context.clinic_id,
                Appointment.doctor_id == doctor_id,
                Appointment.status.in_(AFFECTED_STATUSES),
                Appointment.start_at >= window_start,
                Appointment.start_at < window_end,
            )
            .order_by(Appointment.start_at)
        )
        .scalars()
        .all()
    )


def _notify(
    db: Session,
    context: ClinicContext,
    exception: ScheduleException,
    impacts: list[AvailabilityImpact],
    *,
    patient_type: NotificationType,
    staff_type: NotificationType,
    patient_title: str,
    patient_body: str,
    staff_title: str,
    staff_body: str,
) -> None:
    now = utcnow()
    appointments = {
        appointment.id: appointment
        for appointment in db.execute(
            select(Appointment).where(
                Appointment.clinic_id == context.clinic_id,
                Appointment.id.in_([impact.appointment_id for impact in impacts]),
            )
        ).scalars().all()
    }
    for impact in impacts:
        appointment = appointments.get(impact.appointment_id)
        if appointment is None or appointment.patient is None:
            continue
        patient = appointment.patient
        # Patients without a portal user cannot receive in-app notifications.
        if patient.user_id is None:
            continue
        try:
            with db.begin_nested():
                notification = notify_user_once(
                    db,
                    user_id=patient.user_id,
                    clinic_id=context.clinic_id,
                    notification_type=patient_type,
                    title=patient_title,
                    body=patient_body,
                    link=f"/app/appointments?focus={appointment.id}",
                    dedupe_key=f"availability:{exception.id}:{appointment.id}",
                )
                if notification is not None:
                    impact.patient_notified_at = now
                    record_simulated_delivery(db, notification, recipient_email=patient.email)
        except Exception as exc:  # notification must never roll back availability
            logger.warning("Patient availability notification failed: %s", exc)

    memberships = (
        db.execute(
            select(ClinicMembership).where(
                ClinicMembership.clinic_id == context.clinic_id,
                ClinicMembership.status == "active",
                ClinicMembership.role.in_(
                    [MembershipRole.clinic_admin, MembershipRole.receptionist]
                ),
            )
        )
        .scalars()
        .all()
    )
    for membership in memberships:
        try:
            with db.begin_nested():
                notification = notify_user_once(
                    db,
                    user_id=membership.user_id,
                    clinic_id=context.clinic_id,
                    notification_type=staff_type,
                    title=staff_title,
                    body=staff_body,
                    link="/app/availability",
                    dedupe_key=f"availability:staff:{exception.id}:{membership.user_id}",
                )
                if notification is not None:
                    record_simulated_delivery(db, notification)
                    for impact in impacts:
                        if impact.staff_notified_at is None:
                            impact.staff_notified_at = now
        except Exception as exc:  # notification must never roll back availability
            logger.warning("Staff availability notification failed: %s", exc)


def _write_audit(
    db: Session,
    context: ClinicContext,
    *,
    action: str,
    exception: ScheduleException,
    meta: dict,
) -> None:
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action=action,
        resource_type="schedule_exception",
        resource_id=exception.id,
        meta=meta,
    )


def announce_delay(
    db: Session,
    context: ClinicContext,
    *,
    doctor_id: uuid.UUID | None,
    duration_minutes: int,
    category: str | None = None,
    note: str | None = None,
) -> ScheduleException:
    """Announce a delay. Never modifies persisted appointment start times."""
    if not _accepted_delay(duration_minutes):
        raise ValidationError(
            "Use 15, 30, 45 or 60 minutes, or a custom duration of 5–480 minutes in 5-minute steps."
        )
    doctor_id = _doctor_for_write(db, context, doctor_id)
    _expire_stale(db, context, doctor_id)

    existing = _active_exception(db, context.clinic_id, doctor_id)
    if (
        existing is not None
        and existing.exception_type == ScheduleExceptionType.delay
        and existing.delay_minutes == duration_minutes
    ):
        return existing  # idempotent repeat of the same operational state

    now = utcnow()
    provisional_end = now + timedelta(minutes=duration_minutes + 120)
    candidates = _affected_appointments(
        db, context, doctor_id, window_start=now - timedelta(minutes=5), window_end=provisional_end
    )
    ends_at = now + timedelta(minutes=duration_minutes)
    for appointment in candidates:
        ends_at = max(ends_at, appointment.end_at + timedelta(minutes=duration_minutes))

    exception = ScheduleException(
        id=uuid.uuid4(),
        clinic_id=context.clinic_id,
        doctor_id=doctor_id,
        branch_id=_branch_for_doctor(db, context, doctor_id),
        starts_at=now,
        ends_at=ends_at,
        exception_type=ScheduleExceptionType.delay,
        delay_minutes=duration_minutes,
        category=category,
        reason=category,
        note=note,
        status=ExceptionStatus.active,
        created_by_user_id=context.user_id,
        updated_by_user_id=context.user_id,
    )
    db.add(exception)
    db.flush()

    affected = _affected_appointments(
        db, context, doctor_id, window_start=now - timedelta(minutes=5), window_end=ends_at
    )
    estimates = _estimate_times(affected, offset_minutes=duration_minutes)
    impacts = [
        _upsert_impact(
            db,
            clinic_id=context.clinic_id,
            exception_id=exception.id,
            appointment=appointment,
            estimated_start_at=estimates[appointment.id],
        )
        for appointment in affected
    ]
    doctor = db.get(Doctor, doctor_id)
    _notify(
        db,
        context,
        exception,
        impacts,
        patient_type=NotificationType.doctor_delayed,
        staff_type=NotificationType.doctor_delayed,
        patient_title="Your doctor is running late",
        patient_body=(
            f"Dr. {_doctor_label(doctor)} is running approximately {duration_minutes} minutes late. "
            "Your appointment remains booked; the clinic will share an updated time if needed."
        ),
        staff_title=f"Doctor delay: {_doctor_label(doctor)}",
        staff_body=(
            f"{_doctor_label(doctor)} announced a {duration_minutes}-minute delay. "
            f"{len(impacts)} appointment(s) may be affected."
        ),
    )
    _write_audit(
        db,
        context,
        action="availability.delay_announced",
        exception=exception,
        meta={"delay_minutes": duration_minutes, "affected": len(impacts)},
    )
    db.commit()
    return db.get(ScheduleException, exception.id)


def mark_unavailable(
    db: Session,
    context: ClinicContext,
    *,
    doctor_id: uuid.UUID | None,
    starts_at: datetime | None,
    estimated_return_at: datetime | None,
    return_unknown: bool = False,
    category: str | None = None,
    note: str | None = None,
) -> ScheduleException:
    """Flag a temporary unavailability without cancelling or rescheduling anything."""
    doctor_id = _doctor_for_write(db, context, doctor_id)
    _expire_stale(db, context, doctor_id)
    existing = _active_exception(db, context.clinic_id, doctor_id)
    if (
        existing is not None
        and existing.exception_type == ScheduleExceptionType.temporarily_unavailable
    ):
        raise ConflictError(
            "ALREADY_UNAVAILABLE", "Availability has already been marked as unavailable."
        )

    start = _resolve_datetime(starts_at, context.timezone) if starts_at else utcnow()
    if start < utcnow() - timedelta(minutes=5):
        raise ValidationError("The start time cannot be in the past.")
    if return_unknown:
        return_at = None
        ends_at = start + timedelta(minutes=UNKNOWN_RETURN_HORIZON_MINUTES)
    else:
        if estimated_return_at is None:
            raise ValidationError("Provide an expected return time or mark it as unknown.")
        return_at = _resolve_datetime(estimated_return_at, context.timezone)
        if return_at <= start:
            raise ValidationError("The expected return time must be after the start time.")
        ends_at = return_at

    exception = ScheduleException(
        id=uuid.uuid4(),
        clinic_id=context.clinic_id,
        doctor_id=doctor_id,
        branch_id=_branch_for_doctor(db, context, doctor_id),
        starts_at=start,
        ends_at=ends_at,
        exception_type=ScheduleExceptionType.temporarily_unavailable,
        category=category,
        reason=category,
        note=note,
        return_unknown=return_unknown,
        status=ExceptionStatus.active,
        created_by_user_id=context.user_id,
        updated_by_user_id=context.user_id,
    )
    db.add(exception)
    db.flush()

    affected = _affected_appointments(
        db, context, doctor_id, window_start=start, window_end=ends_at
    )
    offset = None if return_unknown or return_at is None else max(
        0, int((return_at - start).total_seconds() // 60)
    )
    estimates = _estimate_times(affected, offset_minutes=None if offset == 0 else offset)
    impacts = [
        _upsert_impact(
            db,
            clinic_id=context.clinic_id,
            exception_id=exception.id,
            appointment=appointment,
            estimated_start_at=estimates[appointment.id],
        )
        for appointment in affected
    ]
    doctor = db.get(Doctor, doctor_id)
    _notify(
        db,
        context,
        exception,
        impacts,
        patient_type=NotificationType.doctor_unavailable,
        staff_type=NotificationType.doctor_unavailable,
        patient_title="Appointment update",
        patient_body=(
            f"Dr. {_doctor_label(doctor)} is temporarily unavailable. "
            "Your appointment remains booked and the clinic will contact you if anything changes."
        ),
        staff_title=f"Doctor temporarily unavailable: {_doctor_label(doctor)}",
        staff_body=(
            f"{_doctor_label(doctor)} is temporarily unavailable from "
            f"{to_local(start, context.timezone):%d %b %I:%M %p}. "
            f"{len(impacts)} appointment(s) need attention."
        ),
    )
    _write_audit(
        db,
        context,
        action="availability.unavailable_marked",
        exception=exception,
        meta={
            "return_unknown": return_unknown,
            "estimated_return": return_at.isoformat() if return_at else None,
            "affected": len(impacts),
        },
    )
    db.commit()
    return db.get(ScheduleException, exception.id)


def restore_availability(
    db: Session, context: ClinicContext, *, doctor_id: uuid.UUID | None, note: str | None = None
) -> ScheduleException | None:
    """Resolve the active exception; never undo approved appointment changes."""
    doctor_id = _doctor_for_write(db, context, doctor_id)
    now = utcnow()
    exception = db.execute(
        select(ScheduleException)
        .where(
            ScheduleException.clinic_id == context.clinic_id,
            ScheduleException.doctor_id == doctor_id,
            ScheduleException.status == ExceptionStatus.active,
            ScheduleException.resolved_at.is_(None),
            ScheduleException.exception_type.in_(ACTIVE_DOCTOR_EXCEPTION_TYPES),
        )
        .order_by(ScheduleException.starts_at.desc())
    ).scalars().first()
    if exception is None:
        return None

    exception.status = ExceptionStatus.resolved
    exception.resolved_at = now
    exception.updated_by_user_id = context.user_id
    if note:
        exception.note = note
    exception.updated_at = now

    # Estimates are no longer valid; actual reschedules are kept untouched.
    future_impacts = (
        db.execute(
            select(AvailabilityImpact)
            .join(Appointment, AvailabilityImpact.appointment_id == Appointment.id)
            .where(
                AvailabilityImpact.exception_id == exception.id,
                AvailabilityImpact.rescheduled_start_at.is_(None),
                Appointment.start_at >= now,
            )
        )
        .scalars()
        .all()
    )
    for impact in future_impacts:
        impact.estimated_start_at = None

    doctor = db.get(Doctor, doctor_id)
    for membership in (
        db.execute(
            select(ClinicMembership).where(
                ClinicMembership.clinic_id == context.clinic_id,
                ClinicMembership.status == "active",
                ClinicMembership.role.in_(
                    [MembershipRole.clinic_admin, MembershipRole.receptionist]
                ),
            )
        )
        .scalars()
        .all()
    ):
        notify_user_once(
            db,
            user_id=membership.user_id,
            clinic_id=context.clinic_id,
            notification_type=NotificationType.availability_restored,
            title="Doctor availability restored",
            body=f"{_doctor_label(doctor)} is available again. Appointment times are unchanged.",
            link="/app/availability",
            dedupe_key=f"availability:restore:{exception.id}:{membership.user_id}",
        )
    _write_audit(
        db,
        context,
        action="availability.restored",
        exception=exception,
        meta={"exception_type": exception.exception_type.value, "affected": len(future_impacts)},
    )
    db.commit()
    return db.get(ScheduleException, exception.id)


def status_for_doctor(
    db: Session, context: ClinicContext, doctor_id: uuid.UUID
) -> tuple[AvailabilityStatus, ScheduleException | None]:
    exception = _active_exception(db, context.clinic_id, doctor_id)
    if exception is None:
        return AvailabilityStatus.available, None
    if exception.exception_type == ScheduleExceptionType.delay:
        return AvailabilityStatus.delayed, exception
    return AvailabilityStatus.temporarily_unavailable, exception


def doctors_for_clinic(db: Session, context: ClinicContext) -> list[Doctor]:
    return (
        db.execute(
            select(Doctor)
            .join(
                ClinicMembership,
                ClinicMembership.user_id == Doctor.user_id,
            )
            .where(
                Doctor.clinic_id == context.clinic_id,
                Doctor.is_active.is_(True),
                ClinicMembership.clinic_id == context.clinic_id,
                ClinicMembership.status == "active",
            )
            .order_by(Doctor.display_name)
        )
        .scalars()
        .all()
    )
