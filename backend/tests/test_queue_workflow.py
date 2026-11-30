"""Receptionist check-in and doctor live queue workflow tests.

Covers: check-in -> token -> call -> start -> complete, plus authorization and
concurrency guarantees against the real disposable database.
"""
import threading
import uuid
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from tests.conftest import clinic_base, login


def _slot_context(client, owner, *, offset_days: int = 60, doctor_id: str | None = None) -> dict:
    base = clinic_base(owner, "sunrise")
    clinic_id = next(c["clinic_id"] for c in owner["clinics"] if c["clinic_slug"] == "sunrise")
    services = client.get(f"{base}/services", headers=owner["headers"]).json()
    doctors = client.get(f"{base}/doctors", headers=owner["headers"]).json()
    patients = client.get(f"{base}/patients", headers=owner["headers"]).json()["items"]
    assert services and doctors and patients
    doctor = next((item for item in doctors if item["id"] == doctor_id), doctors[0])
    service_id = doctor["service_ids"][0]
    start = date.today() + timedelta(days=offset_days)
    availability = client.get(
        f"{base}/availability",
        headers=owner["headers"],
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=1)).isoformat(),
        },
    )
    assert availability.status_code == 200, availability.text
    slots = availability.json()["slots"]
    assert slots
    return {
        "base": base,
        "clinic_id": clinic_id,
        "headers": owner["headers"],
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "patients": patients,
        "slot": slots[0],
    }


def _book_confirmed(client, ctx, *, key: str, patient_index: int = 0):
    return client.post(
        f"{ctx['base']}/appointments",
        headers=ctx["headers"],
        json={
            "doctor_id": ctx["doctor_id"],
            "service_id": ctx["service_id"],
            "start_at": ctx["slot"]["start_at"],
            "patient_id": ctx["patients"][patient_index]["id"],
            "idempotency_key": key,
        },
    )


def _queue_entry_id(db, clinic_id: str, appointment_id: str):
    return str(
        db.execute(
            text("SELECT id FROM queue_entries WHERE clinic_id = :cid AND appointment_id = :aid"),
            {"cid": clinic_id, "aid": appointment_id},
        ).scalar_one()
    )


def _check_in(client, ctx, appointment_id: str):
    return client.post(
        f"{ctx['base']}/appointments/{appointment_id}/status/check_in",
        headers=ctx["headers"],
        json={},
    )


def test_receptionist_check_in_creates_token_and_queue_entry(client, owner, admin_db):
    ctx = _slot_context(client, owner)
    booking = _book_confirmed(client, ctx, key=f"checkin-{uuid.uuid4()}")
    assert booking.status_code == 201, booking.text
    appointment_id = booking.json()["id"]
    patient_name = booking.json()["patient"]["full_name"]

    with TestClient(app) as reception_client:
        reception = login(reception_client, "reception@sunrise.demo")
        check_in = reception_client.post(
            f"{ctx['base']}/appointments/{appointment_id}/status/check_in",
            headers=reception["headers"],
            json={},
        )
        assert check_in.status_code == 200, check_in.text
        checked_in = check_in.json()
        assert checked_in["status"] == "checked_in"

    entry_id = _queue_entry_id(admin_db, str(ctx["clinic_id"]), str(appointment_id))
    queue_day = str(ctx["slot"]["start_at"])[:10]
    queue = client.get(f"{ctx['base']}/queue", headers=owner["headers"], params={"day": queue_day})
    assert queue.status_code == 200, queue.text
    entry = next((item for item in queue.json()["items"] if item["appointment_id"] == appointment_id), None)
    assert entry is not None, "checked-in appointment must appear in the queue"
    assert entry["status"] == "waiting"
    assert entry["queue_number"] >= 1
    assert entry["patient"]["full_name"] == patient_name


def test_duplicate_check_in_is_rejected(client, owner, admin_db):
    ctx = _slot_context(client, owner)
    booking = _book_confirmed(client, ctx, key=f"dup-{uuid.uuid4()}")
    assert booking.status_code == 201, booking.text
    appointment_id = booking.json()["id"]
    first = _check_in(client, ctx, appointment_id)
    assert first.status_code == 200, first.text
    second = _check_in(client, ctx, appointment_id)
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def _book_slot(client, ctx, *, key: str, slot: dict, patient_index: int = 0):
    return client.post(
        f"{ctx['base']}/appointments",
        headers=ctx["headers"],
        json={
            "doctor_id": ctx["doctor_id"],
            "service_id": ctx["service_id"],
            "start_at": slot["start_at"],
            "patient_id": ctx["patients"][patient_index]["id"],
            "idempotency_key": key,
        },
    )


