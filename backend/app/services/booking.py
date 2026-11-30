import hashlib
import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import utcnow
from app.core.time import local_date
from app.models.appointment import Appointment, AppointmentStatusHistory, QueueEntry
from app.models.billing import Invoice, InvoiceItem, Payment
from app.models.catalog import Patient, Service
from app.models.clinic import Clinic, ClinicBranch
from app.models.enums import (
    AppointmentSource,
    AppointmentStatus,
    InvoiceStatus,
    MembershipRole,
    NotificationType,
    QueueStatus,
)
from app.models.platform import IdempotencyKey
from app.schemas.appointment import (
    AppointmentListResponse,
    AppointmentOut,
    PatientCreate,
)
from app.services.audit import write_audit
from app.services.availability import bookable_slot, clinic_settings, resolve_service
from app.services.counters import next_counter, next_reference, queue_counter_name
from app.services.notifications import (
    cancellation_messages,
    confirm_booking_messages,
    notify_user,
    reschedule_messages,
)
from app.services.patients import find_or_create_patient, patient_for_context
from app.services.serializers import appointment_out
from app.services.tenancy import ClinicContext

ACTIVE_STATUSES = (
    AppointmentStatus.confirmed,
    AppointmentStatus.checked_in,
    AppointmentStatus.in_progress,
)


