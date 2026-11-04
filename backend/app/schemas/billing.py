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


class RefundCreate(BaseModel):
    amount_minor: int = Field(gt=0)
    reason: str | None = Field(default=None, max_length=500)


class PaymentListResponse(BaseModel):
    items: list[PaymentOut]
    total: int
    page: int
    page_size: int
    collected_minor: int
    refunded_minor: int
    currency: str