def test_concurrent_check_ins_assign_unique_tokens(client, owner, admin_db):
    ctx = _slot_context(client, owner, offset_days=30)
    queue_day = str(ctx["slot"]["start_at"])[:10]
    availability = client.get(
        f"{ctx['base']}/availability",
        headers=ctx["headers"],
        params={
            "doctor_id": ctx["doctor_id"],
            "service_id": ctx["service_id"],
            "from_date": queue_day,
            "to_date": queue_day,
        },
    )
    assert availability.status_code == 200, availability.text
    slots = availability.json()["slots"]
    assert len(slots) >= 2, f"expected at least two free slots, got {len(slots)}"
    slot_first = slots[0]
    slot_second = next(
        slot
        for slot in slots
        if datetime.fromisoformat(slot["start_at"]) - datetime.fromisoformat(slot_first["start_at"]) >= timedelta(minutes=60)
    )

    first_booking = _book_slot(client, ctx, key=f"conc1-{uuid.uuid4()}", slot=slot_first, patient_index=0)
    second_booking = _book_slot(client, ctx, key=f"conc2-{uuid.uuid4()}", slot=slot_second, patient_index=1)
    assert first_booking.status_code == 201, first_booking.text
    assert second_booking.status_code == 201, second_booking.text
    first_id = first_booking.json()["id"]
    second_id = second_booking.json()["id"]

    barrier = threading.Barrier(2)
    results: list = []

    def submit(appointment_id: str) -> None:
        with TestClient(app) as local_client:
            local_client.cookies.set("cf_ctx", owner["cf_ctx"])
            barrier.wait(timeout=10)
            results.append(
                local_client.post(
                    f"{ctx['base']}/appointments/{appointment_id}/status/check_in",
                    headers=ctx["headers"],
                    json={},
                )
            )

    threads = [
        threading.Thread(target=submit, args=(first_id,)),
        threading.Thread(target=submit, args=(second_id,)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert all(not thread.is_alive() for thread in threads)
    assert len(results) == 2
    assert all(result.status_code == 200 for result in results), [r.text for r in results]

    entries = admin_db.execute(
        text(
            """
            SELECT queue_number, status FROM queue_entries
            WHERE clinic_id = :cid AND appointment_id IN (:a, :b)
            ORDER BY queue_number
            """
        ),
        {"cid": str(ctx["clinic_id"]), "a": first_id, "b": second_id},
    ).fetchall()
    assert len(entries) == 2
    assert entries[0][0] != entries[1][0], "queue numbers must not collide"


def test_doctor_queue_lifecycle_calls_start_and_complete(client, owner, admin_db):
    with TestClient(app) as doctor_client:
        doctor_identity = login(doctor_client, "dr.rao@sunrise.demo")
        ctx = _slot_context(doctor_client, doctor_identity, doctor_id=doctor_identity["clinics"][0]["doctor_id"])
        booking = _book_confirmed(doctor_client, ctx, key=f"queue-{uuid.uuid4()}")
        assert booking.status_code == 201, booking.text
        appointment_id = booking.json()["id"]

        with TestClient(app) as reception_client:
            reception = login(reception_client, "reception@sunrise.demo")
            check_in = reception_client.post(
                f"{ctx['base']}/appointments/{appointment_id}/status/check_in",
                headers=reception["headers"],
                json={},
            )
            assert check_in.status_code == 200, check_in.text
            entry_id = _queue_entry_id(admin_db, str(ctx["clinic_id"]), str(appointment_id))

        queue = doctor_client.get(f"{ctx['base']}/queue", headers=doctor_identity["headers"], params={"day": str(ctx["slot"]["start_at"])[:10]})
        assert queue.status_code == 200, queue.text
        entry = next((item for item in queue.json()["items"] if item["appointment_id"] == appointment_id), None)
        assert entry is not None

        called = doctor_client.post(f"{ctx['base']}/queue/{entry_id}/call", headers=doctor_identity["headers"])
        assert called.status_code == 200, called.text
        assert called.json()["status"] == "called"

        started = doctor_client.post(f"{ctx['base']}/queue/{entry_id}/start", headers=doctor_identity["headers"])
        assert started.status_code == 200, started.text
        assert started.json()["status"] == "in_progress"

        completed = doctor_client.post(f"{ctx['base']}/queue/{entry_id}/done", headers=doctor_identity["headers"])
        assert completed.status_code == 200, completed.text
        assert completed.json()["status"] == "done"


def test_invalid_queue_transition_rejected(client, owner, admin_db):
    with TestClient(app) as doctor_client:
        doctor_identity = login(doctor_client, "dr.rao@sunrise.demo")
        ctx = _slot_context(doctor_client, doctor_identity, doctor_id=doctor_identity["clinics"][0]["doctor_id"])
        booking = _book_confirmed(doctor_client, ctx, key=f"invalid-{uuid.uuid4()}")
        assert booking.status_code == 201, booking.text
        appointment_id = booking.json()["id"]
        with TestClient(app) as reception_client:
            reception = login(reception_client, "reception@sunrise.demo")
            check_in = reception_client.post(
                f"{ctx['base']}/appointments/{appointment_id}/status/check_in",
                headers=reception["headers"],
                json={},
            )
            assert check_in.status_code == 200, check_in.text
            entry_id = _queue_entry_id(admin_db, str(ctx["clinic_id"]), str(appointment_id))
        done = doctor_client.post(f"{ctx['base']}/queue/{entry_id}/done", headers=doctor_identity["headers"])
        assert done.status_code == 409, done.text
        assert done.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_patient_cannot_access_queue(client, patient):
    base = clinic_base(patient, "sunrise")
    response = client.get(f"{base}/queue", headers=patient["headers"])
    assert response.status_code == 403, response.text


def test_cross_clinic_doctor_queue_isolation(client, doctor, lakeside_owner):
    sunrise_id = next(c["clinic_id"] for c in doctor["clinics"] if c["clinic_slug"] == "sunrise")
    response = client.get(
        f"/api/v1/clinics/{sunrise_id}/queue",
        headers=lakeside_owner["headers"],
    )
    assert response.status_code == 404, response.text
    assert response.json() == {
        "error": {
            "code": "NOT_FOUND",
            "message": "The requested resource was not found.",
            "details": {},
        }
    }