def _load_appointment(db: Session, clinic_id: uuid.UUID, appointment_id: uuid.UUID) -> Appointment:
    appointment = (
        db.execute(
            select(Appointment)
            .options(
                joinedload(Appointment.patient),
                joinedload(Appointment.doctor),
                joinedload(Appointment.service),
                joinedload(Appointment.branch),
                joinedload(Appointment.invoice).joinedload(Invoice.items),
                joinedload(Appointment.invoice)
                .joinedload(Invoice.payments)
                .joinedload(Payment.refunds),
                joinedload(Appointment.queue_entry),
                selectinload(Appointment.status_history),
            )
            .where(Appointment.id == appointment_id, Appointment.clinic_id == clinic_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if appointment is None:
        raise NotFoundError("Appointment not found.")
    return appointment


def get_appointment_for_context(
    db: Session, context: ClinicContext, appointment_id: uuid.UUID
) -> Appointment:
    appointment = _load_appointment(db, context.clinic_id, appointment_id)
    if context.role == MembershipRole.doctor:
        if context.doctor is None or appointment.doctor_id != context.doctor.id:
            raise NotFoundError("Appointment not found.")
    elif context.role == MembershipRole.patient:
        if context.patient is None or appointment.patient_id != context.patient.id:
            raise NotFoundError("Appointment not found.")
    return appointment


def _permission_for_appointment(context: ClinicContext, appointment: Appointment) -> None:
    if context.role in {MembershipRole.clinic_admin, MembershipRole.receptionist}:
        return
    if context.role == MembershipRole.doctor and context.doctor:
        if appointment.doctor_id == context.doctor.id:
            return
    if context.role == MembershipRole.patient and context.patient:
        if appointment.patient_id == context.patient.id:
            return
    raise NotFoundError("Appointment not found.")


def _add_history(
    db: Session,
    appointment: Appointment,
    *,
    from_status: AppointmentStatus | None,
    to_status: AppointmentStatus,
    actor_user_id: uuid.UUID | None,
    reason: str | None = None,
) -> None:
    db.add(
        AppointmentStatusHistory(
            clinic_id=appointment.clinic_id,
            appointment_id=appointment.id,
            from_status=from_status,
            to_status=to_status,
            actor_user_id=actor_user_id,
            reason=reason,
        )
    )


def _create_invoice(
    db: Session,
    clinic: Clinic,
    appointment: Appointment,
    service: Service,
    amount_minor: int,
    currency: str,
) -> Invoice:
    invoice = Invoice(
        clinic_id=clinic.id,
        appointment_id=appointment.id,
        invoice_number=next_reference(db, clinic.id, "invoice_number", "INV", 6),
        total_minor=amount_minor,
        currency=currency,
        status=InvoiceStatus.paid if amount_minor == 0 else InvoiceStatus.unpaid,
    )
    db.add(invoice)
    db.flush()
    appointment.invoice = invoice
    db.add(
        InvoiceItem(
            clinic_id=clinic.id,
            invoice_id=invoice.id,
            description=service.name,
            quantity=1,
            unit_price_minor=amount_minor,
            line_total_minor=amount_minor,
        )
    )
    return invoice


def add_to_queue(db: Session, clinic: Clinic, appointment: Appointment) -> QueueEntry:
    if appointment.queue_entry is not None:
        return appointment.queue_entry
    queue_date = local_date(appointment.start_at, clinic.timezone)
    queue_number = next_counter(
        db,
        clinic.id,
        queue_counter_name(appointment.branch_id, appointment.doctor_id, queue_date),
    )
    entry = QueueEntry(
        clinic_id=clinic.id,
        branch_id=appointment.branch_id,
        doctor_id=appointment.doctor_id,
        appointment_id=appointment.id,
        queue_date=queue_date,
        queue_number=queue_number,
        status=QueueStatus.waiting,
        checked_in_at=utcnow(),
    )
    db.add(entry)
    db.flush()
    appointment.queue_entry = entry
    return entry


def _booking_request_hash(
    clinic_id: uuid.UUID,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    start_at: datetime,
    patient_full_name: str | None,
    patient_phone: str | None,
    patient_email: str | None,
) -> str:
    """Hash the stable booking fields only (IR-08 / design §7.6.4).

    The patient id is deliberately excluded: for an anonymous booking the patient
    row is allocated by the booking itself, so a resolved patient id must not
    influence the idempotency hash.
    """
    return hashlib.sha256(
        "|".join(
            (
                str(clinic_id),
                str(doctor_id),
                str(service_id),
                start_at.isoformat(),
                (patient_full_name or "").strip(),
                patient_phone or "",
                (patient_email or "").strip().lower(),
            )
        ).encode("utf-8")
    ).hexdigest()


def _booking_idempotency_scope(clinic: Clinic) -> str:
    """Return the RLS-compatible scope for booking idempotency rows.

    The ``idempotency_scope`` policy accepts only ``user:``, ``clinic:`` and
    ``global`` scopes. Booking requests already carry the validated clinic in
    ``app.current_clinic_id``, so a clinic-scoped row is the only safe fit.
    """
    return f"clinic:{clinic.id}"


def _booking_idempotency_key(key: str) -> str:
    """Namespace and bound a caller key inside the clinic scope.

    Callers may supply up to 120 characters and ``idempotency_keys.key`` is
    ``String(120)``. Hashing keeps the stored key at a fixed length while the
    prefix keeps booking keys distinct from other clinic-scoped operations.
    """
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return f"booking:{digest}"


def _idempotent_existing(
    db: Session,
    clinic: Clinic,
    key: str | None,
    request_hash: str,
) -> Appointment | None:
    if not key:
        return None
    existing = db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.scope == _booking_idempotency_scope(clinic),
            IdempotencyKey.key == _booking_idempotency_key(key),
        )
    ).scalar_one_or_none()
    if existing is None:
        return None
    if existing.request_hash != request_hash:
        raise ConflictError(
            "IDEMPOTENCY_MISMATCH",
            "This idempotency key was already used with a different booking request.",
        )
    appointment_id = (existing.response_json or {}).get("appointment_id")
    if appointment_id:
        return _load_appointment(db, clinic.id, uuid.UUID(appointment_id))
    return None


def _acquire_booking_lock(db: Session, clinic_id: uuid.UUID, idempotency_key: str) -> None:
    """Acquire the transaction-scoped booking idempotency advisory lock.

    IR-08 / design §7.6: the advisory lock serializes every request carrying the
    same ``(clinic, key)`` pair for the life of the transaction, including the
    case where no idempotency row exists yet.
    """
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
        {
            "lock_key": (
                f"booking:{clinic_id}:{hashlib.sha256(idempotency_key.encode('utf-8')).hexdigest()}"
            ),
        },
    )


def _store_idempotency(
    db: Session,
    *,
    clinic: Clinic,
    key: str,
    request_hash: str,
    response_json: dict,
    status_code: int,
) -> bool:
    """Store an idempotency response with ``ON CONFLICT DO NOTHING`` (§7.6).

    Returns ``True`` when the row was inserted and ``False`` when a concurrent
    writer already committed the same ``(scope, key)`` pair.
    """
    result = db.execute(
        pg_insert(IdempotencyKey)
        .values(
            scope=_booking_idempotency_scope(clinic),
            key=_booking_idempotency_key(key),
            request_hash=request_hash,
            response_json=response_json,
            status_code=status_code,
            expires_at=utcnow() + timedelta(days=1),
        )
        .on_conflict_do_nothing(index_elements=["scope", "key"])
    )
    return bool(result.rowcount)


