import uuid
from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ForbiddenError
from app.core.time import combine_local
from app.models.enums import MembershipRole, PaymentMethod
from app.schemas.billing import (
    InvoiceOut,
    PaymentCreate,
    PaymentListResponse,
    RefundCreate,
)
from app.services.billing import (
    get_invoice_for_context,
    invoice_out,
    list_payments,
    record_payment,
    refund_payment,
)
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Billing"])

billing_roles = require_roles(MembershipRole.clinic_admin, MembershipRole.receptionist)


def _billing_roles_with_rls(*roles: MembershipRole):
    """Helper to create billing role requirement with RLS context."""
    allowed = set(roles)
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


billing_roles_rls = _billing_roles_with_rls(
    MembershipRole.clinic_admin, MembershipRole.receptionist
)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(
    invoice_id: uuid.UUID,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> InvoiceOut:
    invoice = get_invoice_for_context(db, context, invoice_id)
    return invoice_out(db, invoice)


@router.post("/invoices/{invoice_id}/payments", response_model=InvoiceOut)
def add_payment(
    invoice_id: uuid.UUID,
    payload: PaymentCreate,
    context: ClinicContext = Depends(billing_roles_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> InvoiceOut:
    return record_payment(
        db,
        context,
        invoice_id,
        amount_minor=payload.amount_minor,
        method=PaymentMethod(payload.method),
        reference=payload.reference,
    )


@router.post("/payments/{payment_id}/refunds", response_model=InvoiceOut)
def add_refund(
    payment_id: uuid.UUID,
    payload: RefundCreate,
    context: ClinicContext = Depends(billing_roles_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> InvoiceOut:
    return refund_payment(
        db,
        context,
        payment_id,
        amount_minor=payload.amount_minor,
        reason=payload.reason,
    )


@router.get("/payments", response_model=PaymentListResponse)
def payments_list(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: ClinicContext = Depends(billing_roles_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PaymentListResponse:
    start = combine_local(date_from, time.min, context.timezone) if date_from else None
    end = (
        combine_local(date_to + timedelta(days=1), time.min, context.timezone) if date_to else None
    )
    return list_payments(
        db,
        context,
        date_from=start,
        date_to=end,
        search=search,
        page=page,
        page_size=page_size,
    )
