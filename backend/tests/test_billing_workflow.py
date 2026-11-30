import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.models.appointment import Appointment
from app.models.billing import Invoice, Payment
from app.models.catalog import Doctor, DoctorService, Patient, Service
from app.models.clinic import Clinic, ClinicBranch, ClinicMembership
from app.models.enums import (
    AppointmentSource,
    AppointmentStatus,
    InvoiceStatus,
    MembershipRole,
    MembershipStatus,
)
from tests.conftest import clinic_base, login


def _client_login(email: str):
    client = TestClient(app)
    client.__enter__()
    identity = login(client, email)
    identity["test_client"] = client
    return identity


def _close_identity(identity):
    identity.get("test_client", identity.get("client")).__exit__(None, None, None)


def _clinic(admin_db, slug: str):
    return admin_db.execute(select(Clinic).where(Clinic.slug == slug)).scalar_one()


def _seed_context(admin_db, slug: str = "sunrise"):
    clinic = _clinic(admin_db, slug)
    branch = admin_db.execute(select(ClinicBranch).where(ClinicBranch.clinic_id == clinic.id)).scalars().first()
    doctor = admin_db.execute(select(Doctor).where(Doctor.clinic_id == clinic.id)).scalars().first()
    service = admin_db.execute(select(Service).where(Service.clinic_id == clinic.id)).scalars().first()
    patient = admin_db.execute(select(Patient).where(Patient.clinic_id == clinic.id)).scalars().first()
    membership = admin_db.execute(
        select(ClinicMembership).where(
            ClinicMembership.clinic_id == clinic.id,
            ClinicMembership.role == MembershipRole.receptionist,
            ClinicMembership.status == MembershipStatus.active,
        )
    ).scalars().first()
    ds = admin_db.execute(
        select(DoctorService).where(
            DoctorService.clinic_id == clinic.id,
            DoctorService.doctor_id == doctor.id,
            DoctorService.service_id == service.id,
        )
    ).scalars().first()
    fee_minor = None
    if ds is not None:
        fee_minor = getattr(ds, "fee_minor", None) or getattr(ds, "price_minor", None)
    if not fee_minor:
        fee_minor = getattr(service, "price_minor", None) or 50000
    return {
        "clinic": clinic,
        "branch": branch,
        "doctor": doctor,
        "service": service,
        "patient": patient,
        "membership": membership,
        "fee_minor": int(fee_minor),
        "currency": clinic.currency or "INR",
    }


def _make_appointment(
    admin_db,
    ctx,
    *,
    status: AppointmentStatus,
    invoice_status: InvoiceStatus = InvoiceStatus.unpaid,
    paid_minor: int = 0,
    ref_suffix: str | None = None,
):
    suffix = ref_suffix or uuid.uuid4().hex[:8]
    # Schedule strictly after the doctor's latest occupied slot so the DB exclusion
    # constraint can never collide, regardless of how many appointments other tests created.
    latest = admin_db.execute(
        select(func.max(Appointment.occupied_end_at)).where(
            Appointment.clinic_id == ctx["clinic"].id,
            Appointment.doctor_id == ctx["doctor"].id,
        )
    ).scalar()
    base = latest or datetime.now(timezone.utc)
    offset = int(uuid.uuid4().hex[:4], 16) % 400
    start = base.replace(second=0, microsecond=0) + timedelta(days=1, minutes=offset)
    end = start + timedelta(minutes=30)
    appt = Appointment(
        id=uuid.uuid4(),
        clinic_id=ctx["clinic"].id,
        branch_id=ctx["branch"].id,
        doctor_id=ctx["doctor"].id,
        service_id=ctx["service"].id,
        patient_id=ctx["patient"].id,
        start_at=start,
        end_at=end,
        occupied_start_at=start,
        occupied_end_at=end,
        status=status,
        source=AppointmentSource.reception,
        reference=f"TST-{suffix}",
        fee_minor=ctx["fee_minor"],
        currency=ctx["currency"],
    )
    admin_db.add(appt)
    admin_db.flush()
    invoice = Invoice(
        id=uuid.uuid4(),
        clinic_id=ctx["clinic"].id,
        appointment_id=appt.id,
        invoice_number=f"INV-TST-{suffix}",
        status=invoice_status,
        total_minor=ctx["fee_minor"],
        currency=ctx["currency"],
        issued_at=datetime.now(timezone.utc),
    )
    admin_db.add(invoice)
    admin_db.flush()
    if paid_minor > 0:
        payment = Payment(
            id=uuid.uuid4(),
            clinic_id=ctx["clinic"].id,
            invoice_id=invoice.id,
            amount_minor=paid_minor,
            currency=ctx["currency"],
            method="cash",
            status="succeeded",
            receipt_number=f"RCPT-TST-{suffix}",
            recorded_by_user_id=ctx["membership"].user_id if ctx["membership"] else None,
            paid_at=datetime.now(timezone.utc),
        )
        admin_db.add(payment)
        admin_db.flush()
        invoice.status = InvoiceStatus.paid if paid_minor >= ctx["fee_minor"] else InvoiceStatus.partial
    admin_db.commit()
    admin_db.refresh(appt)
    admin_db.refresh(invoice)
    return appt, invoice


