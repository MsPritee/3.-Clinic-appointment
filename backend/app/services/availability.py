import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.security import utcnow
from app.core.time import combine_local, is_nonexistent_local, local_date, to_local
from app.models.appointment import Appointment
from app.models.catalog import Doctor, DoctorService, Service
from app.models.clinic import Clinic, ClinicSettings
from app.models.enums import AppointmentStatus, ScheduleExceptionType
from app.models.scheduling import DoctorSchedule, ScheduleException
from app.schemas.scheduling import SlotOut

ACTIVE_STATUSES = (
    AppointmentStatus.confirmed,
    AppointmentStatus.checked_in,
    AppointmentStatus.in_progress,
)


@dataclass
class ServiceContext:
    doctor: Doctor
    service: Service
    link: DoctorService
    duration_minutes: int
    price_minor: int
    currency: str


@dataclass
class BookableSlot:
    start_at: datetime
    end_at: datetime
    branch_id: uuid.UUID
    doctor: Doctor
    service: Service
    duration_minutes: int
    price_minor: int
    currency: str


def default_settings() -> SimpleNamespace:
    return SimpleNamespace(
        slot_granularity_minutes=15,
        min_notice_minutes=120,
        max_advance_days=60,
        buffer_before_minutes=0,
        buffer_after_minutes=0,
        cancellation_cutoff_minutes=120,
        allow_public_booking=True,
        opening_hours="Mon-Sat, 9:00 AM - 5:00 PM",
    )


def clinic_settings(clinic: Clinic) -> ClinicSettings | SimpleNamespace:
    return clinic.settings or default_settings()