def create_booking(
    db: Session,
    clinic: Clinic,
    *,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    start_at: datetime,
    patient: Patient,
    source: AppointmentSource,
    actor_user_id: uuid.UUID | None,
    branch_id: uuid.UUID | None = None,
    idempotency_key: str | None = None,
    public: bool = False,
) -> AppointmentOut:
    request_hash = _booking_request_hash(
        clinic.id,
        doctor_id,
        service_id,
        start_at,
        patient.full_name,
        patient.phone,
        patient.email,
    )
    if idempotency_key:
        _acquire_booking_lock(db, clinic.id, idempotency_key)
    existing = _idempotent_existing(db, clinic, idempotency_key, request_hash)
    if existing is not None:
        return appointment_out(db, existing, clinic)

    try:
        slot = bookable_slot(
            db,
            clinic,
            doctor_id,
            service_id,
            start_at,
            branch_id=branch_id,
            public=public,
        )
    except ValidationError as exc:
        raise ConflictError("SLOT_UNAVAILABLE", exc.message, exc.details) from exc

    settings = clinic_settings(clinic)
    occupied_start = slot.start_at - timedelta(minutes=settings.buffer_before_minutes)
    occupied_end = slot.end_at + timedelta(minutes=settings.buffer_after_minutes)

    appointment = Appointment(
        clinic_id=clinic.id,
        branch_id=slot.branch_id,
        patient_id=patient.id,
        doctor_id=slot.doctor.id,
        service_id=slot.service.id,
        reference=next_reference(db, clinic.id, "appointment_reference", "APT", 6),
        start_at=slot.start_at,
        end_at=slot.end_at,
        occupied_start_at=occupied_start,
        occupied_end_at=occupied_end,
        status=AppointmentStatus.confirmed,
        source=source,
        fee_minor=slot.price_minor,
        currency=slot.currency,
        created_by_user_id=actor_user_id,
    )
    db.add(appointment)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "sqlstate", None) == "23P01":
            raise ConflictError(
                "SLOT_UNAVAILABLE",
                "That slot was just booked by someone else. Choose another time.",
            ) from exc
        raise

    _add_history(
        db,
        appointment,
        from_status=None,
        to_status=AppointmentStatus.confirmed,
        actor_user_id=actor_user_id,
        reason="Appointment booked",
    )
    invoice = _create_invoice(
        db, clinic, appointment, slot.service, slot.price_minor, slot.currency
    )
    confirm_booking_messages(db, appointment, clinic, patient.email)
    if patient.user_id:
        notify_user(
            db,
            user_id=patient.user_id,
            clinic_id=clinic.id,
            notification_type=NotificationType.appointment_booked,
            title="Appointment confirmed",
            body=f"{clinic.name} · {appointment.reference}",
            link=f"/app/appointments/{appointment.id}",
        )
    write_audit(
        db,
        clinic_id=clinic.id,
        actor_user_id=actor_user_id,
        action="appointment.created",
        resource_type="appointment",
        resource_id=appointment.id,
        meta={
            "reference": appointment.reference,
            "doctor_id": str(slot.doctor.id),
            "service_id": str(slot.service.id),
            "start_at": slot.start_at.isoformat(),
            "source": source.value,
            "invoice_id": str(invoice.id),
        },
    )
    if idempotency_key:
        stored = _store_idempotency(
            db,
            clinic=clinic,
            key=idempotency_key,
            request_hash=request_hash,
            response_json={"appointment_id": str(appointment.id)},
            status_code=201,
        )
        if not stored:
            # IR-08 / design §7.6: the advisory lock is the primary serializer;
            # a lost insert is retried once by replaying the committed response.
            db.rollback()
            existing = _idempotent_existing(db, clinic, idempotency_key, request_hash)
            if existing is None:
                raise ConflictError(
                    "IDEMPOTENCY_CONFLICT",
                    "This idempotency key could not be resolved after a conflict.",
                )
            return appointment_out(db, existing, clinic)
    db.commit()
    appointment = _load_appointment(db, clinic.id, appointment.id)
    return appointment_out(db, appointment, clinic)


