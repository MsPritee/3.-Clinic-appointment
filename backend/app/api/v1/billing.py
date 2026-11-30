import hashlib
import uuid
from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, Query, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ConflictError, ForbiddenError
from app.core.time import combine_local
from app.models.enums import MembershipRole, PaymentMethod
from app.schemas.billing import (
    InvoiceOut,
    PaymentCreate,
    PaymentListResponse,
    PaymentRecordedOut,
    ReceiptOut,
    RefundCreate,
)
from app.services.billing import (
    get_invoice_for_context,
    get_receipt_for_context,
    invoice_out,
    list_payments,
    payment_request_hash,
    record_payment,
    refund_payment,
)
from app.services.idempotency import (
    complete_idempotency,
    normalise_idempotency_key,
    reserve_idempotency,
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


@router.post("/invoices/{invoice_id}/payments", response_model=PaymentRecordedOut)
def add_payment(
    invoice_id: uuid.UUID,
    payload: PaymentCreate,
    request: Request,
    context: ClinicContext = Depends(billing_roles_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> PaymentRecordedOut:
    caller_key = normalise_idempotency_key(request.headers.get("Idempotency-Key"))
    if caller_key is None and payload.idempotency_key:
        caller_key = normalise_idempotency_key(payload.idempotency_key)
    req_hash = payment_request_hash(
        invoice_id,
        amount_minor=payload.amount_minor,
        method=payload.method,
        reference=payload.reference,
    )
    reservation = None
    idem_scope = None
    idem_key = None
    if caller_key is not None:
        # RLS policy allows clinic-scoped rows only when scope == clinic:{id}.
        idem_scope = f"clinic:{context.clinic_id}"
        digest = hashlib.sha256(f"{invoice_id}:{caller_key}".encode("utf-8")).hexdigest()
        idem_key = f"payment:{digest}"
        reservation = reserve_idempotency(
            db, scope=idem_scope, key=idem_key, request_hash=req_hash
        )
        if not reservation.acquired:
            assert reservation.record is not None
            if reservation.record.request_hash != req_hash:
                db.rollback()
                raise ConflictError(
                    "IDEMPOTENCY_MISMATCH",
                    "This Idempotency-Key was already used with a different request payload.",
                )
            if reservation.record.response_json is not None:
                db.rollback()
                cached = reservation.record.response_json
                # Back-compat: legacy cache stored InvoiceOut only (no specific payment identity).
                if isinstance(cached, dict) and not cached.get("payment") and not cached.get("payment_id"):
                    payments = cached.get("payments") or []
                    if payments:
                        cached = {**cached, "payment_id": payments[-1].get("id"), "payment": payments[-1]}
                return PaymentRecordedOut.model_validate(cached)
            db.rollback()
            raise ConflictError(
                "IDEMPOTENCY_IN_PROGRESS",
                "A request with this Idempotency-Key is still in progress.",
            )

    result, _payment = record_payment(
        db,
        context,
        invoice_id,
        amount_minor=payload.amount_minor,
        method=PaymentMethod(payload.method),
        reference=payload.reference,
    )
    if reservation is not None and reservation.acquired and idem_scope is not None and idem_key is not None:
        complete_idempotency(
            db,
            scope=idem_scope,
            key=idem_key,
            status_code=200,
            response_json=jsonable_encoder(result),
        )
    db.commit()
    return result


@router.get("/payments/{payment_id}/receipt", response_model=ReceiptOut)
def payment_receipt(
    payment_id: uuid.UUID,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> ReceiptOut:
    return get_receipt_for_context(db, context, payment_id)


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
