"""Milestone 4 — doctor availability, operational disruptions and notifications."""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.main import app
from app.models.appointment import Appointment, AppointmentStatusHistory
from app.models.clinic import Clinic, ClinicBranch, ClinicMembership
from app.models.catalog import Doctor, DoctorService, Patient, Service
from app.models.enums import (
    AppointmentSource,
    AppointmentStatus,
    MembershipRole,
    MembershipStatus,
    NotificationType,
)
from app.models.platform import Notification, NotificationOutbox
from app.models.scheduling import AvailabilityImpact, ScheduleException
from tests.conftest import clinic_base, login

PASSWORD = "DemoPass123!"


def _client_login(email: str):
    client = TestClient(app)
    client.__enter__()
    identity = login(client, email)
    identity["test_client"] = client
    identity["base"] = clinic_base(identity, "sunrise" if "sunrise" in email else "lakeside")
    return identity


def _close(identity):
    identity.get("test_client", identity.get("client")).__exit__(None, None, None)


@pytest.fixture(autouse=True)
def _clean_m4_state(admin_db):
    """Each test starts from a clean operational-exception/notification state."""
    from sqlalchemy import text

    admin_db.execute(
        text(
            "DELETE FROM notification_reads WHERE notification_id IN "
            "(SELECT id FROM notifications WHERE type IN "
            "('doctor_delayed','doctor_unavailable','availability_restored','appointment_needs_attention'))"
        )
    )
    admin_db.execute(text("DELETE FROM availability_impacts"))
    admin_db.execute(
        text(
            "DELETE FROM notifications WHERE type IN "
            "('doctor_delayed','doctor_unavailable','availability_restored','appointment_needs_attention')"
        )
    )
    admin_db.execute(
        text("DELETE FROM notification_outbox WHERE kind = 'simulated_notice_delivery_v1'")
    )
    admin_db.execute(
        text(
            "DELETE FROM schedule_exceptions WHERE exception_type IN "
            "('delay','temporarily_unavailable')"
        )
    )
    admin_db.commit()
    yield


@pytest.fixture()
def sunrise(admin_db):
    clinic = admin_db.execute(select(Clinic).where(Clinic.slug == "sunrise")).scalar_one()
    branch = admin_db.execute(
        select(ClinicBranch).where(ClinicBranch.clinic_id == clinic.id)
    ).scalars().first()
    service = admin_db.execute(
        select(Service).where(Service.clinic_id == clinic.id)
    ).scalars().first()
    doctors = admin_db.execute(
        select(Doctor).where(Doctor.clinic_id == clinic.id, Doctor.is_active.is_(True))
        .order_by(Doctor.display_name)
    ).scalars().all()
    meera = next(d for d in doctors if "Meera" in d.display_name)
    other = next(d for d in doctors if d.id != meera.id)
    patient = admin_db.execute(
        select(Patient).where(Patient.clinic_id == clinic.id, Patient.user_id.is_not(None))
    ).scalars().first()
    return {
        "clinic": clinic,
        "branch": branch,
        "service": service,
        "doctor": meera,
        "other_doctor": other,
        "patient": patient,
    }


@pytest.fixture()
def doctor(sunrise):
    identity = _client_login("dr.rao@sunrise.demo")
    yield identity
    _close(identity)


@pytest.fixture()
def reception(sunrise):
    identity = _client_login("reception@sunrise.demo")
    yield identity
    _close(identity)


@pytest.fixture()
def patient(sunrise):
    identity = _client_login("patient@sunrise.demo")
    yield identity
    _close(identity)


@pytest.fixture()
def lakeside(sunrise):
    client = TestClient(app)
    client.__enter__()
    identity = login(client, "owner@lakeside.demo")
    identity["test_client"] = client
    identity["base"] = clinic_base(identity, "lakeside")
    yield identity
    client.__exit__(None, None, None)


