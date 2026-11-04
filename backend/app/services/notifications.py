import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.core.time import to_local
from app.models.appointment import Appointment
from app.models.clinic import Clinic, ClinicMembership
from app.models.enums import (
    AppointmentStatus,
    MembershipRole,
    MembershipStatus,
    NotificationType,
    OutboxStatus,
)
from app.models.platform import Notification, NotificationOutbox
from app.tasks.email import get_email_sender


def enqueue_email(
    db: Session,
    *,
    clinic_id: uuid.UUID | None,
    recipient_email: str,
    subject: str,
    body: str,
    kind: str,
    dedupe_key: str,
    scheduled_at: datetime | None = None,
) -> None:
    stmt = (
        pg_insert(NotificationOutbox)
        .values(
            clinic_id=clinic_id,
            kind=kind,
            recipient_email=recipient_email,
            subject=subject,
            body=body,
            scheduled_at=scheduled_at or utcnow(),
            status=OutboxStatus.pending,
            dedupe_key=dedupe_key,
        )
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
    )
    db.execute(stmt)


def notify_user(
    db: Session,
    *,
    user_id: uuid.UUID,
    clinic_id: uuid.UUID | None,
    notification_type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
) -> None:
    db.add(
        Notification(
            user_id=user_id,
            clinic_id=clinic_id,
            type=notification_type,
            title=title,
            body=body,
            link=link,
        )
    )


def notify_staff(
    db: Session,
    *,
    clinic: Clinic,
    notification_type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    memberships = (
        db.execute(
            select(ClinicMembership).where(
                ClinicMembership.clinic_id == clinic.id,
                ClinicMembership.status == MembershipStatus.active,
                ClinicMembership.role.in_(
                    [MembershipRole.clinic_admin, MembershipRole.receptionist]
                ),
            )
        )
        .scalars()
        .all()
    )
    for membership in memberships:
        if exclude_user_id and membership.user_id == exclude_user_id:
            continue
        notify_user(
            db,
            user_id=membership.user_id,
            clinic_id=clinic.id,
            notification_type=notification_type,
            title=title,
            body=body,
            link=link,
        )


def appointment_summary(appointment: Appointment, clinic: Clinic) -> str:
    local_start = to_local(appointment.start_at, clinic.timezone)
    return (
        f"{local_start.strftime('%A, %d %b %Y at %I:%M %p')} with {appointment.doctor.display_name}"
    )


def confirm_booking_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment confirmed · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment is confirmed.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n"
                f"Please arrive 10 minutes early. To reschedule or cancel, "
                f"sign in to ClinicFlow.\n\n"
                f"{clinic.name}"
            ),
            kind="appointment_confirmed",
            dedupe_key=f"appointment-confirmed:{appointment.id}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_booked,
        title="New appointment booked",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def cancellation_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment cancelled · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment has been cancelled.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n{clinic.name}"
            ),
            kind="appointment_cancelled",
            dedupe_key=f"appointment-cancelled:{appointment.id}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_cancelled,
        title="Appointment cancelled",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def reschedule_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment rescheduled · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment has been moved.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n{clinic.name}"
            ),
            kind="appointment_rescheduled",
            dedupe_key=f"appointment-rescheduled:{appointment.id}:{appointment.rescheduled_count}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_rescheduled,
        title="Appointment rescheduled",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def receipt_message(
    db: Session,
    *,
    clinic: Clinic,
    patient_email: str | None,
    patient_name: str,
    receipt_number: str,
    amount_minor: int,
    currency: str,
) -> None:
    if not patient_email:
        return
    amount = f"{currency} {amount_minor / 100:,.2f}"
    enqueue_email(
        db,
        clinic_id=clinic.id,
        recipient_email=patient_email,
        subject=f"Payment receipt {receipt_number} · {clinic.name}",
        body=(
            f"Hello {patient_name},\n\n"
            f"We received your payment of {amount}.\n"
            f"Receipt: {receipt_number}\n\n{clinic.name}"
        ),
        kind="payment_receipt",
        dedupe_key=f"receipt:{receipt_number}",
    )


def process_outbox(db: Session, limit: int = 25) -> int:
    sender = get_email_sender()
    rows = (
        db.execute(
            select(NotificationOutbox)
            .where(
                NotificationOutbox.status == OutboxStatus.pending,
                NotificationOutbox.scheduled_at <= utcnow(),
            )
            .order_by(NotificationOutbox.scheduled_at)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    sent = 0
    for row in rows:
        try:
            sender.send(row.recipient_email, row.subject, row.body)
        except Exception as exc:  # pragma: no cover - provider failure path
            row.attempts += 1
            row.last_error = str(exc)[:1000]
            if row.attempts >= 5:
                row.status = OutboxStatus.failed
            else:
                row.scheduled_at = utcnow() + timedelta(minutes=min(30, 2**row.attempts))
            continue
        row.status = OutboxStatus.sent
        row.sent_at = utcnow()
        row.attempts += 1
        sent += 1
    db.commit()
    return sent


def schedule_reminders(db: Session, hours_ahead: int = 24) -> int:
    now = utcnow()
    horizon = now + timedelta(hours=hours_ahead)
    appointments = (
        db.execute(
            select(Appointment).where(
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.start_at >= now,
                Appointment.start_at <= horizon,
            )
        )
        .scalars()
        .all()
    )
    created = 0
    for appointment in appointments:
        if not appointment.patient.email:
            continue
        clinic = db.get(Clinic, appointment.clinic_id)
        if clinic is None:
            continue
        summary = appointment_summary(appointment, clinic)
        result = db.execute(
            pg_insert(NotificationOutbox)
            .values(
                clinic_id=clinic.id,
                kind="appointment_reminder",
                recipient_email=appointment.patient.email,
                subject=f"Reminder: appointment at {clinic.name}",
                body=(
                    f"Hello {appointment.patient.full_name},\n\n"
                    f"This is a reminder for your appointment.\n\n{summary}\n"
                    f"Reference: {appointment.reference}\n\n{clinic.name}"
                ),
                scheduled_at=now,
                status=OutboxStatus.pending,
                dedupe_key=f"appointment-reminder:{appointment.id}",
            )
            .on_conflict_do_nothing(index_elements=["dedupe_key"])
        )
        created += max(result.rowcount or 0, 0)
    db.commit()
    return created
