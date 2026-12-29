import uuid
from datetime import date, timedelta

from sqlalchemy import text

from tests.conftest import clinic_base

MINIMAL_BOOKING_FIELDS = {
    "reference",
    "status",
    "start_at",
    "end_at",
    "timezone",
    "fee_minor",
    "currency",
    "doctor_name",
    "service_name",
    "clinic_name",
}


def _catalog(client, base, headers):
    services = client.get(f"{base}/services", headers=headers).json()
    doctors = client.get(f"{base}/doctors", headers=headers).json()
    patients = client.get(f"{base}/patients", headers=headers).json()["items"]
    return services, doctors, patients


def _slot(client, base, headers, *, offset_days: int, doctor_index: int = 0):
    services, doctors, patients = _catalog(client, base, headers)
    doctor = doctors[doctor_index]
    service_id = doctor["service_ids"][0]
    assert service_id in {service["id"] for service in services}
    start = date.today() + timedelta(days=offset_days)
    response = client.get(
        f"{base}/availability",
        headers=headers,
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=3)).isoformat(),
        },
    )
    assert response.status_code == 200, response.text
    slots = response.json()["slots"]
    assert slots, "expected availability for the selected range"
    return {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "patient_id": patients[0]["id"],
        "slots": slots,
    }


def _book(client, base, headers, context, slot_index=0, key="test-booking"):
    slot = context["slots"][slot_index]
    return client.post(
        f"{base}/appointments",
        headers=headers,
        json={
            "doctor_id": context["doctor_id"],
            "service_id": context["service_id"],
            "start_at": slot["start_at"],
            "patient_id": context["patient_id"],
            "idempotency_key": key,
        },
    )


