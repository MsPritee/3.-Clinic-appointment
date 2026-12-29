"""Booking idempotency regression tests.

Booking rows previously used ``scope = "booking:<clinic-id>"``, which the
``idempotency_scope`` RLS policy rejects because it only accepts ``user:``,
``clinic:`` and ``global`` scopes. These tests assert the application-only
replacement: a clinic-scoped row with a namespaced, bounded booking key.
"""
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.services.booking import _booking_idempotency_key
from tests.conftest import clinic_base, login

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


def _slot_context(client, identity, *, slug: str = "sunrise", offset_days: int) -> dict:
    """Return a bookable slot plus its catalog context near ``offset_days``."""
    headers = identity["headers"]
    base = clinic_base(identity, slug)
    clinic_id = next(
        clinic["clinic_id"] for clinic in identity["clinics"] if clinic["clinic_slug"] == slug
    )
    services = client.get(f"{base}/services", headers=headers).json()
    doctors = client.get(f"{base}/doctors", headers=headers).json()
    patients = client.get(f"{base}/patients", headers=headers).json()["items"]
    assert services and doctors and patients

    doctor = doctors[0]
    service_id = doctor["service_ids"][0]
    assert service_id in {service["id"] for service in services}

    # Walk forward a week so a weekend does not make the test flaky.
    for offset in range(offset_days, offset_days + 7):
        start = date.today() + timedelta(days=offset)
        response = client.get(
            f"{base}/availability",
            headers=headers,
            params={
                "doctor_id": doctor["id"],
                "service_id": service_id,
                "from_date": start.isoformat(),
                "to_date": (start + timedelta(days=1)).isoformat(),
            },
        )
        assert response.status_code == 200, response.text
        slots = response.json()["slots"]
        if slots:
            return {
                "client": client,
                "base": base,
                "clinic_id": clinic_id,
                "headers": headers,
                "doctor_id": doctor["id"],
                "service_id": service_id,
                "patients": patients,
                "slots": slots,
            }

    pytest.fail(f"no availability near {offset_days} days from today")


def _book(context: dict, *, slot_index: int, patient_index: int, key: str):
    slot = context["slots"][slot_index]
    return context["client"].post(
        f"{context['base']}/appointments",
        headers=context["headers"],
        json={
            "doctor_id": context["doctor_id"],
            "service_id": context["service_id"],
            "start_at": slot["start_at"],
            "patient_id": context["patients"][patient_index]["id"],
            "idempotency_key": key,
        },
    )


def test_authenticated_booking_replay_is_idempotent(client, owner, admin_db):
    context = _slot_context(client, owner, offset_days=27)
    # 120 characters is the schema maximum; the stored key must stay bounded.
    key = "k" * 120

    first = _book(context, slot_index=0, patient_index=0, key=key)
    assert first.status_code == 201, first.text
    appointment = first.json()

    replay = _book(context, slot_index=0, patient_index=0, key=key)
    assert replay.status_code == 201, replay.text
    assert replay.json()["id"] == appointment["id"]

    patient_id = appointment["patient"]["id"]
    count = admin_db.execute(
        text(
            """
            SELECT COUNT(*) FROM appointments
            WHERE patient_id = :patient_id
              AND start_at = CAST(:start_at AS timestamptz)
            """
        ),
        {"patient_id": patient_id, "start_at": appointment["start_at"]},
    ).scalar_one()
    assert count == 1, "replay must not create a second appointment"

    stored = admin_db.execute(
        text("SELECT scope, key FROM idempotency_keys WHERE scope = :scope"),
        {"scope": f"clinic:{context['clinic_id']}"},
    ).fetchall()
    matching = [row for row in stored if row[1] == _booking_idempotency_key(key)]
    assert len(matching) == 1
    assert matching[0][1].startswith("booking:")
    assert len(matching[0][1]) <= 120


def test_authenticated_booking_conflicting_payload_returns_409(client, owner):
    context = _slot_context(client, owner, offset_days=35)
    key = f"conflict-{uuid.uuid4()}"

    first = _book(context, slot_index=0, patient_index=0, key=key)
    assert first.status_code == 201, first.text

    conflict = _book(context, slot_index=0, patient_index=1, key=key)
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"