def _post_payment(client, base, headers, invoice_id, amount_minor, method="cash", reference=None, idem=None):
    req_headers = dict(headers)
    if idem:
        req_headers["Idempotency-Key"] = idem
    payload = {"amount_minor": amount_minor, "method": method}
    if reference is not None:
        payload["reference"] = reference
    return client.post(f"{base}/invoices/{invoice_id}/payments", headers=req_headers, json=payload)


@pytest.fixture()
def reception_ctx(admin_db):
    ctx = _seed_context(admin_db, "sunrise")
    identity = _client_login("reception@sunrise.demo")
    identity["base"] = clinic_base(identity, "sunrise")
    try:
        yield identity, ctx
    finally:
        _close_identity(identity)


def test_completed_appointment_checkout_full_payment(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed)
    resp = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, ctx["fee_minor"], "cash", "ref-full", idem="pay-full-1")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] == str(invoice.id)
    assert body["status"] == "paid"
    assert body["paid_minor"] == ctx["fee_minor"]
    assert body["balance_minor"] == 0
    assert len(body["payments"]) == 1
    assert body["payments"][0]["receipt_number"]
    assert body["payments"][0]["reference"] == "ref-full"


def test_partial_and_multiple_payments_settle_invoice(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed)
    first_amount = max(1, ctx["fee_minor"] // 2)
    second_amount = ctx["fee_minor"] - first_amount
    r1 = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, first_amount, "upi", idem="part-1")
    assert r1.status_code == 200, r1.text
    b1 = r1.json()
    assert b1["status"] == "partial"
    assert b1["paid_minor"] == first_amount
    assert b1["balance_minor"] == ctx["fee_minor"] - first_amount
    r2 = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, second_amount, "cash", idem="part-2")
    assert r2.status_code == 200, r2.text
    b2 = r2.json()
    assert b2["status"] == "paid"
    assert b2["paid_minor"] == ctx["fee_minor"]
    assert b2["balance_minor"] == 0
    assert len(b2["payments"]) == 2


def test_invalid_amounts_and_overpayment_rejected(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed)
    zero = identity["client"].post(
        f"{identity['base']}/invoices/{invoice.id}/payments",
        headers=identity["headers"],
        json={"amount_minor": 0, "method": "cash"},
    )
    assert zero.status_code in (400, 409, 422), zero.text
    over = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, ctx["fee_minor"] + 1, "cash", idem="over-1")
    assert over.status_code == 409, over.text
    assert over.json()["error"]["code"] == "AMOUNT_EXCEEDS_BALANCE"
    admin_db.expire_all()
    count = admin_db.execute(select(Payment).where(Payment.invoice_id == invoice.id)).scalars().all()
    assert count == []