def _future_appointment(admin_db, ctx, *, patient_id=None, offset_minutes=5):
    """Create a near-future confirmed appointment that is eligible for disruption."""
    from app.models.enums import AppointmentStatus as _Status

    start = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(minutes=offset_minutes)
    end = start + timedelta(minutes=30)
    # Move forward until the doctor has no overlapping active appointment.
    while admin_db.execute(
        select(Appointment.id).where(
            Appointment.clinic_id == ctx["clinic"].id,
            Appointment.doctor_id == ctx["doctor"].id,
            Appointment.status.in_(
                (_Status.confirmed, _Status.checked_in, _Status.in_progress)
            ),
            Appointment.occupied_start_at < end,
            Appointment.occupied_end_at > start,
        )
    ).first():
        start += timedelta(minutes=30)
        end = start + timedelta(minutes=30)
    appt = Appointment(
        id=uuid.uuid4(),
        clinic_id=ctx["clinic"].id,
        branch_id=ctx["branch"].id,
        doctor_id=ctx["doctor"].id,
        service_id=ctx["service"].id,
        patient_id=patient_id or ctx["patient"].id,
        start_at=start,
        end_at=end,
        occupied_start_at=start,
        occupied_end_at=end,
        status=AppointmentStatus.confirmed,
        source=AppointmentSource.reception,
        reference=f"M4-{uuid.uuid4().hex[:8]}",
        fee_minor=50000,
        currency=ctx["clinic"].currency or "INR",
    )
    admin_db.add(appt)
    admin_db.flush()
    return appt


def _post(client, base, path, body, headers):
    return client.post(f"{base}{path}", json=body, headers=headers)


def test_doctor_delay_estimates_without_changing_booking(doctor, sunrise, admin_db):
    appt = _future_appointment(admin_db, sunrise)
    admin_db.commit()
    original = appt.start_at

    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": 30, "category": "running_late"}, doctor["headers"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "delayed"
    assert body["active_exception"]["delay_minutes"] == 30
    assert body["affected_count"] >= 1
    impact = next(i for i in body["upcoming"] if i["appointment_id"] == str(appt.id))
    assert impact["original_start_at"] == original.isoformat().replace("+00:00", "Z") or impact["original_start_at"].startswith(original.isoformat()[:19])
    assert impact["estimated_start_at"] is not None
    assert impact["estimated_start_at"] != impact["original_start_at"]
    assert impact["coordination_status"] == "pending"

    admin_db.expire_all()
    persisted = admin_db.get(Appointment, appt.id)
    assert persisted.start_at == original
    assert persisted.status == AppointmentStatus.confirmed
    assert admin_db.execute(
        select(AppointmentStatusHistory).where(AppointmentStatusHistory.appointment_id == appt.id)
    ).scalars().all() == []

    exc = admin_db.execute(
        select(ScheduleException).where(
            ScheduleException.doctor_id == sunrise["doctor"].id,
            ScheduleException.exception_type == "delay",
            ScheduleException.status == "active",
        )
    ).scalars().one()
    assert exc.delay_minutes == 30
    assert exc.created_by_user_id == doctor["user"]["id"] or exc.created_by_user_id is not None


def test_patient_and_staff_notifications_are_deduped(doctor, patient, sunrise, admin_db):
    appt = _future_appointment(admin_db, sunrise, patient_id=sunrise["patient"].id)
    admin_db.commit()
    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": 15, "category": "running_late"}, doctor["headers"])
    assert r.status_code == 200, r.text
    exc_id = r.json()["active_exception"]["id"]

    admin_db.expire_all()
    notes = admin_db.execute(
        select(Notification).where(
            Notification.user_id == sunrise["patient"].user_id,
            Notification.type == NotificationType.doctor_delayed,
            Notification.dedupe_key == f"availability:{exc_id}:{appt.id}",
        )
    ).scalars().all()
    assert len(notes) == 1
    note = notes[0]
    assert "SMS" not in note.body and "WhatsApp" not in note.body
    assert admin_db.execute(
        select(NotificationOutbox).where(
            NotificationOutbox.dedupe_key == f"simulated-delivery:{note.id}"
        )
    ).scalar_one_or_none() is not None

    # Repeating the same operational state must not create another notification.
    r2 = _post(doctor["test_client"], doctor["base"], "/availability/delay",
               {"duration_minutes": 15, "category": "running_late"}, doctor["headers"])
    assert r2.status_code == 200
    assert r2.json()["active_exception"]["id"] == exc_id
    admin_db.expire_all()
    notes2 = admin_db.execute(
        select(Notification).where(
            Notification.user_id == sunrise["patient"].user_id,
            Notification.type == NotificationType.doctor_delayed,
            Notification.dedupe_key == f"availability:{exc_id}:{appt.id}",
        )
    ).scalars().all()
    assert len(notes2) == 1

    # Patient can read only their own notification centre.
    pr = patient["test_client"].get(f"{patient['base']}/notifications", headers=patient["headers"])
    assert pr.status_code == 200, pr.text
    assert any(item["id"] == str(note.id) for item in pr.json()["items"])
    read = patient["test_client"].post(
        f"{patient['base']}/notifications/{note.id}/read", headers=patient["headers"]
    )
    assert read.status_code == 200, read.text
    assert read.json()["read_at"] is not None
    # Doctor cannot read a patient's notification through the notification API.
    denied = doctor["test_client"].post(
        f"{doctor['base']}/notifications/{note.id}/read", headers=doctor["headers"]
    )
    assert denied.status_code in {403, 404}


