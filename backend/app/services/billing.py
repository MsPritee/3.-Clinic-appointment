import uuid
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.security import utcnow
from app.models.appointment import Appointment
from app.models.billing import Invoice, Payment, Refund
from app.models.catalog import Patient
from app.models.clinic import Clinic
from app.models.enums import (
    InvoiceStatus,
    MembershipRole,
    NotificationType,
    PaymentMethod,
    PaymentStatus,
    RefundStatus,
)
from app.models.identity import User
from app.schemas.billing import (
    InvoiceItemOut,
    InvoiceOut,
    PaymentListResponse,
    PaymentOut,
)
from app.services.audit import write_audit
from app.services.counters import next_reference
from app.services.notifications import notify_user, receipt_message
from app.services.serializers import invoice_totals
from app.services.tenancy import ClinicContext


def _load_invoice(db: Session, clinic_id: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
    invoice = (
        db.execute(
            select(Invoice)
            .options(
                joinedload(Invoice.items),
                joinedload(Invoice.payments).joinedload(Payment.refunds),
                joinedload(Invoice.appointment).joinedload(Appointment.patient),
            )
            .where(Invoice.id == invoice_id, Invoice.clinic_id == clinic_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if invoice is None:
        raise NotFoundError("Invoice not found.")
    return invoice


def get_invoice_for_context(db: Session, context: ClinicContext, invoice_id: uuid.UUID) -> Invoice:
    invoice = _load_invoice(db, context.clinic_id, invoice_id)
    appointment = invoice.appointment
    if context.role == MembershipRole.patient:
        if context.patient is None or appointment.patient_id != context.patient.id:
            raise NotFoundError("Invoice not found.")
    elif context.role == MembershipRole.doctor:
        if context.doctor is None or appointment.doctor_id != context.doctor.id:
            raise NotFoundError("Invoice not found.")
    return invoice


def _payment_actor_names(db: Session, invoice: Invoice) -> dict[uuid.UUID, str]:
    ids = {p.recorded_by_user_id for p in invoice.payments if p.recorded_by_user_id}
    if not ids:
        return {}
    rows = db.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all()
    return {row.id: row.full_name for row in rows}


def invoice_out(db: Session, invoice: Invoice) -> InvoiceOut:
    gross, refunded = invoice_totals(invoice)
    net = max(gross - refunded, 0)
    names = _payment_actor_names(db, invoice)
    return InvoiceOut(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        appointment_id=invoice.appointment_id,
        total_minor=invoice.total_minor,
        paid_minor=net,
        refunded_minor=refunded,
        balance_minor=max(invoice.total_minor - net, 0),
        currency=invoice.currency,
        status=invoice.status.value,
        issued_at=invoice.issued_at,
        items=[
            InvoiceItemOut(
                id=item.id,
                description=item.description,
                quantity=item.quantity,
                unit_price_minor=item.unit_price_minor,
                line_total_minor=item.line_total_minor,
            )
            for item in invoice.items
        ],
        payments=[
            PaymentOut(
                id=payment.id,
                amount_minor=payment.amount_minor,
                refunded_minor=sum(refund.amount_minor for refund in payment.refunds),
                currency=payment.currency,
                method=payment.method.value,
                status=payment.status.value,
                reference=payment.reference,
                receipt_number=payment.receipt_number,
                paid_at=payment.paid_at,
                recorded_by_name=names.get(payment.recorded_by_user_id),
                invoice_id=invoice.id,
                invoice_number=invoice.invoice_number,
                patient_name=invoice.appointment.patient.full_name,
            )
            for payment in sorted(invoice.payments, key=lambda p: p.paid_at)
        ],
    )


def recalculate_invoice(invoice: Invoice) -> None:
    gross, refunded = invoice_totals(invoice)
    net = gross - refunded
    if invoice.status == InvoiceStatus.void:
        return
    if invoice.total_minor == 0:
        invoice.status = InvoiceStatus.paid
    elif net >= invoice.total_minor:
        invoice.status = InvoiceStatus.paid
    elif net > 0:
        invoice.status = InvoiceStatus.partial
    elif refunded > 0:
        invoice.status = (
            InvoiceStatus.refunded
            if refunded >= invoice.total_minor
            else InvoiceStatus.partially_refunded
        )
    else:
        invoice.status = InvoiceStatus.unpaid


def record_payment(
    db: Session,
    context: ClinicContext,
    invoice_id: uuid.UUID,
    *,
    amount_minor: int,
    method: PaymentMethod | str,
    reference: str | None = None,
) -> InvoiceOut:
    if context.role not in {MembershipRole.clinic_admin, MembershipRole.receptionist}:
        raise ForbiddenError("Only clinic staff can record payments.")
    invoice = _load_invoice(db, context.clinic_id, invoice_id)
    if invoice.status == InvoiceStatus.void:
        raise ConflictError("INVOICE_VOID", "This invoice has been voided.")
    gross, refunded = invoice_totals(invoice)
    balance = max(invoice.total_minor - (gross - refunded), 0)
    if amount_minor <= 0:
        raise ConflictError("INVALID_AMOUNT", "Enter a payment amount greater than zero.")
    if amount_minor > balance:
        raise ConflictError(
            "AMOUNT_EXCEEDS_BALANCE",
            "The payment is greater than the outstanding balance.",
            {"balance_minor": balance},
        )
    clinic = db.get(Clinic, context.clinic_id)
    payment = Payment(
        clinic_id=context.clinic_id,
        invoice_id=invoice.id,
        amount_minor=amount_minor,
        currency=invoice.currency,
        method=method,
        status=PaymentStatus.succeeded,
        reference=reference,
        receipt_number=next_reference(db, context.clinic_id, "receipt_number", "RCPT", 6),
        recorded_by_user_id=context.user_id,
        paid_at=utcnow(),
    )
    invoice.payments.append(payment)
    db.flush()
    recalculate_invoice(invoice)
    receipt_message(
        db,
        clinic=clinic,
        patient_email=invoice.appointment.patient.email,
        patient_name=invoice.appointment.patient.full_name,
        receipt_number=payment.receipt_number,
        amount_minor=amount_minor,
        currency=invoice.currency,
    )
    if invoice.appointment.patient.user_id:
        notify_user(
            db,
            user_id=invoice.appointment.patient.user_id,
            clinic_id=context.clinic_id,
            notification_type=NotificationType.payment_received,
            title="Payment received",
            body=f"Receipt {payment.receipt_number} · {invoice.currency} {amount_minor / 100:,.2f}",
            link=f"/app/appointments/{invoice.appointment_id}",
        )
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="payment.recorded",
        resource_type="payment",
        resource_id=payment.id,
        meta={
            "invoice_id": str(invoice.id),
            "amount_minor": amount_minor,
            "method": method.value if hasattr(method, "value") else method,
            "receipt": payment.receipt_number,
        },
    )
    db.commit()
    invoice = _load_invoice(db, context.clinic_id, invoice.id)
    return invoice_out(db, invoice)


def refund_payment(
    db: Session,
    context: ClinicContext,
    payment_id: uuid.UUID,
    *,
    amount_minor: int,
    reason: str | None = None,
) -> InvoiceOut:
    if context.role not in {MembershipRole.clinic_admin, MembershipRole.receptionist}:
        raise ForbiddenError("Only clinic staff can issue refunds.")
    payment = (
        db.execute(
            select(Payment)
            .options(
                joinedload(Payment.refunds),
                joinedload(Payment.invoice).joinedload(Invoice.items),
                joinedload(Payment.invoice)
                .joinedload(Invoice.payments)
                .joinedload(Payment.refunds),
                joinedload(Payment.invoice)
                .joinedload(Invoice.appointment)
                .joinedload(Appointment.patient),
            )
            .where(Payment.id == payment_id, Payment.clinic_id == context.clinic_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if payment is None:
        raise NotFoundError("Payment not found.")
    already_refunded = sum(refund.amount_minor for refund in payment.refunds)
    refundable = payment.amount_minor - already_refunded
    if amount_minor <= 0 or amount_minor > refundable:
        raise ConflictError(
            "INVALID_REFUND",
            "Refund exceeds the refundable amount.",
            {"refundable_minor": max(refundable, 0)},
        )
    refund = Refund(
        clinic_id=context.clinic_id,
        payment_id=payment.id,
        amount_minor=amount_minor,
        reason=reason,
        status=RefundStatus.completed,
        created_by_user_id=context.user_id,
        refunded_at=utcnow(),
    )
    payment.refunds.append(refund)
    db.flush()
    if already_refunded + amount_minor >= payment.amount_minor:
        payment.status = PaymentStatus.refunded
    else:
        payment.status = PaymentStatus.partially_refunded
    invoice = payment.invoice
    recalculate_invoice(invoice)
    write_audit(
        db,
        clinic_id=context.clinic_id,
        actor_user_id=context.user_id,
        action="payment.refunded",
        resource_type="refund",
        resource_id=refund.id,
        meta={
            "payment_id": str(payment.id),
            "amount_minor": amount_minor,
            "reason": reason,
        },
    )
    db.commit()
    invoice = _load_invoice(db, context.clinic_id, invoice.id)
    return invoice_out(db, invoice)


def list_payments(
    db: Session,
    context: ClinicContext,
    *,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaymentListResponse:
    if context.role not in {MembershipRole.clinic_admin, MembershipRole.receptionist}:
        raise ForbiddenError("Only clinic staff can view payments.")
    query = (
        select(Payment)
        .options(
            joinedload(Payment.refunds),
            joinedload(Payment.invoice)
            .joinedload(Invoice.appointment)
            .joinedload(Appointment.patient),
        )
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .join(Appointment, Appointment.id == Invoice.appointment_id)
        .join(Patient, Patient.id == Appointment.patient_id)
        .where(Payment.clinic_id == context.clinic_id)
    )
    count_query = (
        select(func.count(Payment.id))
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .join(Appointment, Appointment.id == Invoice.appointment_id)
        .join(Patient, Patient.id == Appointment.patient_id)
        .where(Payment.clinic_id == context.clinic_id)
    )
    conditions = []
    if date_from:
        conditions.append(Payment.paid_at >= date_from)
    if date_to:
        conditions.append(Payment.paid_at < date_to)
    if search:
        like = f"%{search.strip()}%"
        conditions.append(
            or_(
                Patient.full_name.ilike(like),
                Payment.receipt_number.ilike(like),
                Payment.reference.ilike(like),
            )
        )
    for condition in conditions:
        query = query.where(condition)
        count_query = count_query.where(condition)
    total = int(db.execute(count_query).scalar_one())
    rows = (
        db.execute(
            query.order_by(Payment.paid_at.desc()).offset((page - 1) * page_size).limit(page_size)
        )
        .unique()
        .scalars()
        .all()
    )
    paid_ids = [row.id for row in rows]
    gross = int(
        db.execute(
            select(func.coalesce(func.sum(Payment.amount_minor), 0))
            .join(Invoice, Invoice.id == Payment.invoice_id)
            .join(Appointment, Appointment.id == Invoice.appointment_id)
            .join(Patient, Patient.id == Appointment.patient_id)
            .where(Payment.clinic_id == context.clinic_id, *conditions)
        ).scalar_one()
    )
    refunded = int(
        db.execute(
            select(func.coalesce(func.sum(Refund.amount_minor), 0))
            .join(Payment, Payment.id == Refund.payment_id)
            .join(Invoice, Invoice.id == Payment.invoice_id)
            .join(Appointment, Appointment.id == Invoice.appointment_id)
            .join(Patient, Patient.id == Appointment.patient_id)
            .where(Refund.clinic_id == context.clinic_id, *conditions)
        ).scalar_one()
    )
    names = _payment_actor_names_for_ids(db, paid_ids)
    return PaymentListResponse(
        items=[
            PaymentOut(
                id=row.id,
                amount_minor=row.amount_minor,
                refunded_minor=sum(refund.amount_minor for refund in row.refunds),
                currency=row.currency,
                method=row.method.value,
                status=row.status.value,
                reference=row.reference,
                receipt_number=row.receipt_number,
                paid_at=row.paid_at,
                recorded_by_name=names.get(row.recorded_by_user_id),
                invoice_id=row.invoice.id,
                invoice_number=row.invoice.invoice_number,
                patient_name=row.invoice.appointment.patient.full_name,
            )
            for row in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        collected_minor=gross - refunded,
        refunded_minor=refunded,
        currency=context.clinic.currency,
    )


def _payment_actor_names_for_ids(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = db.execute(select(User.id, User.full_name).where(User.id.in_(ids))).all()
    return {row.id: row.full_name for row in rows}