def resolve_service(
    db: Session, clinic: Clinic, doctor_id: uuid.UUID, service_id: uuid.UUID
) -> ServiceContext:
    doctor = db.execute(
        select(Doctor).where(
            Doctor.id == doctor_id,
            Doctor.clinic_id == clinic.id,
            Doctor.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if doctor is None:
        raise ValidationError("The selected doctor is not available.")
    service = db.execute(
        select(Service).where(
            Service.id == service_id,
            Service.clinic_id == clinic.id,
            Service.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if service is None:
        raise ValidationError("The selected service is not available.")
    link = db.execute(
        select(DoctorService).where(
            DoctorService.clinic_id == clinic.id,
            DoctorService.doctor_id == doctor.id,
            DoctorService.service_id == service.id,
        )
    ).scalar_one_or_none()
    if link is None:
        raise ValidationError("This doctor does not offer the selected service.")
    duration = link.duration_override_minutes or service.duration_minutes
    price = (
        link.price_override_minor if link.price_override_minor is not None else service.price_minor
    )
    return ServiceContext(
        doctor=doctor,
        service=service,
        link=link,
        duration_minutes=duration,
        price_minor=price,
        currency=service.currency,
    )


def _overlaps(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
    return start < other_end and end > other_start


def normalize_requested_start(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is None:
        return combine_local(value.date(), value.time(), timezone_name)
    return value.astimezone(UTC)


def generate_slots(
    db: Session,
    clinic: Clinic,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    branch_id: uuid.UUID | None = None,
    exclude_appointment_id: uuid.UUID | None = None,
    public: bool = False,
) -> tuple[list[SlotOut], ServiceContext]:
    ctx = resolve_service(db, clinic, doctor_id, service_id)
    settings = clinic_settings(clinic)
    if public and not settings.allow_public_booking:
        raise ValidationError("Online booking is not enabled for this clinic.")

    tz = clinic.timezone
    now = utcnow()
    today = local_date(now, tz)
    start_date = max(from_date or today, today)
    end_date = to_date or (start_date + timedelta(days=6))
    max_date = today + timedelta(days=settings.max_advance_days)
    end_date = min(end_date, max_date)
    if end_date < start_date:
        return [], ctx
    if (end_date - start_date).days > 62:
        raise ValidationError("Select a date range of 62 days or fewer.")

    min_start = now + timedelta(minutes=settings.min_notice_minutes)
    range_start = combine_local(start_date, time.min, tz)
    range_end = combine_local(end_date + timedelta(days=1), time.min, tz)

    schedule_stmt = select(DoctorSchedule).where(
        DoctorSchedule.clinic_id == clinic.id,
        DoctorSchedule.doctor_id == ctx.doctor.id,
        DoctorSchedule.is_active.is_(True),
        DoctorSchedule.effective_from <= end_date,
        (DoctorSchedule.effective_to.is_(None) | (DoctorSchedule.effective_to >= start_date)),
    )
    if branch_id:
        schedule_stmt = schedule_stmt.where(DoctorSchedule.branch_id == branch_id)
    schedules = db.execute(schedule_stmt).scalars().all()

    exception_stmt = select(ScheduleException).where(
        ScheduleException.clinic_id == clinic.id,
        ScheduleException.doctor_id == ctx.doctor.id,
        ScheduleException.starts_at < range_end,
        ScheduleException.ends_at > range_start,
    )
    if branch_id:
        exception_stmt = exception_stmt.where(ScheduleException.branch_id == branch_id)
    exceptions = db.execute(exception_stmt).scalars().all()

    appointment_stmt = select(
        Appointment.id, Appointment.occupied_start_at, Appointment.occupied_end_at
    ).where(
        Appointment.clinic_id == clinic.id,
        Appointment.doctor_id == ctx.doctor.id,
        Appointment.status.in_(ACTIVE_STATUSES),
        Appointment.start_at < range_end,
        Appointment.end_at > range_start,
    )
    if exclude_appointment_id:
        appointment_stmt = appointment_stmt.where(Appointment.id != exclude_appointment_id)
    occupied = [
        (row.occupied_start_at, row.occupied_end_at) for row in db.execute(appointment_stmt).all()
    ]
    blocked = [
        (ex.starts_at, ex.ends_at)
        for ex in exceptions
        if ex.exception_type in {
            ScheduleExceptionType.leave,
            ScheduleExceptionType.closed,
            ScheduleExceptionType.delay,
            ScheduleExceptionType.temporarily_unavailable,
        }
    ]
    extra = [ex for ex in exceptions if ex.exception_type == ScheduleExceptionType.extra]

    granularity = max(settings.slot_granularity_minutes, 5)
    duration = timedelta(minutes=ctx.duration_minutes)
    buffer_before = timedelta(minutes=settings.buffer_before_minutes)
    buffer_after = timedelta(minutes=settings.buffer_after_minutes)

    slots: list[SlotOut] = []
    seen: set[tuple[datetime, uuid.UUID]] = set()
    current = start_date
    while current <= end_date:
        day_start = combine_local(current, time.min, tz)
        day_end = combine_local(current + timedelta(days=1), time.min, tz)
        windows: list[tuple[datetime, datetime, uuid.UUID]] = []

        for schedule in schedules:
            if schedule.weekday != current.weekday():
                continue
            if schedule.effective_from > current:
                continue
            if schedule.effective_to is not None and schedule.effective_to < current:
                continue
            if is_nonexistent_local(current, schedule.start_time, tz):
                continue
            window_start = combine_local(current, schedule.start_time, tz)
            window_end = combine_local(current, schedule.end_time, tz)
            windows.append((window_start, window_end, schedule.branch_id))

        for exception in extra:
            window_start = max(exception.starts_at, day_start)
            window_end = min(exception.ends_at, day_end)
            if window_end > window_start:
                windows.append((window_start, window_end, exception.branch_id))

        for window_start, window_end, window_branch in windows:
            cursor = window_start
            while cursor + duration <= window_end:
                slot_start = cursor
                slot_end = cursor + duration
                cursor = cursor + timedelta(minutes=granularity)
                if slot_start < min_start:
                    continue
                candidate_start = slot_start - buffer_before
                candidate_end = slot_end + buffer_after
                if any(
                    _overlaps(candidate_start, candidate_end, b_start, b_end)
                    for b_start, b_end in blocked
                ):
                    continue
                if any(
                    _overlaps(candidate_start, candidate_end, o_start, o_end)
                    for o_start, o_end in occupied
                ):
                    continue
                key = (slot_start, window_branch)
                if key in seen:
                    continue
                seen.add(key)
                local_start = to_local(slot_start, tz)
                slots.append(
                    SlotOut(
                        start_at=slot_start,
                        end_at=slot_end,
                        local_label=local_start.strftime("%a, %d %b · %I:%M %p"),
                        doctor_id=ctx.doctor.id,
                        service_id=ctx.service.id,
                        branch_id=window_branch,
                    )
                )
        current = current + timedelta(days=1)

    slots.sort(key=lambda item: (item.start_at, str(item.branch_id)))
    return slots, ctx


def bookable_slot(
    db: Session,
    clinic: Clinic,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    start_at: datetime,
    *,
    branch_id: uuid.UUID | None = None,
    exclude_appointment_id: uuid.UUID | None = None,
    public: bool = False,
) -> BookableSlot:
    tz = clinic.timezone
    requested = normalize_requested_start(start_at, tz)
    day = local_date(requested, tz)
    slots, ctx = generate_slots(
        db,
        clinic,
        doctor_id,
        service_id,
        from_date=day,
        to_date=day,
        branch_id=branch_id,
        exclude_appointment_id=exclude_appointment_id,
        public=public,
    )
    match = next((slot for slot in slots if slot.start_at == requested), None)
    if match is None:
        raise ValidationError(
            "That time is not available. Choose one of the available slots.",
            {"start_at": requested.isoformat()},
        )
    return BookableSlot(
        start_at=match.start_at,
        end_at=match.end_at,
        branch_id=match.branch_id,
        doctor=ctx.doctor,
        service=ctx.service,
        duration_minutes=ctx.duration_minutes,
        price_minor=ctx.price_minor,
        currency=ctx.currency,
    )
