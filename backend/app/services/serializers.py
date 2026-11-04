from sqlalchemy.orm import Session

from app.models.appointment import Appointment
from app.models.clinic import Clinic
from app.schemas.appointment import (
    AppointmentDetail,
    AppointmentOut,
    BranchMini,
    DoctorMini,
    InvoiceMini,
    QueueMini,
    ServiceMini,
    StatusHistoryOut,
)
from app.schemas.catalog import PatientMini


def invoice_totals(invoice) -> tuple[int, int]:
    if invoice is None:
        return 0, 0
    gross = sum(payment.amount_minor for payment in invoice.payments)
    refunded = sum(
        refund.amount_minor for payment in invoice.payments for refund in payment.refunds
    )
    return gross, refunded


def patient_mini(patient) -> PatientMini | None:
    if patient is None:
        return None
    return PatientMini(
        id=patient.id,
        patient_number=patient.patient_number,
        full_name=patient.full_name,
        phone=patient.phone,
        email=patient.email,
        date_of_birth=patient.date_of_birth,
    )


def appointment_out(
    db: Session, appointment: Appointment, clinic: Clinic, detail: bool = False
) -> AppointmentOut:
    invoice = appointment.invoice
    gross, refunded = invoice_totals(invoice)
    net_paid = max(gross - refunded, 0)
    invoice_mini = None
    if invoice is not None:
        invoice_mini = InvoiceMini(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            total_minor=invoice.total_minor,
            currency=invoice.currency,
            status=invoice.status.value,
            paid_minor=net_paid,
            balance_minor=max(invoice.total_minor - net_paid, 0),
        )
    queue_mini = None
    if appointment.queue_entry is not None:
        queue_mini = QueueMini(
            id=appointment.queue_entry.id,
            queue_number=appointment.queue_entry.queue_number,
            status=appointment.queue_entry.status.value,
        )
    payload = AppointmentOut(
        id=appointment.id,
        reference=appointment.reference,
        clinic_id=appointment.clinic_id,
        start_at=appointment.start_at,
        end_at=appointment.end_at,
        status=appointment.status.value,
        source=appointment.source.value,
        fee_minor=appointment.fee_minor,
        currency=appointment.currency,
        rescheduled_count=appointment.rescheduled_count,
        cancelled_reason=appointment.cancelled_reason,
        created_at=appointment.created_at,
        timezone=clinic.timezone,
        patient=patient_mini(appointment.patient),
        doctor=DoctorMini(
            id=appointment.doctor.id,
            display_name=appointment.doctor.display_name,
            specialty=appointment.doctor.specialty,
        ),
        service=ServiceMini(
            id=appointment.service.id,
            name=appointment.service.name,
            duration_minutes=appointment.service.duration_minutes,
            price_minor=appointment.service.price_minor,
            currency=appointment.service.currency,
        ),
        branch=BranchMini(id=appointment.branch.id, name=appointment.branch.name),
        invoice=invoice_mini,
        queue=queue_mini,
    )
    if detail:
        history = [
            StatusHistoryOut(
                id=row.id,
                from_status=row.from_status.value if row.from_status else None,
                to_status=row.to_status.value,
                reason=row.reason,
                created_at=row.created_at,
            )
            for row in appointment.status_history
        ]
        return AppointmentDetail(**payload.model_dump(), history=history)
    return payload