def reschedule_appointment(
    db: Session,
    context: ClinicContext,
    appointment_id: uuid.UUID,
    start_at: datetime,
    *,
    reason: str | None = None,
) -> AppointmentOut:
    appointment = get_appointment_for_context(db, context, appointment_id)
    if appointment.status != AppointmentStatus.confirmed:
        raise ConflictError(
            "INVALID_STATE_TRANSITION",
            "Only a confirmed appointment can be rescheduled.",
        )
    if context.role == MembershipRole.patient:
        settings = clinic_settings(context.clinic)
        if appointment.start_at - utcnow() < timedelta(
            minutes=settings.cancellation_cutoff_minutes
        ):
            raise ConflictError(
                "RESCHEDULE_WINDOW_CLOSED",
                "This appointment can no longer be rescheduled online. Please call the clinic.",
            )
    try:
        slot = bookable_slot(
            db,
            context.clinic,
            appointment.doctor_id,
            appointment.service_id,
            start_at,
            exclude_appointment_id=appointment.id,
            public=context.role == MembershipRole.patient,
        )
    except ValidationError as exc:
        raise ConflictError("SLOT_UNAVAILABLE", exc.message, exc.details) from exc

    settings = clinic_settings(context.clinic)
    old_start = appointment.start_at
    appointment.start_at = slot.start_at
    appointment.end_at = slot.end_at
    appointment.occupied_start_at = slot.start_at - timedelta(
        minutes=settings.buffer_before_minutes
    )
    appointment.occupied_end_at = slot.end_at + timedelta(minutes=settings.buffer_after_minutes)
    appointment.branch_id = slot.branch_id
    appointment.rescheduled_count += 1
    _add_history(
        db,
        appointment,
        from_status=appointment.status,
        to_status=appointment.status,
        actor_user_id=context.user_id,
        reason=reason or f"Rescheduled from {old_start.isoformat()}",
    )
    reschedule_messages(db, appointment, context.clinic, appointment.patient.email)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="appointment.rescheduled",
        resource_type="appointment",
        resource_id=appointment.id,
        meta={
            "reference": appointment.reference,
            "from": old_start.isoformat(),
            "to": slot.start_at.isoformat(),
        },
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(getattr(exc.orig, "diag", None), "sqlstate", None) == "23P01":
            raise ConflictError(
                "SLOT_UNAVAILABLE", "That slot is no longer available. Choose another time."
            ) from exc
        raise
    appointment = _load_appointment(db, context.clinic_id, appointment.id)
    return appointment_out(db, appointment, context.clinic, detail=True)


def cancel_appointment(
    db: Session,
    context: ClinicContext,
    appointment_id: uuid.UUID,
    reason: str | None = None,
) -> AppointmentOut:
    appointment = get_appointment_for_context(db, context, appointment_id)
    if appointment.status not in {AppointmentStatus.confirmed, AppointmentStatus.checked_in}:
        raise ConflictError(
            "INVALID_STATE_TRANSITION", "This appointment can no longer be cancelled."
        )
    if context.role == MembershipRole.patient:
        settings = clinic_settings(context.clinic)
        if appointment.start_at - utcnow() < timedelta(
            minutes=settings.cancellation_cutoff_minutes
        ):
            raise ConflictError(
                "CANCELLATION_WINDOW_CLOSED",
                "This appointment can no longer be cancelled online. Please call the clinic.",
            )
        if appointment.status == AppointmentStatus.checked_in:
            raise ForbiddenError("Please speak to the receptionist to cancel a checked-in visit.")
    previous = appointment.status
    appointment.status = AppointmentStatus.cancelled
    appointment.cancelled_reason = reason or (
        "Cancelled by patient"
        if context.role == MembershipRole.patient
        else "Cancelled by clinic staff"
    )
    _add_history(
        db,
        appointment,
        from_status=previous,
        to_status=AppointmentStatus.cancelled,
        actor_user_id=context.user_id,
        reason=appointment.cancelled_reason,
    )
    if appointment.invoice and appointment.invoice.status in {
        InvoiceStatus.unpaid,
        InvoiceStatus.partial,
    }:
        appointment.invoice.status = InvoiceStatus.void
    if appointment.queue_entry and appointment.queue_entry.status in {
        QueueStatus.waiting,
        QueueStatus.called,
    }:
        appointment.queue_entry.status = QueueStatus.skipped
        appointment.queue_entry.completed_at = utcnow()
    cancellation_messages(db, appointment, context.clinic, appointment.patient.email)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="appointment.cancelled",
        resource_type="appointment",
        resource_id=appointment.id,
        meta={"reference": appointment.reference, "reason": appointment.cancelled_reason},
    )
    db.commit()
    appointment = _load_appointment(db, context.clinic_id, appointment.id)
    return appointment_out(db, appointment, context.clinic, detail=True)


