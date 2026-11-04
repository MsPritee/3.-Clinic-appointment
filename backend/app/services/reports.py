from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ValidationError
from app.core.time import combine_local, local_now, to_local
from app.models.appointment import Appointment, QueueEntry
from app.models.billing import Invoice, Payment, Refund
from app.models.catalog import Doctor, Patient
from app.models.enums import (
    AppointmentStatus,
    InvoiceStatus,
    QueueStatus,
)
from app.models.scheduling import DoctorSchedule
from app.schemas.reports import (
    AppointmentsReport,
    AppointmentTrendRow,
    DoctorUtilizationRow,
    OverviewOut,
    RevenueReport,
    RevenueTrendRow,
    UtilizationReport,
)
from app.services.serializers import invoice_totals
from app.services.tenancy import ClinicContext

MAX_RANGE_DAYS = 366


def _validate_range(from_date: date, to_date: date) -> None:
    if to_date < from_date:
        raise ValidationError("The end date must be on or after the start date.")
    if (to_date - from_date).days > MAX_RANGE_DAYS:
        raise ValidationError(f"Choose a range of at most {MAX_RANGE_DAYS} days.")


def _day_bounds(day: date, timezone_name: str) -> tuple[datetime, datetime]:
    return (
        combine_local(day, time.min, timezone_name),
        combine_local(day + timedelta(days=1), time.min, timezone_name),
    )


def overview(db: Session, context: ClinicContext) -> OverviewOut:
    today = local_now(context.timezone).date()
    start, end = _day_bounds(today, context.timezone)
    status_counts = dict(
        db.execute(
            select(Appointment.status, func.count(Appointment.id))
            .where(
                Appointment.clinic_id == context.clinic_id,
                Appointment.start_at >= start,
                Appointment.start_at < end,
            )
            .group_by(Appointment.status)
        ).all()
    )
    queue_counts = dict(
        db.execute(
            select(QueueEntry.status, func.count(QueueEntry.id))
            .where(
                QueueEntry.clinic_id == context.clinic_id,
                QueueEntry.queue_date == today,
            )
            .group_by(QueueEntry.status)
        ).all()
    )
    collections = int(
        db.execute(
            select(func.coalesce(func.sum(Payment.amount_minor), 0)).where(
                Payment.clinic_id == context.clinic_id,
                Payment.paid_at >= start,
                Payment.paid_at < end,
            )
        ).scalar_one()
    )
    refunds = int(
        db.execute(
            select(func.coalesce(func.sum(Refund.amount_minor), 0)).where(
                Refund.clinic_id == context.clinic_id,
                Refund.refunded_at >= start,
                Refund.refunded_at < end,
            )
        ).scalar_one()
    )
    upcoming_end = combine_local(today + timedelta(days=8), time.min, context.timezone)
    upcoming = int(
        db.execute(
            select(func.count(Appointment.id)).where(
                Appointment.clinic_id == context.clinic_id,
                Appointment.start_at >= end,
                Appointment.start_at < upcoming_end,
                Appointment.status.in_([AppointmentStatus.confirmed, AppointmentStatus.checked_in]),
            )
        ).scalar_one()
    )
    active_doctors = int(
        db.execute(
            select(func.count(Doctor.id)).where(
                Doctor.clinic_id == context.clinic_id, Doctor.is_active.is_(True)
            )
        ).scalar_one()
    )
    active_patients = int(
        db.execute(
            select(func.count(Patient.id)).where(
                Patient.clinic_id == context.clinic_id, Patient.is_active.is_(True)
            )
        ).scalar_one()
    )
    invoices = (
        db.execute(
            select(Invoice)
            .options(joinedload(Invoice.payments).joinedload(Payment.refunds))
            .where(
                Invoice.clinic_id == context.clinic_id,
                Invoice.status != InvoiceStatus.void,
            )
        )
        .unique()
        .scalars()
        .all()
    )
    outstanding = 0
    for invoice in invoices:
        gross, refunded = invoice_totals(invoice)
        outstanding += max(invoice.total_minor - max(gross - refunded, 0), 0)

    return OverviewOut(
        date=today,
        timezone=context.timezone,
        currency=context.clinic.currency,
        appointments_today=sum(status_counts.values()),
        completed_today=status_counts.get(AppointmentStatus.completed, 0),
        cancelled_today=status_counts.get(AppointmentStatus.cancelled, 0),
        no_show_today=status_counts.get(AppointmentStatus.no_show, 0),
        waiting_now=queue_counts.get(QueueStatus.waiting, 0)
        + queue_counts.get(QueueStatus.called, 0),
        in_progress_now=queue_counts.get(QueueStatus.in_progress, 0),
        collections_today_minor=collections,
        refunds_today_minor=refunds,
        outstanding_minor=outstanding,
        upcoming_7_days=upcoming,
        active_doctors=active_doctors,
        active_patients=active_patients,
    )