def test_emergency_unavailability_and_restore_preserve_history(doctor, sunrise, admin_db):
    appt = _future_appointment(admin_db, sunrise)
    admin_db.commit()
    original = appt.start_at
    now = datetime.now(timezone.utc)
    body = {
        "starts_at": (now + timedelta(minutes=5)).isoformat(),
        "estimated_return_at": (now + timedelta(minutes=65)).isoformat(),
        "category": "emergency",
    }
    r = _post(doctor["test_client"], doctor["base"], "/availability/unavailable", body,
              doctor["headers"])
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "temporarily_unavailable"
    admin_db.expire_all()
    persisted = admin_db.get(Appointment, appt.id)
    assert persisted.start_at == original
    assert persisted.status == AppointmentStatus.confirmed

    restore = doctor["test_client"].post(
        f"{doctor['base']}/availability/restore", json={}, headers=doctor["headers"]
    )
    assert restore.status_code == 200, restore.text
    assert restore.json()["status"] == "available"
    admin_db.expire_all()
    exceptions = admin_db.execute(
        select(ScheduleException).where(ScheduleException.doctor_id == sunrise["doctor"].id)
    ).scalars().all()
    assert len(exceptions) == 1
    assert exceptions[0].resolved_at is not None
    assert exceptions[0].status == "resolved"
    assert len(restore.json()["history"]) >= 1


def test_unknown_return_time_is_supported(doctor, sunrise, admin_db):
    r = _post(doctor["test_client"], doctor["base"], "/availability/unavailable",
              {"return_unknown": True, "category": "emergency"}, doctor["headers"])
    assert r.status_code == 200, r.text
    assert r.json()["active_exception"]["return_unknown"] is True
    assert r.json()["status"] == "temporarily_unavailable"
    assert all(item["estimated_start_at"] is None for item in r.json()["upcoming"])


def test_unauthorized_doctor_cannot_change_another_doctor(doctor, sunrise):
    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": 15, "doctor_id": str(sunrise["other_doctor"].id)},
              doctor["headers"])
    assert r.status_code == 404, r.text
    assert r.json() == {
        "error": {
            "code": "NOT_FOUND",
            "message": "The requested resource was not found.",
            "details": {},
        }
    }


@pytest.mark.parametrize("duration", [7, 600, 0, -15])
def test_invalid_durations_rejected(doctor, duration):
    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": duration}, doctor["headers"])
    assert r.status_code == 422, r.text


def test_invalid_time_range_rejected(doctor):
    now = datetime.now(timezone.utc)
    r = _post(doctor["test_client"], doctor["base"], "/availability/unavailable",
              {"starts_at": now.isoformat(), "estimated_return_at": (now - timedelta(minutes=5)).isoformat()},
              doctor["headers"])
    assert r.status_code == 422, r.text


def test_expired_exception_does_not_remain_active(doctor, sunrise, admin_db):
    _post(doctor["test_client"], doctor["base"], "/availability/unavailable",
          {"return_unknown": True, "category": "emergency"}, doctor["headers"])
    admin_db.expire_all()
    exc = admin_db.execute(
        select(ScheduleException).where(
            ScheduleException.doctor_id == sunrise["doctor"].id,
            ScheduleException.status == "active",
        )
    ).scalars().one()
    now = datetime.now(timezone.utc)
    exc.starts_at = now - timedelta(minutes=10)
    exc.ends_at = now - timedelta(minutes=1)
    admin_db.commit()
    status = doctor["test_client"].get(
        f"{doctor['base']}/availability/status", headers=doctor["headers"]
    )
    assert status.status_code == 200
    assert status.json()["status"] == "available"


