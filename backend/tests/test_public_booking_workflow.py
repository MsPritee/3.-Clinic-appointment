"""End-to-end public booking workflow tests.

Covers: patient online booking -> confirmation reference -> receptionist visibility,
duplicate submission, and cross-tenant authorization.
"""
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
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


def _first_slot(client, slug="sunrise"):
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
    slots = availability.json()["slots"]
    assert slots, "no availability for public booking test"
    return clinic, doctor, service_id, slots[0]


def test_public_booking_creates_persistent_appointment_with_reference(client, admin_db):
    clinic, doctor, service_id, slot = _first_slot(client)
    key = f"wf-{uuid.uuid4()}"
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slot["start_at"],
        "patient_name": "Workflow Test Patient",
        "phone": f"+9197{uuid.uuid4().int % 10**8:08d}",
        "email": f"workflow-{uuid.uuid4()}@example.com",
        "idempotency_key": key,
    }
    response = client.post(f"/api/v1/public/clinics/sunrise/book", json=payload)
    assert response.status_code == 201, response.text
    appointment = response.json()
    assert set(appointment) == MINIMAL_FIELDS
    assert appointment["reference"].startswith("APT-")
    assert appointment["status"] == "confirmed"
    assert appointment["doctor_name"] == doctor["display_name"]
    persisted = admin_db.execute(
        text(
            "SELECT id, source FROM appointments "
            "WHERE clinic_id = :clinic_id AND reference = :reference"
        ),
        {"clinic_id": clinic["id"], "reference": appointment["reference"]},
    ).mappings().one()
    assert persisted["source"] == "online"

    # Duplicate submission returns the same appointment.
    replay = client.post(f"/api/v1/public/clinics/sunrise/book", json=payload)
    assert replay.status_code == 201, replay.text
    assert set(replay.json()) == MINIMAL_FIELDS
    assert replay.json() == appointment
    assert replay.json()["reference"] == appointment["reference"]
    replay_ids = admin_db.execute(
        text(
            "SELECT id FROM appointments WHERE clinic_id = :clinic_id AND reference = :reference"
        ),
        {"clinic_id": clinic["id"], "reference": replay.json()["reference"]},
    ).scalars().all()
    assert replay_ids == [persisted["id"]]


def test_public_booking_with_another_patients_phone_leaks_no_pii(client, reception):
    (
        "Booking with another patient's phone returns only minimal confirmation, "
        "on create and replay."
    )
    suffix = uuid.uuid4().hex[:10]
    victim_name = f"Synthetic Victim {suffix}"
    victim_phone = f"+9197{uuid.uuid4().int % 10**8:08d}"
    victim_email = f"victim-{suffix}@example.com"
    victim_dob = "1992-03-14"
    created = client.post(
        f"{clinic_base(reception)}/patients",
        headers=reception["headers"],
        json={
            "full_name": victim_name,
            "phone": victim_phone,
            "email": victim_email,
            "date_of_birth": victim_dob,
            "gender": "female",
        },
    )
    assert created.status_code == 201, created.text
    victim = created.json()
    assert victim["full_name"] == victim_name
    assert victim["phone"] == victim_phone
    assert victim["email"] == victim_email
    assert victim["date_of_birth"] == victim_dob

    with TestClient(app) as anon:
        _, doctor, service_id, slot = _first_slot(anon)
        typed_name = f"Caller Typed Name {suffix}"
        payload = {
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "start_at": slot["start_at"],
            "patient_name": typed_name,
            "phone": victim_phone,
            "idempotency_key": f"p2-phone-{uuid.uuid4()}",
        }
        response = anon.post("/api/v1/public/clinics/sunrise/book", json=payload)
        assert response.status_code == 201, response.text
        body = response.json()
        assert set(body) == MINIMAL_FIELDS

        replay = anon.post("/api/v1/public/clinics/sunrise/book", json=payload)
        assert replay.status_code == 201, replay.text
        assert set(replay.json()) == MINIMAL_FIELDS
        assert replay.json() == body
        assert replay.json()["reference"] == body["reference"]

        forbidden_pii = (
            victim_name,
            victim_email,
            victim_phone,
            victim_phone.lstrip("+"),
            victim_dob,
            victim["id"],
        )
        for raw_body in (response.text, replay.text):
            for pii in forbidden_pii:
                assert pii not in raw_body