def appointments_report(
    db: Session, context: ClinicContext, from_date: date, to_date: date
) -> AppointmentsReport:
    _validate_range(from_date, to_date)
    start, _ = _day_bounds(from_date, context.timezone)
    _, end = _day_bounds(to_date, context.timezone)
    rows = db.execute(
        select(
            func.date(func.timezone(context.timezone, Appointment.start_at)).label("day"),
            Appointment.status,
            func.count(Appointment.id),
        )
        .where(
            Appointment.clinic_id == context.clinic_id,
            Appointment.start_at >= start,
            Appointment.start_at < end,
        )
        .group_by("day", Appointment.status)
    ).all()
    buckets: dict[date, AppointmentTrendRow] = {}
    cursor = from_date
    while cursor <= to_date:
        buckets[cursor] = AppointmentTrendRow(
            date=cursor, total=0, completed=0, cancelled=0, no_show=0, confirmed=0
        )
        cursor += timedelta(days=1)
    for day_value, status, count in rows:
        day = day_value if isinstance(day_value, date) else date.fromisoformat(str(day_value))
        bucket = buckets.get(day)
        if bucket is None:
            continue
        bucket.total += count
        if status == AppointmentStatus.completed:
            bucket.completed += count
        elif status == AppointmentStatus.cancelled:
            bucket.cancelled += count
        elif status == AppointmentStatus.no_show:
            bucket.no_show += count
        elif status == AppointmentStatus.confirmed:
            bucket.confirmed += count
    ordered = [
        buckets[from_date + timedelta(days=i)] for i in range((to_date - from_date).days + 1)
    ]
    return AppointmentsReport(
        from_date=from_date,
        to_date=to_date,
        timezone=context.timezone,
        currency=context.clinic.currency,
        rows=ordered,
        total=sum(row.total for row in ordered),
        completed=sum(row.completed for row in ordered),
        cancelled=sum(row.cancelled for row in ordered),
        no_show=sum(row.no_show for row in ordered),
    )


def revenue_report(
    db: Session, context: ClinicContext, from_date: date, to_date: date
) -> RevenueReport:
    _validate_range(from_date, to_date)
    start, _ = _day_bounds(from_date, context.timezone)
    _, end = _day_bounds(to_date, context.timezone)
    payments = (
        db.execute(
            select(Payment).where(
                Payment.clinic_id == context.clinic_id,
                Payment.paid_at >= start,
                Payment.paid_at < end,
            )
        )
        .scalars()
        .all()
    )
    refunds = (
        db.execute(
            select(Refund).where(
                Refund.clinic_id == context.clinic_id,
                Refund.refunded_at >= start,
                Refund.refunded_at < end,
            )
        )
        .scalars()
        .all()
    )
    buckets: dict[date, RevenueTrendRow] = {}
    cursor = from_date
    while cursor <= to_date:
        buckets[cursor] = RevenueTrendRow(
            date=cursor, collected_minor=0, refunded_minor=0, net_minor=0
        )
        cursor += timedelta(days=1)
    for payment in payments:
        day = to_local(payment.paid_at, context.timezone).date()
        if day in buckets:
            buckets[day].collected_minor += payment.amount_minor
    for refund in refunds:
        day = to_local(refund.refunded_at, context.timezone).date()
        if day in buckets:
            buckets[day].refunded_minor += refund.amount_minor
    ordered = []
    for i in range((to_date - from_date).days + 1):
        row = buckets[from_date + timedelta(days=i)]
        row.net_minor = row.collected_minor - row.refunded_minor
        ordered.append(row)
    collected = sum(row.collected_minor for row in ordered)
    refunded = sum(row.refunded_minor for row in ordered)
    return RevenueReport(
        from_date=from_date,
        to_date=to_date,
        timezone=context.timezone,
        currency=context.clinic.currency,
        rows=ordered,
        collected_minor=collected,
        refunded_minor=refunded,
        net_minor=collected - refunded,
    )


