"""Phase 1 — additive v2 public booking confirmation contract.

Verifies that the minimal response replaces PII/invoice/queue exposure for the
public booking contract (shared by v1 and v2) while the shared booking engine
remains unchanged. These tests require the disposable DB on 127.0.0.1:55432.
"""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.services.booking import _booking_idempotency_key
from tests.conftest import clinic_base, login

MINIMAL_FIELDS = {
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


def _slot(client, slug="sunrise"):
    clinic = client.get(f"/api/v1/public/clinics/{slug}").json()
    doctor = clinic["doctors"][0]
    service_id = doctor["service_ids"][0]
    start = date.today() + timedelta(days=60)
    availability = client.get(
        f"/api/v1/public/clinics/{slug}/availability",
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=6)).isoformat(),
        },
    )
    assert availability.status_code == 200, availability.text
    assert availability.json()["slots"], "no slots available for test"
    return clinic, doctor, service_id, availability.json()["slots"][0]


def _payload(doctor, service_id, slot, *, key=None):
    return {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slot["start_at"],
        "patient_name": "V2 Confirmation Patient",
        "phone": f"+9197{uuid.uuid4().int % 10**8:08d}",
        "email": f"v2-{uuid.uuid4()}@example.com",
        "idempotency_key": key or f"v2-{uuid.uuid4()}",
    }


def test_v2_booking_returns_minimal_confirmation_only(client):
    clinic, doctor, service_id, slot = _slot(client)
    payload = _payload(doctor, service_id, slot)
    response = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == MINIMAL_FIELDS
    assert body["reference"].startswith("APT-")
    assert body["status"] == "confirmed"
    assert body["doctor_name"] == doctor["display_name"]
    assert body["service_name"] == next(
        s["name"] for s in clinic["services"] if s["id"] == service_id
    )
    assert body["clinic_name"] == clinic["name"]
    assert body["timezone"] == clinic["timezone"]
    assert body["start_at"] == slot["start_at"]
    assert body["currency"] == clinic["currency"]
    assert body["fee_minor"] > 0
    # No PII, ids, invoice or queue objects.
    for forbidden in (
        "id", "clinic_id", "patient", "patient_id", "phone", "email", "date_of_birth",
        "doctor", "service", "branch", "invoice", "queue", "source", "rescheduled_count",
    ):
        assert forbidden not in body


def test_v2_booking_persists_same_booking_as_legacy_contract(client, admin_db):
    clinic, doctor, service_id, slot = _slot(client)
    key = f"v2-compat-{uuid.uuid4()}"
    payload = _payload(doctor, service_id, slot, key=key)
    v2 = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert v2.status_code == 201, v2.text
    # v1 with the same key replays the same persisted booking and returns the
    # same minimal confirmation contract as v2.
    v1 = client.post("/api/v1/public/clinics/sunrise/book", json=payload)
    assert v1.status_code == 201, v1.text
    legacy = v1.json()
    assert legacy["reference"] == v2.json()["reference"]
    assert set(legacy) == MINIMAL_FIELDS
    assert legacy == v2.json()
    persisted = admin_db.execute(
        text(
            """
            SELECT a.id, a.clinic_id, a.patient_id, p.full_name, i.id AS invoice_id
            FROM appointments a
            JOIN patients p ON p.id = a.patient_id AND p.clinic_id = a.clinic_id
            LEFT JOIN invoices i ON i.appointment_id = a.id AND i.clinic_id = a.clinic_id
            WHERE a.clinic_id = :clinic_id AND a.reference = :reference
            """
        ),
        {"clinic_id": clinic["id"], "reference": legacy["reference"]},
    ).mappings().one()
    assert persisted["id"] and str(persisted["clinic_id"]) == clinic["id"]
    assert persisted["patient_id"] and persisted["full_name"] == payload["patient_name"]
    assert persisted["invoice_id"]
    assert "patient" not in v2.json()
    assert "patient" not in legacy and "invoice" not in legacy


def test_v2_booking_replay_keeps_same_reference(client):
    clinic, doctor, service_id, slot = _slot(client)
    payload = _payload(doctor, service_id, slot)
    first = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    replay = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert first.status_code == replay.status_code == 201
    assert first.json()["reference"] == replay.json()["reference"]


def test_v2_idempotency_mismatch_preserved(client):
    clinic, doctor, service_id, slot = _slot(client)
    key = f"v2-mismatch-{uuid.uuid4()}"
    first = client.post(
        "/api/v2/public/clinics/sunrise/book", json=_payload(doctor, service_id, slot, key=key)
    )
    assert first.status_code == 201, first.text
    changed = _payload(doctor, service_id, slot, key=key)
    changed["patient_name"] = "Different Patient"
    second = client.post("/api/v2/public/clinics/sunrise/book", json=changed)
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"