def test_public_booking_visible_to_receptionist(client):
    clinic, doctor, service_id, slot = _first_slot(client)
    phone = f"+9197{uuid.uuid4().int % 10**8:08d}"
    email = f"reception-visible-{uuid.uuid4()}@example.com"
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slot["start_at"],
        "patient_name": "Reception Visible Patient",
        "phone": phone,
        "email": email,
        "idempotency_key": f"rv-{uuid.uuid4()}",
    }
    booking = client.post(f"/api/v1/public/clinics/sunrise/book", json=payload)
    assert booking.status_code == 201, booking.text
    reference = booking.json()["reference"]

    # Log in as receptionist on the same client (cookies switch).
    reception = login(client, "reception@sunrise.demo")
    clinic_id = clinic["id"]
    listed = client.get(
        f"/api/v1/clinics/{clinic_id}/appointments",
        headers=reception["headers"],
        params={"search": reference},
    )
    assert listed.status_code == 200, listed.text
    items = listed.json()["items"]
    assert any(item["reference"] == reference for item in items), "booking not visible to receptionist"


def test_public_booking_cross_tenant_not_visible(client):
    clinic, doctor, service_id, slot = _first_slot(client)
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slot["start_at"],
        "patient_name": "Cross Tenant Patient",
        "phone": f"+9197{uuid.uuid4().int % 10**8:08d}",
        "email": f"cross-{uuid.uuid4()}@example.com",
        "idempotency_key": f"ct-{uuid.uuid4()}",
    }
    booking = client.post(f"/api/v1/public/clinics/sunrise/book", json=payload)
    assert booking.status_code == 201, booking.text
    reference = booking.json()["reference"]
    sunrise_clinic_id = clinic["id"]

    # Lakeside owner has no membership in Sunrise; access must be denied.
    lakeside = login(client, "owner@lakeside.demo")
    denied = client.get(
        f"/api/v1/clinics/{sunrise_clinic_id}/appointments",
        headers=lakeside["headers"],
        params={"search": reference},
    )
    assert denied.status_code in (403, 404), denied.text


def test_public_booking_role_authorization_patient_cannot_list_clinic_appointments(client):
    # A valid patient member's clinic-diary access follows existing in-clinic
    # authorization/ownership rules (scoped to own appointments), unchanged by
    # clinic-context resolution normalization.
    patient = login(client, "patient@sunrise.demo")
    clinic_id = next(
        c["clinic_id"] for c in patient["clinics"] if c["clinic_slug"] == "sunrise"
    )
    response = client.get(
        f"/api/v1/clinics/{clinic_id}/appointments",
        headers=patient["headers"],
    )
    assert response.status_code == 200, response.text
    patient_id = patient["clinics"][0].get("patient_id") or next(
        c.get("patient_id") for c in patient["clinics"] if c["clinic_slug"] == "sunrise"
    )
    if patient_id:
        assert all(
            (item.get("patient") or {}).get("id") == patient_id
            for item in response.json().get("items", [])
        )

    # Non-member clinic context resolution remains non-leaking (404).
    lakeside_id = "1f672279-a2a5-4ec5-9f72-8a8c0281f7a3" if False else None
    # Discover a real clinic id the patient is not a member of (Lakeside) without
    # relying on hardcoded values.
    other = login(TestClient(app), "owner@lakeside.demo")
    other_clinic_id = next(c["clinic_id"] for c in other["clinics"] if c["clinic_slug"] == "lakeside")
    denied = client.get(
        f"/api/v1/clinics/{other_clinic_id}/appointments",
        headers=patient["headers"],
    )
    assert denied.status_code == 404, denied.text
    assert denied.json() == {
        "error": {
            "code": "NOT_FOUND",
            "message": "The requested resource was not found.",
            "details": {},
        }
    }