def change_status(
    db: Session,
    context: ClinicContext,
    appointment_id: uuid.UUID,
    action: str,
    reason: str | None = None,
) -> AppointmentOut:
    appointment = get_appointment_for_context(db, context, appointment_id)
    if context.role == MembershipRole.doctor and (
        context.doctor is None or appointment.doctor_id != context.doctor.id
    ):
        raise ForbiddenError("You can only update your own appointments.")
    if context.role == MembershipRole.patient:
        raise ForbiddenError("Patients cannot change consultation status.")

    now = utcnow()
    transitions = {
        "check_in": (
            {AppointmentStatus.confirmed},
            AppointmentStatus.checked_in,
            {MembershipRole.clinic_admin, MembershipRole.receptionist},
        ),
        "start": (
            {AppointmentStatus.checked_in},
            AppointmentStatus.in_progress,
            {MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor},
        ),
        "complete": (
            {AppointmentStatus.in_progress},
            AppointmentStatus.completed,
            {MembershipRole.clinic_admin, MembershipRole.doctor},
        ),
        "no_show": (
            {AppointmentStatus.confirmed, AppointmentStatus.checked_in},
            AppointmentStatus.no_show,
            {MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor},
        ),
    }
    if action not in transitions:
        raise ValidationError("Unknown appointment action.")
    allowed_from, new_status, allowed_roles = transitions[action]
    if context.role not in allowed_roles:
        raise ForbiddenError("Your role cannot perform this action.")
    if appointment.status not in allowed_from:
        raise ConflictError(
            "INVALID_STATE_TRANSITION",
            f"Cannot {action.replace('_', ' ')} an appointment that is {appointment.status.value}.",
        )

    previous = appointment.status
    appointment.status = new_status
    if action == "no_show":
        appointment.cancelled_reason = reason or "Patient did not attend"
    _add_history(
        db,
        appointment,
        from_status=previous,
        to_status=new_status,
        actor_user_id=context.user_id,
        reason=reason,
    )

    if action == "check_in":
        entry = add_to_queue(db, context.clinic, appointment)
        entry.checked_in_at = now
    elif appointment.queue_entry:
        entry = appointment.queue_entry
        if action == "start":
            entry.status = QueueStatus.in_progress
            entry.started_at = now
        elif action == "complete":
            entry.status = QueueStatus.done
            entry.completed_at = now
        elif action == "no_show":
            entry.status = QueueStatus.skipped
            entry.completed_at = now

    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action=f"appointment.{action}",
        resource_type="appointment",
        resource_id=appointment.id,
        meta={"reference": appointment.reference, "reason": reason},
    )
    db.commit()
    appointment = _load_appointment(db, context.clinic_id, appointment.id)
    return appointment_out(db, appointment, context.clinic, detail=True)