def _schedule_minutes_for_day(schedules: list[DoctorSchedule], day: date) -> int:
    total = 0
    for schedule in schedules:
        if schedule.weekday != day.weekday():
            continue
        if schedule.effective_from > day:
            continue
        if schedule.effective_to and schedule.effective_to < day:
            continue
        start_minutes = schedule.start_time.hour * 60 + schedule.start_time.minute
        end_minutes = schedule.end_time.hour * 60 + schedule.end_time.minute
        total += max(end_minutes - start_minutes, 0)
    return total


def utilization_report(
    db: Session, context: ClinicContext, from_date: date, to_date: date
) -> UtilizationReport:
    _validate_range(from_date, to_date)
    start, _ = _day_bounds(from_date, context.timezone)
    _, end = _day_bounds(to_date, context.timezone)
    doctors = (
        db.execute(
            select(Doctor)
            .where(Doctor.clinic_id == context.clinic_id, Doctor.is_active.is_(True))
            .order_by(Doctor.display_name)
        )
        .scalars()
        .all()
    )
    schedules = (
        db.execute(
            select(DoctorSchedule).where(
                DoctorSchedule.clinic_id == context.clinic_id,
                DoctorSchedule.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    booked_rows = db.execute(
        select(
            Appointment.doctor_id,
            func.sum(func.extract("epoch", Appointment.end_at - Appointment.start_at) / 60),
            func.count(Appointment.id),
        )
        .where(
            Appointment.clinic_id == context.clinic_id,
            Appointment.start_at >= start,
            Appointment.start_at < end,
            Appointment.status.in_(
                [
                    AppointmentStatus.confirmed,
                    AppointmentStatus.checked_in,
                    AppointmentStatus.in_progress,
                    AppointmentStatus.completed,
                ]
            ),
        )
        .group_by(Appointment.doctor_id)
    ).all()
    booked_map = {row[0]: (int(row[1] or 0), int(row[2] or 0)) for row in booked_rows}
    completed_map = dict(
        db.execute(
            select(Appointment.doctor_id, func.count(Appointment.id))
            .where(
                Appointment.clinic_id == context.clinic_id,
                Appointment.start_at >= start,
                Appointment.start_at < end,
                Appointment.status == AppointmentStatus.completed,
            )
            .group_by(Appointment.doctor_id)
        ).all()
    )
    days = [from_date + timedelta(days=i) for i in range((to_date - from_date).days + 1)]
    rows: list[DoctorUtilizationRow] = []
    for doctor in doctors:
        doctor_schedules = [s for s in schedules if s.doctor_id == doctor.id]
        scheduled = sum(_schedule_minutes_for_day(doctor_schedules, day) for day in days)
        booked, visits = booked_map.get(doctor.id, (0, 0))
        utilization = round((booked / scheduled) * 100, 1) if scheduled else 0.0
        rows.append(
            DoctorUtilizationRow(
                doctor_id=doctor.id,
                doctor_name=doctor.display_name,
                specialty=doctor.specialty,
                scheduled_minutes=scheduled,
                booked_minutes=booked,
                completed_visits=int(completed_map.get(doctor.id, 0)),
                utilization_pct=utilization,
            )
        )
    return UtilizationReport(
        from_date=from_date,
        to_date=to_date,
        timezone=context.timezone,
        currency=context.clinic.currency,
        rows=rows,
    )