def test_v2_booking_visible_to_receptionist(client):
    clinic, doctor, service_id, slot = _slot(client)
    payload = _payload(doctor, service_id, slot)
    booking = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert booking.status_code == 201, booking.text
    reference = booking.json()["reference"]
    reception = login(client, "reception@sunrise.demo")
    listed = client.get(
        f"{clinic_base(reception)}/appointments",
        headers=reception["headers"],
        params={"search": reference},
    )
    assert listed.status_code == 200, listed.text
    assert any(item["reference"] == reference for item in listed.json()["items"])


def test_v2_invalid_clinic_and_cross_tenant_ids_rejected(client):
    clinic, doctor, service_id, slot = _slot(client)
    missing = client.post(
        "/api/v2/public/clinics/does-not-exist/book",
        json=_payload(doctor, service_id, slot),
    )
    assert missing.status_code == 404, missing.text
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    lakeside = client.get("/api/v1/public/clinics/lakeside").json()
    other_doctor = lakeside["doctors"][0]["id"]
    payload = _payload(doctor, service_id, slot)
    payload["doctor_id"] = other_doctor
    denied = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert denied.status_code in (403, 404, 409, 422), denied.text


def _stored_appointment_id(db, *, clinic_id: str, idempotency_key: str) -> str:
    """Resolve the persisted appointment id from the booking idempotency row."""
    rows = (
        db.execute(
            text(
                "SELECT response_json FROM idempotency_keys "
                "WHERE scope = :scope AND key = :key"
            ),
            {"scope": f"clinic:{clinic_id}", "key": _booking_idempotency_key(idempotency_key)},
        )
        .mappings()
        .all()
    )
    assert len(rows) == 1, f"expected exactly one idempotency record, found {len(rows)}"
    response_json = rows[0]["response_json"] or {}
    return str(response_json["appointment_id"])


def _appointment_count(
    db, *, clinic_id: str, doctor_id: str, start_at: str
) -> int:
    return int(
        db.execute(
            text(
                """
                SELECT COUNT(*) FROM appointments
                WHERE clinic_id = CAST(:clinic_id AS uuid)
                  AND doctor_id = CAST(:doctor_id AS uuid)
                  AND start_at = CAST(:start_at AS timestamptz)
                """
            ),
            {"clinic_id": clinic_id, "doctor_id": doctor_id, "start_at": start_at},
        ).scalar_one()
    )


def test_v2_concurrent_same_key_bookings_create_single_appointment(client, admin_db) -> None:
    """Two genuinely overlapping v2 bookings with the same key must not duplicate.

    Both requests carry the same clinic slug, idempotency key and booking
    payload. A barrier synchronises them so they overlap at the database
    transaction/advisory-lock boundary; the loser must replay the winner instead
    of creating a second appointment or side effects.
    """
    clinic, doctor, service_id, slot = _slot(client)
    key = f"v2-conc-{uuid.uuid4()}"
    payload = _payload(doctor, service_id, slot, key=key)
    barrier = threading.Barrier(2, timeout=30)

    def _book(client: TestClient):
        barrier.wait()
        return client.post("/api/v2/public/clinics/sunrise/book", json=payload)

    first_client = TestClient(app, raise_server_exceptions=False)
    second_client = TestClient(app, raise_server_exceptions=False)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(_book, first_client), pool.submit(_book, second_client)]
            responses = [future.result(timeout=120) for future in futures]
    finally:
        first_client.close()
        second_client.close()

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201, 201], [response.status_code for response in responses]
    references = [response.json()["reference"] for response in responses]
    assert references[0] == references[1]

    appointment_id = _stored_appointment_id(
        admin_db, clinic_id=clinic["id"], idempotency_key=key
    )
    assert _appointment_count(
        admin_db, clinic_id=clinic["id"], doctor_id=doctor["id"], start_at=slot["start_at"]
    ) == 1

    persisted_status = admin_db.execute(
        text("SELECT status FROM appointments WHERE id = :appointment_id"),
        {"appointment_id": appointment_id},
    ).scalar_one()
    assert persisted_status == "confirmed"

    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM invoices WHERE appointment_id = :appointment_id"
            ),
            {"appointment_id": appointment_id},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM appointment_status_history "
                "WHERE appointment_id = :appointment_id"
            ),
            {"appointment_id": appointment_id},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM audit_logs "
                "WHERE resource_id = :resource_id AND action = 'appointment.created'"
            ),
            {"resource_id": str(appointment_id)},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM notification_outbox WHERE dedupe_key = :dedupe_key"
            ),
            {"dedupe_key": f"appointment-confirmed:{appointment_id}"},
        ).scalar_one()
        == 1
    )