def test_duplicate_idempotent_request_does_not_create_duplicate_payment(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed)
    headers = dict(identity["headers"])
    headers["Idempotency-Key"] = "idem-same"
    payload = {"amount_minor": ctx["fee_minor"], "method": "cash", "reference": "same"}
    r1 = identity["client"].post(f"{identity['base']}/invoices/{invoice.id}/payments", headers=headers, json=payload)
    r2 = identity["client"].post(f"{identity['base']}/invoices/{invoice.id}/payments", headers=headers, json=payload)
    assert r1.status_code == 200, r1.text
    assert r2.status_code == 200, r2.text
    b1, b2 = r1.json(), r2.json()
    # Replay/response must identify the original payment for recovery (lost-response retry).
    assert b1.get("payment_id") and b1.get("payment"), b1
    assert b1["payment_id"] == b1["payment"]["id"]
    assert b1["payment_id"] == b2.get("payment_id")
    assert b1["payment"]["receipt_number"] == b2["payment"]["receipt_number"]
    assert b1["payments"][0]["id"] == b2["payments"][0]["id"] == b1["payment_id"]
    assert b1["paid_minor"] == b2["paid_minor"] == ctx["fee_minor"]
    # Original payment receipt remains fetchable and correct after replay.
    rec = identity["client"].get(
        f"{identity['base']}/payments/{b1['payment_id']}/receipt",
        headers=identity["headers"],
    )
    assert rec.status_code == 200, rec.text
    assert rec.json()["payment_id"] == b1["payment_id"]
    assert rec.json()["receipt_number"] == b1["payment"]["receipt_number"]
    admin_db.expire_all()
    payments = admin_db.execute(select(Payment).where(Payment.invoice_id == invoice.id)).scalars().all()
    assert len(payments) == 1


@pytest.mark.parametrize(
    "status",
    [
        AppointmentStatus.cancelled,
        AppointmentStatus.no_show,
        AppointmentStatus.confirmed,
        AppointmentStatus.checked_in,
        AppointmentStatus.in_progress,
    ],
)
def test_ineligible_appointment_status_rejected(reception_ctx, admin_db, status):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=status, ref_suffix=status.value[:6])
    resp = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, ctx["fee_minor"], "cash", idem=f"bad-{status.value}")
    assert resp.status_code == 409, resp.text
    assert resp.json()["error"]["code"] in {"CHECKOUT_NOT_ELIGIBLE", "INVOICE_VOID"}
    admin_db.expire_all()
    payments = admin_db.execute(select(Payment).where(Payment.invoice_id == invoice.id)).scalars().all()
    assert payments == []


def test_void_invoice_rejected(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed, invoice_status=InvoiceStatus.void)
    resp = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, ctx["fee_minor"], "cash", idem="void-1")
    assert resp.status_code == 409, resp.text


def test_already_paid_invoice_rejects_additional_payment(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(
        admin_db, ctx, status=AppointmentStatus.completed, paid_minor=ctx["fee_minor"], ref_suffix="paid1"
    )
    resp = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, 1, "cash", idem="paid-extra")
    assert resp.status_code == 409, resp.text
    assert resp.json()["error"]["code"] == "AMOUNT_EXCEEDS_BALANCE"


def test_receipt_retrieval_for_authorized_staff(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed, ref_suffix="rcpt1")
    pay = _post_payment(identity["client"], identity["base"], identity["headers"], invoice.id, ctx["fee_minor"], "card", "txn-1", idem="rcpt-1")
    assert pay.status_code == 200, pay.text
    payment_id = pay.json()["payments"][0]["id"]
    rec = identity["client"].get(f"{identity['base']}/payments/{payment_id}/receipt", headers=identity["headers"])
    assert rec.status_code == 200, rec.text
    body = rec.json()
    assert body["receipt_number"] == pay.json()["payments"][0]["receipt_number"]
    assert body["invoice_number"] == pay.json()["invoice_number"]
    assert body["payment_amount_minor"] == ctx["fee_minor"]
    assert body["payment_method"] == "card"
    assert body["payment_reference"] == "txn-1"
    assert body["total_invoice_amount_minor"] == ctx["fee_minor"]
    assert body["remaining_balance_minor"] == 0
    assert body["clinic_name"]
    assert body["patient_name"]
    assert body["appointment_reference"] == appt.reference


