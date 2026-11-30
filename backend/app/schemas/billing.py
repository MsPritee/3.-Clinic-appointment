import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PaymentOut(BaseModel):
    id: uuid.UUID
    amount_minor: int
    refunded_minor: int = 0
    currency: str
    method: str
    status: str
    reference: str | None
    receipt_number: str
    paid_at: datetime
    recorded_by_name: str | None = None
    invoice_id: uuid.UUID | None = None
    invoice_number: str | None = None
    patient_name: str | None = None


class RefundOut(BaseModel):
    id: uuid.UUID
    amount_minor: int
    reason: str | None
    status: str
    refunded_at: datetime


class InvoiceItemOut(BaseModel):
    id: uuid.UUID
    description: str
    quantity: int
    unit_price_minor: int
    line_total_minor: int


class InvoiceOut(BaseModel):
    id: uuid.UUID
    invoice_number: str
    appointment_id: uuid.UUID
    total_minor: int
    paid_minor: int
    refunded_minor: int
    balance_minor: int
    currency: str
    status: str
    issued_at: datetime
    items: list[InvoiceItemOut]
    payments: list[PaymentOut] = []


class PaymentCreate(BaseModel):
    amount_minor: int = Field(gt=0)
    method: str = Field(pattern="^(cash|upi|card|other)$")
    reference: str | None = Field(default=None, max_length=120)
    # Accepted for compatibility; idempotency is primarily enforced via
    # the Idempotency-Key request header for payment collection.
    idempotency_key: str | None = Field(default=None, max_length=120)


class RefundCreate(BaseModel):
    amount_minor: int = Field(gt=0)
    reason: str | None = Field(default=None, max_length=500)


class PaymentRecordedOut(InvoiceOut):
    """Invoice state after a payment action, plus the specific payment for recovery/replay."""

    payment_id: uuid.UUID | None = None
    payment: PaymentOut | None = None


class PaymentListResponse(BaseModel):
    items: list[PaymentOut]
    total: int
    page: int
    page_size: int
    collected_minor: int
    refunded_minor: int
    currency: str


class ReceiptOut(BaseModel):
    receipt_number: str
    payment_id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str
    appointment_id: uuid.UUID
    appointment_reference: str
    appointment_date: datetime
    patient_name: str
    patient_number: str | None = None
    doctor_name: str | None = None
    service_name: str | None = None
    clinic_name: str
    clinic_phone: str | None = None
    clinic_email: str | None = None
    clinic_address: str | None = None
    payment_amount_minor: int
    payment_method: str
    payment_reference: str | None = None
    payment_status: str
    paid_at: datetime
    total_invoice_amount_minor: int
    previous_payments_minor: int
    amount_paid_total_minor: int
    refunded_minor: int = 0
    remaining_balance_minor: int
    currency: str
    invoice_status: str
    issued_at: datetime
    items: list[InvoiceItemOut] = []
    payments: list[PaymentOut] = []