def test_v2_concurrent_same_key_mismatch_is_rejected_once(client, admin_db) -> None:
    """A losing concurrent request with a changed payload gets a single 409."""
    clinic, doctor, service_id, slot = _slot(client)
    key = f"v2-concm-{uuid.uuid4()}"
    payload_a = _payload(doctor, service_id, slot, key=key)
    payload_b = _payload(doctor, service_id, slot, key=key)
    payload_b["patient_name"] = "Concurrent V2 Second Patient"
    barrier = threading.Barrier(2, timeout=30)

    def _book(client: TestClient, payload: dict):
        barrier.wait()
        return client.post("/api/v2/public/clinics/sunrise/book", json=payload)

    first_client = TestClient(app, raise_server_exceptions=False)
    second_client = TestClient(app, raise_server_exceptions=False)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(_book, first_client, payload_a),
                pool.submit(_book, second_client, payload_b),
            ]
            responses = [future.result(timeout=120) for future in futures]
    finally:
        first_client.close()
        second_client.close()

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [201, 409], [response.status_code for response in responses]
    mismatch = next(r for r in responses if r.status_code == 409)
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"

    assert _appointment_count(
        admin_db, clinic_id=clinic["id"], doctor_id=doctor["id"], start_at=slot["start_at"]
    ) == 1


def test_v2_post_commit_projection_failure_then_idempotent_retry_recovers(
    client, monkeypatch, admin_db
) -> None:
    """A post-commit projection failure must not strand the committed booking.

    The projection builder is monkeypatched to fail only during the first
    request; the booking transaction itself (and its commit) must run normally.
    The retry with the same idempotency key and payload must then replay the
    original persisted booking through the real v2 endpoint.
    """
    clinic, doctor, service_id, slot = _slot(client)
    key = f"v2-proj-{uuid.uuid4()}"
    payload = _payload(doctor, service_id, slot, key=key)

    def _fail_projection(result, resolved_clinic) -> dict:
        raise RuntimeError("TEST_ONLY_PROJECTION_FAILURE")

    monkeypatch.setattr("app.api.v2.public.public_booking_confirmation", _fail_projection)
    failing_client = TestClient(app, raise_server_exceptions=False)
    response = failing_client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    failing_client.close()

    assert response.status_code == 500, response.text
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"

    appointment_id = _stored_appointment_id(
        admin_db, clinic_id=clinic["id"], idempotency_key=key
    )
    persisted = admin_db.execute(
        text(
            "SELECT id, reference, status FROM appointments WHERE id = :appointment_id"
        ),
        {"appointment_id": appointment_id},
    ).mappings().one()
    assert persisted["status"] == "confirmed"

    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM invoices WHERE appointment_id = :appointment_id"
            ),
            {"appointment_id": appointment_id},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM appointment_status_history "
                "WHERE appointment_id = :appointment_id"
            ),
            {"appointment_id": appointment_id},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM audit_logs "
                "WHERE resource_id = :resource_id AND action = 'appointment.created'"
            ),
            {"resource_id": str(appointment_id)},
        ).scalar_one()
        == 1
    )
    assert (
        admin_db.execute(
            text(
                "SELECT COUNT(*) FROM notification_outbox WHERE dedupe_key = :dedupe_key"
            ),
            {"dedupe_key": f"appointment-confirmed:{appointment_id}"},
        ).scalar_one()
        == 1
    )

    monkeypatch.undo()
    retry = client.post("/api/v2/public/clinics/sunrise/book", json=payload)
    assert retry.status_code == 201, retry.text
    body = retry.json()
    assert set(body) == MINIMAL_FIELDS
    assert body["reference"] == persisted["reference"]
    assert body["status"] == "confirmed"

    assert _appointment_count(
        admin_db, clinic_id=clinic["id"], doctor_id=doctor["id"], start_at=slot["start_at"]
    ) == 1

    mismatch = client.post(
        "/api/v2/public/clinics/sunrise/book",
        json={
            **payload,
            "start_at": (
                datetime.fromisoformat(str(payload["start_at"]).replace("Z", "+00:00"))
                + timedelta(minutes=30)
            ).isoformat(),
        },
    )
    assert mismatch.status_code == 409, mismatch.text
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"
    assert _appointment_count(
        admin_db, clinic_id=clinic["id"], doctor_id=doctor["id"], start_at=slot["start_at"]
    ) == 1