def test_cross_clinic_invoice_payment_receipt_isolated(admin_db):
    ctx_a = _seed_context(admin_db, "sunrise")
    ctx_b = _seed_context(admin_db, "lakeside")
    appt_b, invoice_b = _make_appointment(admin_db, ctx_b, status=AppointmentStatus.completed, ref_suffix="lake1")
    ident_a = _client_login("reception@sunrise.demo")
    ident_b = _client_login("reception@lakeside.demo")
    try:
        base_a = clinic_base(ident_a, "sunrise")
        base_b = clinic_base(ident_b, "lakeside")
        paid = _post_payment(ident_b["client"], base_b, ident_b["headers"], invoice_b.id, ctx_b["fee_minor"], "cash", idem="lake-pay")
        assert paid.status_code == 200, paid.text
        payment_id = paid.json()["payments"][0]["id"]

        r_inv = ident_a["client"].get(f"{base_a}/invoices/{invoice_b.id}", headers=ident_a["headers"])
        assert r_inv.status_code == 404
        r_pay = _post_payment(ident_a["client"], base_a, ident_a["headers"], invoice_b.id, ctx_b["fee_minor"], "cash", idem="x-cross")
        assert r_pay.status_code == 404
        r_rcpt = ident_a["client"].get(f"{base_a}/payments/{payment_id}/receipt", headers=ident_a["headers"])
        assert r_rcpt.status_code == 404
    finally:
        _close_identity(ident_a)
        _close_identity(ident_b)


def test_patient_and_doctor_role_restrictions_for_payment_actions(reception_ctx, admin_db):
    _, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed, ref_suffix="role1")
    patient_ident = _client_login("patient@sunrise.demo")
    doctor_ident = _client_login("dr.rao@sunrise.demo")
    try:
        base_p = clinic_base(patient_ident, "sunrise")
        base_d = clinic_base(doctor_ident, "sunrise")
        p_resp = _post_payment(patient_ident["client"], base_p, patient_ident["headers"], invoice.id, ctx["fee_minor"], "cash", idem="p1")
        d_resp = _post_payment(doctor_ident["client"], base_d, doctor_ident["headers"], invoice.id, ctx["fee_minor"], "cash", idem="d1")
        assert p_resp.status_code == 403
        assert d_resp.status_code == 403
        admin_db.expire_all()
        payments = admin_db.execute(select(Payment).where(Payment.invoice_id == invoice.id)).scalars().all()
        assert payments == []
    finally:
        _close_identity(patient_ident)
        _close_identity(doctor_ident)


def test_idempotency_key_conflict_on_different_payload(reception_ctx, admin_db):
    identity, ctx = reception_ctx
    appt, invoice = _make_appointment(admin_db, ctx, status=AppointmentStatus.completed, ref_suffix="conf1")
    h = dict(identity["headers"])
    h["Idempotency-Key"] = "conflict-key"
    r1 = identity["client"].post(f"{identity['base']}/invoices/{invoice.id}/payments", headers=h, json={"amount_minor": ctx["fee_minor"], "method": "cash"})
    assert r1.status_code == 200, r1.text
    r2 = identity["client"].post(f"{identity['base']}/invoices/{invoice.id}/payments", headers=h, json={"amount_minor": ctx["fee_minor"], "method": "upi"})
    assert r2.status_code == 409, r2.text
    assert r2.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"