def test_public_booking_replay_is_idempotent(client, admin_db):
    clinic = client.get("/api/v1/public/clinics/sunrise").json()
    doctor = clinic["doctors"][0]
    service_id = doctor["service_ids"][0]
    start = date.today() + timedelta(days=43)
    availability = client.get(
        "/api/v1/public/clinics/sunrise/availability",
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=6)).isoformat(),
        },
    )
    assert availability.status_code == 200, availability.text
    slots = availability.json()["slots"]
    assert slots

    key = f"public-{uuid.uuid4()}"
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slots[0]["start_at"],
        "patient_name": "Public Idempotency Tester",
        "phone": f"+9197{uuid.uuid4().int % 10**8:08d}",
        "email": f"public-{uuid.uuid4()}@example.com",
        "idempotency_key": key,
    }

    first = client.post("/api/v1/public/clinics/sunrise/book", json=payload)
    assert first.status_code == 201, first.text
    replay = client.post("/api/v1/public/clinics/sunrise/book", json=payload)
    assert replay.status_code == 201, replay.text

    appointment = first.json()
    assert set(appointment) == MINIMAL_BOOKING_FIELDS
    assert set(replay.json()) == MINIMAL_BOOKING_FIELDS
    assert replay.json() == appointment
    assert replay.json()["reference"] == appointment["reference"]
    persisted = admin_db.execute(
        text(
            """
            SELECT id, patient_id FROM appointments
            WHERE clinic_id = :clinic_id AND reference = :reference
            """
        ),
        {"clinic_id": clinic["id"], "reference": appointment["reference"]},
    ).mappings().one()
    replay_persisted = admin_db.execute(
        text(
            """
            SELECT id, patient_id FROM appointments
            WHERE clinic_id = :clinic_id AND reference = :reference
            """
        ),
        {"clinic_id": clinic["id"], "reference": replay.json()["reference"]},
    ).mappings().one()
    assert replay_persisted["id"] == persisted["id"]
    count = admin_db.execute(
        text(
            """
            SELECT COUNT(*) FROM appointments
            WHERE patient_id = :patient_id
              AND start_at = CAST(:start_at AS timestamptz)
            """
        ),
        {"patient_id": persisted["patient_id"], "start_at": appointment["start_at"]},
    ).scalar_one()
    assert count == 1, "public replay must not create a second appointment"


def test_booking_idempotency_is_isolated_between_clinics(
    client, owner, admin_db, db
):
    from fastapi.testclient import TestClient

    with TestClient(app) as lakeside_client:
        lakeside_owner = login(lakeside_client, "owner@lakeside.demo")
        sunrise = _slot_context(client, owner, offset_days=51)
        lakeside = _slot_context(lakeside_client, lakeside_owner, slug="lakeside", offset_days=51)
        key = f"shared-{uuid.uuid4()}"

        sunrise_booking = _book(sunrise, slot_index=0, patient_index=0, key=key)
        assert sunrise_booking.status_code == 201, sunrise_booking.text
        lakeside_booking = _book(lakeside, slot_index=0, patient_index=0, key=key)
        assert lakeside_booking.status_code == 201, lakeside_booking.text

        sunrise_appointment = sunrise_booking.json()
        lakeside_appointment = lakeside_booking.json()
        assert sunrise_appointment["id"] != lakeside_appointment["id"]
        assert sunrise_appointment["clinic_id"] == sunrise["clinic_id"]
        assert lakeside_appointment["clinic_id"] == lakeside["clinic_id"]

        stored_key = _booking_idempotency_key(key)
        scopes = admin_db.execute(
            text("SELECT scope FROM idempotency_keys WHERE key = :key ORDER BY scope"),
            {"key": stored_key},
        ).scalars().all()
        assert set(scopes) == {
            f"clinic:{sunrise['clinic_id']}",
            f"clinic:{lakeside['clinic_id']}",
        }

        # The runtime role sees only the row matching its clinic GUC.
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise['clinic_id']}'"))
        sunrise_visible = db.execute(
            text("SELECT scope FROM idempotency_keys WHERE key = :key"), {"key": stored_key}
        ).scalars().all()
        assert sunrise_visible == [f"clinic:{sunrise['clinic_id']}"]

        db.execute(text(f"SET LOCAL app.current_clinic_id = '{lakeside['clinic_id']}'"))
        lakeside_visible = db.execute(
            text("SELECT scope FROM idempotency_keys WHERE key = :key"), {"key": stored_key}
        ).scalars().all()
        assert lakeside_visible == [f"clinic:{lakeside['clinic_id']}"]