def test_health_and_public_catalog(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"

    clinics = client.get("/api/v1/public/clinics")
    assert clinics.status_code == 200
    slugs = {item["slug"] for item in clinics.json()}
    assert {"sunrise", "lakeside"} <= slugs

    detail = client.get("/api/v1/public/clinics/sunrise")
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["currency"] == "INR"
    assert payload["doctors"]
    assert payload["services"]
    assert client.get("/api/v1/public/clinics/missing").status_code == 404


def test_booking_payment_and_refund_flow(client, owner):
    headers, base = owner["headers"], clinic_base(owner)
    context = _slot(client, base, headers, offset_days=20)

    created = _book(client, base, headers, context, key="flow-create")
    assert created.status_code == 201, created.text
    appointment = created.json()
    assert appointment["status"] == "confirmed"
    assert appointment["invoice"]["status"] == "unpaid"
    assert appointment["queue"] is None

    replay = _book(client, base, headers, context, key="flow-create")
    assert replay.status_code == 201
    assert replay.json()["id"] == appointment["id"]

    conflict = _book(client, base, headers, context, key="flow-create-different")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "SLOT_UNAVAILABLE"

    detail = client.get(f"{base}/appointments/{appointment['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["history"]

    # Checkout requires a completed appointment (Milestone 3 contract). Drive the
    # visit through the existing authorized status workflow rather than forcing
    # a status directly in the database.
    for action, expected in (
        ("check_in", "checked_in"),
        ("start", "in_progress"),
        ("complete", "completed"),
    ):
        transition = client.post(
            f"{base}/appointments/{appointment['id']}/status/{action}",
            headers=headers,
            json={},
        )
        assert transition.status_code == 200, transition.text
        assert transition.json()["status"] == expected

    invoice_id = appointment["invoice"]["id"]
    invoice = client.get(f"{base}/invoices/{invoice_id}", headers=headers).json()
    assert invoice["balance_minor"] == invoice["total_minor"]
    half = max(invoice["total_minor"] // 2, 1)

    paid = client.post(
        f"{base}/invoices/{invoice_id}/payments",
        headers=headers,
        json={"amount_minor": half, "method": "card", "reference": "PYTEST-1"},
    )
    assert paid.status_code == 200, paid.text
    paid_payload = paid.json()
    assert paid_payload["status"] == "partial"
    assert paid_payload["paid_minor"] == half
    payment_id = paid_payload["payments"][0]["id"]

    refunded = client.post(
        f"{base}/payments/{payment_id}/refunds",
        headers=headers,
        json={"amount_minor": half, "reason": "pytest refund"},
    )
    assert refunded.status_code == 200, refunded.text
    refunded_payload = refunded.json()
    assert refunded_payload["status"] == "partially_refunded"
    assert refunded_payload["paid_minor"] == 0
    assert refunded_payload["balance_minor"] == invoice["total_minor"]

    search = client.get(f"{base}/payments?search=PYTEST-1", headers=headers)
    assert search.status_code == 200
    assert search.json()["total"] >= 1

    again = client.post(
        f"{base}/payments/{payment_id}/refunds",
        headers=headers,
        json={"amount_minor": half},
    )
    assert again.status_code == 409

    final = client.post(
        f"{base}/invoices/{invoice_id}/payments",
        headers=headers,
        json={"amount_minor": invoice["total_minor"], "method": "cash"},
    )
    assert final.status_code == 200
    assert final.json()["status"] == "paid"
    assert final.json()["balance_minor"] == 0


def test_queue_flow(client, reception):
    headers, base = reception["headers"], clinic_base(reception)
    context = _slot(client, base, headers, offset_days=21)
    created = _book(client, base, headers, context, key="queue-create")
    assert created.status_code == 201, created.text
    appointment = created.json()

    checked_in = client.post(
        f"{base}/appointments/{appointment['id']}/status/check_in",
        headers=headers,
        json={},
    )
    assert checked_in.status_code == 200, checked_in.text
    assert checked_in.json()["status"] == "checked_in"

    day = context["slots"][0]["start_at"][:10]
    queue = client.get(f"{base}/queue", headers=headers, params={"day": day})
    assert queue.status_code == 200
    entry = next(
        item for item in queue.json()["items"] if item["appointment_id"] == appointment["id"]
    )
    assert entry["status"] == "waiting"

    called = client.post(f"{base}/queue/{entry['id']}/call", headers=headers)
    assert called.status_code == 200
    assert called.json()["status"] == "called"

    started = client.post(f"{base}/queue/{entry['id']}/start", headers=headers)
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    done = client.post(f"{base}/queue/{entry['id']}/done", headers=headers)
    assert done.status_code == 200
    assert done.json()["status"] == "done"

    detail = client.get(f"{base}/appointments/{appointment['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["status"] == "completed"

    again = client.post(f"{base}/queue/{entry['id']}/start", headers=headers)
    assert again.status_code == 409


def test_reschedule_and_cancel(client, owner):
    headers, base = owner["headers"], clinic_base(owner)
    context = _slot(client, base, headers, offset_days=22)
    created = _book(client, base, headers, context, key="reschedule-create")
    assert created.status_code == 201, created.text
    appointment = created.json()

    rescheduled = client.post(
        f"{base}/appointments/{appointment['id']}/reschedule",
        headers=headers,
        json={"start_at": context["slots"][1]["start_at"]},
    )
    assert rescheduled.status_code == 200, rescheduled.text
    assert rescheduled.json()["rescheduled_count"] == 1

    cancelled = client.post(
        f"{base}/appointments/{appointment['id']}/cancel",
        headers=headers,
        json={"reason": "pytest cancellation"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"

    invoice = client.get(f"{base}/invoices/{appointment['invoice']['id']}", headers=headers).json()
    assert invoice["status"] == "void"

    invalid = client.post(
        f"{base}/appointments/{appointment['id']}/cancel",
        headers=headers,
        json={},
    )
    assert invalid.status_code == 409


def test_walk_in_is_queued(client, reception):
    headers, base = reception["headers"], clinic_base(reception)
    _, doctors, patients = _catalog(client, base, headers)
    doctor = doctors[1]
    response = client.post(
        f"{base}/appointments/walk-in",
        headers=headers,
        json={
            "doctor_id": doctor["id"],
            "service_id": doctor["service_ids"][0],
            "patient_id": patients[1]["id"],
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["source"] == "walk_in"
    assert payload["status"] == "checked_in"
    assert payload["queue"]["status"] == "waiting"


def test_public_booking(client, admin_db):
    clinic = client.get("/api/v1/public/clinics/sunrise").json()
    doctor = clinic["doctors"][0]
    service_id = doctor["service_ids"][0]
    start = date.today() + timedelta(days=24)
    availability = client.get(
        "/api/v1/public/clinics/sunrise/availability",
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=4)).isoformat(),
        },
    )
    assert availability.status_code == 200, availability.text
    slots = availability.json()["slots"]
    assert slots
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slots[0]["start_at"],
        "patient_name": "Public Booking Tester",
        "phone": "+919700001234",
        "email": "public.tester@example.com",
        "idempotency_key": "public-pytest",
    }
    booked = client.post("/api/v1/public/clinics/sunrise/book", json=payload)
    assert booked.status_code == 201, booked.text
    body = booked.json()
    assert set(body) == MINIMAL_BOOKING_FIELDS
    assert body["doctor_name"] == doctor["display_name"]
    persisted = admin_db.execute(
        text(
            """
            SELECT a.id, a.source, p.full_name, p.phone, p.email
            FROM appointments a
            JOIN patients p ON p.id = a.patient_id AND p.clinic_id = a.clinic_id
            WHERE a.clinic_id = :clinic_id AND a.reference = :reference
            """
        ),
        {"clinic_id": clinic["id"], "reference": body["reference"]},
    ).mappings().one()
    assert persisted["source"] == "online"
    assert persisted["full_name"] == "Public Booking Tester"
    assert persisted["phone"] == payload["phone"]
    assert persisted["email"] == payload["email"]

    replay = client.post("/api/v1/public/clinics/sunrise/book", json=payload)
    assert replay.status_code == 201
    assert set(replay.json()) == MINIMAL_BOOKING_FIELDS
    assert replay.json() == body
    assert replay.json()["reference"] == body["reference"]
    replay_ids = admin_db.execute(
        text(
            "SELECT id FROM appointments WHERE clinic_id = :clinic_id AND reference = :reference"
        ),
        {"clinic_id": clinic["id"], "reference": replay.json()["reference"]},
    ).scalars().all()
    assert len(replay_ids) == 1
    assert replay_ids[0] == persisted["id"]


def test_roles_and_tenant_isolation(client, owner, reception, doctor, patient, lakeside_owner):
    owner_headers = owner["headers"]
    base = clinic_base(owner)
    patient_base = clinic_base(patient)

    patient_appointments = client.get(f"{patient_base}/appointments", headers=patient["headers"], cookies={"cf_ctx": patient["cf_ctx"]})
    assert patient_appointments.status_code == 200
    items = patient_appointments.json()["items"]
    assert items
    assert all(item["patient"]["id"] == patient["clinics"][0]["patient_id"] for item in items)
    invoice_id = next(item["invoice"]["id"] for item in items if item["invoice"])

    forbidden_payment = client.post(
        f"{patient_base}/invoices/{invoice_id}/payments",
        headers=patient["headers"],
        cookies={"cf_ctx": patient["cf_ctx"]},
        json={"amount_minor": 100, "method": "cash"},
    )
    assert forbidden_payment.status_code == 403

    doctor_payments = client.get(f"{clinic_base(doctor)}/payments", headers=doctor["headers"], cookies={"cf_ctx": doctor["cf_ctx"]})
    assert doctor_payments.status_code == 403

    settings_update = client.put(
        f"{clinic_base(reception)}/settings",
        headers=reception["headers"],
        cookies={"cf_ctx": reception["cf_ctx"]},
        json={"slot_granularity_minutes": 30},
    )
    assert settings_update.status_code == 403

    other_tenant = client.get(clinic_base(lakeside_owner, "lakeside"), headers=owner_headers, cookies={"cf_ctx": owner["cf_ctx"]})
    assert other_tenant.status_code == 404
    assert other_tenant.json() == {"error": {"code": "NOT_FOUND", "message": "The requested resource was not found.", "details": {}}}

    no_token = client.get(f"{base}/appointments")
    assert no_token.status_code == 401


def test_platform_console_and_suspension(client, platform_admin, lakeside_owner):
    headers = platform_admin["headers"]
    clinics = client.get("/api/v1/platform/clinics", headers=headers, cookies={"cf_ctx": platform_admin["cf_ctx"]})
    assert clinics.status_code == 200
    assert len(clinics.json()) == 2
    stats = client.get("/api/v1/platform/stats", headers=headers, cookies={"cf_ctx": platform_admin["cf_ctx"]})
    assert stats.status_code == 200
    assert stats.json()["clinics_total"] == 2

    lakeside = next(item for item in clinics.json() if item["slug"] == "lakeside")
    platform_clinic_access = client.get(clinic_base(lakeside_owner, "lakeside"), headers=headers, cookies={"cf_ctx": platform_admin["cf_ctx"]})
    assert platform_clinic_access.status_code == 404
    assert platform_clinic_access.json() == {"error": {"code": "NOT_FOUND", "message": "The requested resource was not found.", "details": {}}}

    try:
        suspended = client.patch(
            f"/api/v1/platform/clinics/{lakeside['id']}/status",
            headers=headers,
            cookies={"cf_ctx": platform_admin["cf_ctx"]},
            json={"status": "suspended", "reason": "pytest suspension"},
        )
        assert suspended.status_code == 200
        assert suspended.json()["status"] == "suspended"
        blocked = client.get(
            clinic_base(lakeside_owner, "lakeside"), headers=lakeside_owner["headers"],
            cookies={"cf_ctx": lakeside_owner["cf_ctx"]},
        )
        assert blocked.status_code == 404
        assert blocked.json() == {"error": {"code": "NOT_FOUND", "message": "The requested resource was not found.", "details": {}}}
    finally:
        restored = client.patch(
            f"/api/v1/platform/clinics/{lakeside['id']}/status",
            headers=headers,
            cookies={"cf_ctx": platform_admin["cf_ctx"]},
            json={"status": "active"},
        )
        assert restored.status_code == 200
        assert restored.json()["status"] == "active"

    assert (
        client.get(
            clinic_base(lakeside_owner, "lakeside"), headers=lakeside_owner["headers"],
            cookies={"cf_ctx": lakeside_owner["cf_ctx"]},
        ).status_code
        == 200
    )


def test_auth_refresh_and_logout(client, owner):
    refreshed = client.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"})
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["access_token"]
    assert refreshed.json()["user"]["email"] == "owner@sunrise.demo"

    bad_origin = client.post("/api/v1/auth/refresh", headers={"Origin": "https://attacker.example"})
    assert bad_origin.status_code == 403

    logged_out = client.post("/api/v1/auth/logout", headers={"Origin": "http://localhost:5173"})
    assert logged_out.status_code == 200
    missing = client.post("/api/v1/auth/refresh", headers={"Origin": "http://localhost:5173"})
    assert missing.status_code == 401

    assert client.get("/api/v1/auth/me", headers=owner["headers"]).status_code == 401


def test_reports_and_dashboard(client, owner):
    headers, base = owner["headers"], clinic_base(owner)
    overview = client.get(f"{base}/reports/overview", headers=headers)
    assert overview.status_code == 200
    payload = overview.json()
    assert payload["appointments_today"] >= 1
    assert payload["currency"] == "INR"
    assert payload["active_doctors"] >= 1

    for report in ("appointments", "revenue", "utilization"):
        response = client.get(f"{base}/reports/{report}", headers=headers)
        assert response.status_code == 200, response.text

    settings = client.get(f"{base}/settings", headers=headers)
    assert settings.status_code == 200
    assert settings.json()["slot_granularity_minutes"] == 15

    branches = client.get(f"{base}/branches", headers=headers)
    assert branches.status_code == 200
    assert len(branches.json()) >= 2


def test_patient_create_with_gender(client, reception, admin_db):
    headers, base = reception["headers"], clinic_base(reception)
    suffix = uuid.uuid4().hex[:10]
    payload = {
        "full_name": f"Gender Create Patient {suffix}",
        "phone": f"+9196{uuid.uuid4().int % 10**8:08d}",
        "email": f"gender-create-{suffix}@example.com",
        "gender": "female",
    }
    created = client.post(f"{base}/patients", headers=headers, json=payload)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["gender"] == "female"
    assert body["full_name"] == payload["full_name"]
    assert body["phone"] == payload["phone"]

    persisted = admin_db.execute(
        text("SELECT gender FROM patients WHERE id = :patient_id"),
        {"patient_id": body["id"]},
    ).scalar_one()
    assert str(persisted) == "female"

    fetched = client.get(f"{base}/patients/{body['id']}", headers=headers)
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["gender"] == "female"


def test_patient_update_with_gender(client, reception):
    headers, base = reception["headers"], clinic_base(reception)
    suffix = uuid.uuid4().hex[:10]
    created = client.post(
        f"{base}/patients",
        headers=headers,
        json={
            "full_name": f"Gender Update Patient {suffix}",
            "phone": f"+9195{uuid.uuid4().int % 10**8:08d}",
        },
    )
    assert created.status_code == 201, created.text
    patient_id = created.json()["id"]
    assert created.json()["gender"] is None

    for gender in ("other", "male"):
        updated = client.patch(
            f"{base}/patients/{patient_id}",
            headers=headers,
            json={"gender": gender},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["gender"] == gender

    fetched = client.get(f"{base}/patients/{patient_id}", headers=headers)
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["gender"] == "male"
