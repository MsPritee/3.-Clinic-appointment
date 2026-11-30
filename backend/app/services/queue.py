import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models.appointment import Appointment, QueueEntry
from app.models.enums import (
    AppointmentStatus,
    MembershipRole,
    NotificationType,
    QueueStatus,
)
from app.schemas.queue import QueueEntryOut, QueueListResponse
from app.services.audit import write_audit
from app.services.booking import _add_history
from app.services.notifications import notify_user
from app.services.serializers import patient_mini
from app.services.tenancy import ClinicContext

QUEUE_TRANSITIONS = {
    "call": ({QueueStatus.waiting}, QueueStatus.called),
    "start": ({QueueStatus.waiting, QueueStatus.called}, QueueStatus.in_progress),
    "done": ({QueueStatus.in_progress}, QueueStatus.done),
    "skip": ({QueueStatus.waiting, QueueStatus.called}, QueueStatus.skipped),
}


def queue_entry_out(entry: QueueEntry, timezone_name: str) -> QueueEntryOut:
    appointment = entry.appointment
    return QueueEntryOut(
        id=entry.id,
        clinic_id=entry.clinic_id,
        queue_date=entry.queue_date.isoformat(),
        queue_number=entry.queue_number,
        status=entry.status.value,
        checked_in_at=entry.checked_in_at,
        called_at=entry.called_at,
        started_at=entry.started_at,
        completed_at=entry.completed_at,
        appointment_id=appointment.id,
        appointment_start_at=appointment.start_at,
        doctor_id=appointment.doctor_id,
        doctor_name=appointment.doctor.display_name,
        patient=patient_mini(appointment.patient),
        timezone=timezone_name,
    )


def get_queue(
    db: Session, context: ClinicContext, day: date, doctor_id: uuid.UUID | None = None
) -> QueueListResponse:
    query = (
        select(QueueEntry)
        .options(
            joinedload(QueueEntry.appointment).joinedload(Appointment.patient),
            joinedload(QueueEntry.appointment).joinedload(Appointment.doctor),
        )
        .where(QueueEntry.clinic_id == context.clinic_id, QueueEntry.queue_date == day)
    )
    if context.role == MembershipRole.doctor:
        if context.doctor is None:
            raise ForbiddenError("Doctor profile not found.")
        query = query.where(QueueEntry.doctor_id == context.doctor.id)
    elif doctor_id:
        query = query.where(QueueEntry.doctor_id == doctor_id)
    entries = db.execute(query.order_by(QueueEntry.queue_number)).scalars().all()
    return QueueListResponse(
        items=[queue_entry_out(entry, context.timezone) for entry in entries],
        date=day.isoformat(),
        timezone=context.timezone,
    )


def get_queue_entry(db: Session, clinic_id: uuid.UUID, entry_id: uuid.UUID) -> QueueEntry:
    entry = db.execute(
        select(QueueEntry)
        .options(
            joinedload(QueueEntry.appointment).joinedload(Appointment.patient),
            joinedload(QueueEntry.appointment).joinedload(Appointment.doctor),
        )
        .where(QueueEntry.id == entry_id, QueueEntry.clinic_id == clinic_id)
    ).scalar_one_or_none()
    if entry is None:
        raise NotFoundError("Queue entry not found.")
    return entry


def queue_action(
    db: Session, context: ClinicContext, entry_id: uuid.UUID, action: str
) -> QueueEntryOut:
    if context.role not in {
        MembershipRole.clinic_admin,
        MembershipRole.receptionist,
        MembershipRole.doctor,
    }:
        raise ForbiddenError("Your role cannot manage the queue.")
    entry = get_queue_entry(db, context.clinic_id, entry_id)
    if context.role == MembershipRole.doctor and (
        context.doctor is None or entry.doctor_id != context.doctor.id
    ):
        raise NotFoundError("Queue entry not found.")
    if action not in QUEUE_TRANSITIONS:
        raise ConflictError("INVALID_QUEUE_ACTION", "Unknown queue action.")
    allowed, new_status = QUEUE_TRANSITIONS[action]
    if entry.status not in allowed:
        raise ConflictError(
            "INVALID_STATE_TRANSITION",
            f"Cannot {action} a queue entry that is {entry.status.value}.",
        )

    now = utcnow()
    appointment = entry.appointment
    previous_queue = entry.status
    entry.status = new_status
    if action == "call":
        entry.called_at = now
        if appointment.patient.user_id:
            notify_user(
                db,
                user_id=appointment.patient.user_id,
                clinic_id=context.clinic_id,
                notification_type=NotificationType.queue_called,
                title="You are next",
                body=f"Please proceed to the consultation room. Queue #{entry.queue_number}.",
                link=f"/app/appointments/{appointment.id}",
            )
    elif action == "start":
        entry.started_at = now
        if appointment.status in {AppointmentStatus.confirmed, AppointmentStatus.checked_in}:
            previous = appointment.status
            appointment.status = AppointmentStatus.in_progress
            _add_history(
                db,
                appointment,
                from_status=previous,
                to_status=AppointmentStatus.in_progress,
                actor_user_id=context.user_id,
                reason="Consultation started from queue",
            )
    elif action == "done":
        entry.completed_at = now
        if appointment.status == AppointmentStatus.in_progress:
            appointment.status = AppointmentStatus.completed
            _add_history(
                db,
                appointment,
                from_status=AppointmentStatus.in_progress,
                to_status=AppointmentStatus.completed,
                actor_user_id=context.user_id,
                reason="Consultation completed from queue",
            )
    elif action == "skip":
        entry.completed_at = now
        if appointment.status in {AppointmentStatus.confirmed, AppointmentStatus.checked_in}:
            previous = appointment.status
            appointment.status = AppointmentStatus.no_show
            appointment.cancelled_reason = "Skipped in queue"
            _add_history(
                db,
                appointment,
                from_status=previous,
                to_status=AppointmentStatus.no_show,
                actor_user_id=context.user_id,
                reason="Skipped in queue",
            )

    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action=f"queue.{action}",
        resource_type="queue_entry",
        resource_id=entry.id,
        meta={
            "from": previous_queue.value,
            "to": new_status.value,
            "appointment_id": str(appointment.id),
        },
    )
    db.commit()
    entry = get_queue_entry(db, context.clinic_id, entry.id)
    return queue_entry_out(entry, context.timezone)


def enqueue_for_existing_appointment(
    db: Session, context: ClinicContext, appointment: Appointment
) -> QueueEntryOut:
    from app.services.booking import add_to_queue

    entry = add_to_queue(db, context.clinic, appointment)
    db.commit()
    entry = get_queue_entry(db, context.clinic_id, entry.id)
    return queue_entry_out(entry, context.timezone)