def create_walk_in(
    db: Session,
    context: ClinicContext,
    *,
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    patient_id: uuid.UUID | None,
    patient_payload: PatientCreate | None,
    branch_id: uuid.UUID | None = None,
) -> AppointmentOut:
    clinic = context.clinic
    ctx = resolve_service(db, clinic, doctor_id, service_id)
    if patient_id:
        patient = patient_for_context(db, context, patient_id)
    elif patient_payload:
        patient = find_or_create_patient(
            db,
            clinic,
            full_name=patient_payload.full_name,
            phone=patient_payload.phone,
            email=patient_payload.email,
            date_of_birth=patient_payload.date_of_birth,
            gender=patient_payload.gender,
            address=patient_payload.address,
        )
    else:
        raise ValidationError("Select an existing patient or provide patient details.")

    branch = None
    if branch_id:
        branch = db.execute(
            select(ClinicBranch).where(
                ClinicBranch.id == branch_id, ClinicBranch.clinic_id == clinic.id
            )
        ).scalar_one_or_none()
    if branch is None:
        branch = (
            db.execute(
                select(ClinicBranch).where(
                    ClinicBranch.clinic_id == clinic.id, ClinicBranch.is_active.is_(True)
                )
            )
            .scalars()
            .first()
        )
    if branch is None:
        raise ValidationError("This clinic has no active branch.")

    now = utcnow().replace(second=0, microsecond=0)
    end_at = now + timedelta(minutes=ctx.duration_minutes)
    appointment = Appointment(
        clinic_id=clinic.id,
        branch_id=branch.id,
        patient_id=patient.id,
        doctor_id=ctx.doctor.id,
        service_id=ctx.service.id,
        reference=next_reference(db, clinic.id, "appointment_reference", "APT", 6),
        start_at=now,
        end_at=end_at,
        occupied_start_at=now,
        occupied_end_at=end_at,
        status=AppointmentStatus.checked_in,
        source=AppointmentSource.walk_in,
        fee_minor=ctx.price_minor,
        currency=ctx.currency,
        created_by_user_id=context.user_id,
    )
    db.add(appointment)
    db.flush()
    _add_history(
        db,
        appointment,
        from_status=None,
        to_status=AppointmentStatus.checked_in,
        actor_user_id=context.user_id,
        reason="Walk-in registered",
    )
    _create_invoice(db, clinic, appointment, ctx.service, ctx.price_minor, ctx.currency)
    add_to_queue(db, clinic, appointment)
    write_audit(
        db,
        clinic_id=clinic.id,
        actor_user_id=context.user_id,
        action="appointment.walk_in",
        resource_type="appointment",
        resource_id=appointment.id,
        meta={"reference": appointment.reference, "patient_id": str(patient.id)},
    )
    db.commit()
    appointment = _load_appointment(db, clinic.id, appointment.id)
    return appointment_out(db, appointment, clinic, detail=True)


def list_appointments(
    db: Session,
    context: ClinicContext,
    *,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    doctor_id: uuid.UUID | None = None,
    status: AppointmentStatus | None = None,
    patient_id: uuid.UUID | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> AppointmentListResponse:
    query = select(Appointment).where(Appointment.clinic_id == context.clinic_id)
    count_query = select(func.count(Appointment.id)).where(
        Appointment.clinic_id == context.clinic_id
    )
    conditions = []
    if context.role == MembershipRole.patient:
        if context.patient is None:
            raise ForbiddenError("Patient profile not found.")
        conditions.append(Appointment.patient_id == context.patient.id)
    elif context.role == MembershipRole.doctor:
        if context.doctor is None:
            raise ForbiddenError("Doctor profile not found.")
        conditions.append(Appointment.doctor_id == context.doctor.id)
    elif doctor_id:
        conditions.append(Appointment.doctor_id == doctor_id)
    if patient_id and context.role != MembershipRole.patient:
        conditions.append(Appointment.patient_id == patient_id)
    if status:
        conditions.append(Appointment.status == status)
    if date_from:
        conditions.append(Appointment.start_at >= date_from)
    if date_to:
        conditions.append(Appointment.start_at < date_to)
    if search:
        like = f"%{search.strip()}%"
        query = query.join(Patient, Patient.id == Appointment.patient_id)
        count_query = count_query.join(Patient, Patient.id == Appointment.patient_id)
        conditions.append(
            Patient.full_name.ilike(like)
            | Patient.phone.ilike(like)
            | Appointment.reference.ilike(like)
        )
    for condition in conditions:
        query = query.where(condition)
        count_query = count_query.where(condition)

    total = int(db.execute(count_query).scalar_one())
    rows = (
        db.execute(
            query.options(
                joinedload(Appointment.patient),
                joinedload(Appointment.doctor),
                joinedload(Appointment.service),
                joinedload(Appointment.branch),
                joinedload(Appointment.invoice)
                .joinedload(Invoice.payments)
                .joinedload(Payment.refunds),
                joinedload(Appointment.queue_entry),
            )
            .order_by(Appointment.start_at, Appointment.created_at)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    return AppointmentListResponse(
        items=[appointment_out(db, row, context.clinic) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        timezone=context.clinic.timezone,
    )


def list_patient_appointments(
    db: Session,
    context: ClinicContext,
    patient_id: uuid.UUID,
    *,
    page: int = 1,
    page_size: int = 20,
) -> AppointmentListResponse:
    patient = patient_for_context(db, context, patient_id)
    return list_appointments(
        db,
        context,
        patient_id=patient.id,
        page=page,
        page_size=page_size,
    )