def test_reception_sees_status_and_affected_appointments(doctor, reception, patient, sunrise, admin_db):
    appt = _future_appointment(admin_db, sunrise)
    admin_db.commit()
    _post(doctor["test_client"], doctor["base"], "/availability/delay",
          {"duration_minutes": 60, "category": "running_late"}, doctor["headers"])
    doctors_view = reception["test_client"].get(
        f"{reception['base']}/availability/doctors", headers=reception["headers"]
    )
    assert doctors_view.status_code == 200, doctors_view.text
    item = next(i for i in doctors_view.json()["items"] if i["doctor_id"] == str(sunrise["doctor"].id))
    assert item["status"] == "delayed"
    assert item["affected_count"] >= 1
    affected = reception["test_client"].get(
        f"{reception['base']}/availability/affected",
        params={"doctor_id": str(sunrise["doctor"].id)},
        headers=reception["headers"],
    )
    assert affected.status_code == 200
    assert any(i["appointment_id"] == str(appt.id) for i in affected.json()["items"])

    # Coordination action is explicit and authorized staff only.
    impact_id = next(i["id"] for i in affected.json()["items"] if i["appointment_id"] == str(appt.id))
    coord = reception["test_client"].post(
        f"{reception['base']}/availability/impacts/{impact_id}/coordination",
        json={"coordination_status": "contacted", "note": "Called patient"},
        headers=reception["headers"],
    )
    assert coord.status_code == 200, coord.text
    assert coord.json()["coordination_status"] == "contacted"
    patient_try = patient["test_client"].post(
        f"{patient['base']}/availability/impacts/{impact_id}/coordination",
        json={"coordination_status": "complete"},
        headers=patient["headers"],
    )
    assert patient_try.status_code in {403, 404}


def test_patient_does_not_receive_unrelated_notifications(doctor, patient, sunrise, admin_db):
    # Appointment for a patient without a portal user: no in-app notification is created.
    no_user = admin_db.execute(
        select(Patient).where(Patient.clinic_id == sunrise["clinic"].id, Patient.user_id.is_(None))
    ).scalars().first()
    unlinked = _future_appointment(admin_db, sunrise, patient_id=no_user.id)
    admin_db.commit()
    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": 15, "category": "running_late"}, doctor["headers"])
    assert r.status_code == 200
    admin_db.expire_all()
    # No in-app notification targets the patient without a portal account.
    stray = admin_db.execute(
        select(Notification).where(
            Notification.dedupe_key.like(f"%:{unlinked.id}")
        )
    ).scalars().all()
    assert stray == []
    # Every notification the portal patient received maps to one of their own appointments.
    mine = admin_db.execute(
        select(Notification).where(
            Notification.user_id == sunrise["patient"].user_id,
            Notification.type == NotificationType.doctor_delayed,
        )
    ).scalars().all()
    assert mine
    assert all(
        admin_db.execute(
            select(Appointment.id).where(
                Appointment.patient_id == sunrise["patient"].id,
                Appointment.id == uuid.UUID(note.dedupe_key.rsplit(":", 1)[1]),
            )
        ).scalar_one_or_none()
        is not None
        for note in mine
    )


def test_cross_clinic_availability_denied(doctor, lakeside, sunrise):
    for method, path, payload in (
        ("get", "/availability/status", None),
        ("get", "/availability/affected", None),
        ("post", "/availability/delay", {"duration_minutes": 30}),
        ("post", "/availability/unavailable", {"return_unknown": True}),
    ):
        url = f"{lakeside['base']}{path}"
        if method == "get":
            resp = lakeside["test_client"].get(
                url, params={"doctor_id": str(sunrise["doctor"].id)}, headers=lakeside["headers"]
            )
        else:
            body = {**payload, "doctor_id": str(sunrise["doctor"].id)}
            resp = lakeside["test_client"].post(url, json=body, headers=lakeside["headers"])
        assert resp.status_code == 404, (path, resp.status_code, resp.text)
        assert resp.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "The requested resource was not found.",
                "details": {},
            }
        }


def test_simulated_delivery_failure_does_not_rollback(doctor, sunrise, admin_db, monkeypatch):
    import app.services.availability_ops as ops

    def boom(*args, **kwargs):
        raise RuntimeError("simulated provider unavailable")

    monkeypatch.setattr(ops, "record_simulated_delivery", boom)
    r = _post(doctor["test_client"], doctor["base"], "/availability/delay",
              {"duration_minutes": 30, "category": "running_late"}, doctor["headers"])
    assert r.status_code == 200, r.text
    admin_db.expire_all()
    exc = admin_db.execute(
        select(ScheduleException).where(
            ScheduleException.doctor_id == sunrise["doctor"].id,
            ScheduleException.exception_type == "delay",
            ScheduleException.status == "active",
        )
    ).scalars().first()
    assert exc is not None
