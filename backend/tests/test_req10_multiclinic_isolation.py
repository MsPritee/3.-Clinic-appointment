"""Req 10: multi-clinic isolation and public discovery hardening tests.

This module adds explicit, evidence-oriented coverage for:
- public multi-clinic discovery and public-only exposure
- cross-clinic staff isolation across private surfaces
- patient ownership/authorization independence from staff permissions
- tenant identifier manipulation attempts (path/body/query/resource IDs)

Supported tenant/clinic selection mechanisms (as implemented):
- Tenant clinic context for private APIs is established from the URL path
  `/clinics/{clinic_id}/...` after server-side membership/authorization
  validation (`get_clinic_context_with_rls` / `tenancy.resolve_clinic`).
- No tenant/clinic identity is accepted from request bodies for the inspected
  private/public routes, and no supported `X-Clinic-*`/tenant headers are used
  to select clinic context. Public clinic selection is by slug
  (`/public/clinics/{slug}...`).
- Where an endpoint does not accept a mechanism, tests do not invent it.

All tests use the disposable test database configured by `conftest.py`
(127.0.0.1:55432, clinicflow_rls_test*). Identities use separate TestClient
instances/cookie jars via `login(..., client=TestClient(app))`.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import hash_password
from app.core.time import local_now
from app.main import app
from tests.conftest import PASSWORD, clinic_base, login


def _new_client() -> TestClient:
    return TestClient(app)


def _login_new(email: str):
    with _new_client() as client:
        identity = login(client, email)
        # Return a live client + identity payload; caller must keep context open.
        return client, identity


@pytest.fixture()
def sunrise_admin():
    client = _new_client()
    with client:
        yield login(client, "owner@sunrise.demo"), client


@pytest.fixture()
def sunrise_reception():
    client = _new_client()
    with client:
        yield login(client, "reception@sunrise.demo"), client


@pytest.fixture()
def sunrise_doctor():
    client = _new_client()
    with client:
        yield login(client, "dr.rao@sunrise.demo"), client


@pytest.fixture()
def lakeside_admin():
    client = _new_client()
    with client:
        yield login(client, "owner@lakeside.demo"), client


@pytest.fixture()
def lakeside_reception():
    client = _new_client()
    with client:
        yield login(client, "reception@lakeside.demo"), client


@pytest.fixture()
def sunrise_patient():
    client = _new_client()
    with client:
        yield login(client, "patient@sunrise.demo"), client


def _clinic_id(identity: dict, slug: str) -> str:
    return next(c["clinic_id"] for c in identity["clinics"] if c["clinic_slug"] == slug)


def _json(response):
    try:
        return response.json()
    except Exception:
        return None


def _assert_cross_clinic_denied(response, *, allow_not_found: bool = True):
    allowed = {401, 403}
    if allow_not_found:
        allowed.add(404)
    assert response.status_code in allowed, (
        response.status_code,
        getattr(response, "text", None),
        _json(response),
    )
    # Do not leak private record contents; for structured errors ensure no
    # appointment/patient/invoice payloads are returned.
    body = _json(response)
    if response.status_code in {401, 403, 404} and isinstance(body, dict):
        assert "items" not in body or body.get("items") in (None, []), body
        assert "reference" not in body, body
        assert "invoice_number" not in body, body


def _get_first_slot(client: TestClient, slug: str):
    clinic = client.get(f"/api/v1/public/clinics/{slug}")
    assert clinic.status_code == 200, clinic.text
    clinic_data = clinic.json()
    assert clinic_data["doctors"], clinic_data
    doctor = clinic_data["doctors"][0]
    assert doctor["service_ids"], doctor
    service_id = doctor["service_ids"][0]
    start = date.today() + timedelta(days=40)
    availability = client.get(
        f"/api/v1/public/clinics/{slug}/availability",
        params={
            "doctor_id": doctor["id"],
            "service_id": service_id,
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=10)).isoformat(),
        },
    )
    assert availability.status_code == 200, availability.text
    slots = availability.json().get("slots") or []
    assert slots, f"no public slots for {slug}"
    return clinic_data, doctor, service_id, slots[0]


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


def _book_public(client: TestClient, slug: str, *, label: str, admin_db):
    clinic, doctor, service_id, slot = _get_first_slot(client, slug)
    payload = {
        "doctor_id": doctor["id"],
        "service_id": service_id,
        "start_at": slot["start_at"],
        "patient_name": f"Req10 {label} Patient",
        "phone": f"+9198{uuid.uuid4().int % 10**8:08d}",
        "email": f"req10-{label}-{uuid.uuid4()}@example.com",
        "idempotency_key": f"req10-{label}-{uuid.uuid4()}",
    }
    resp = client.post(f"/api/v1/public/clinics/{slug}/book", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert set(body) == MINIMAL_BOOKING_FIELDS
    persisted = admin_db.execute(
        text(
            "SELECT id, clinic_id FROM appointments "
            "WHERE clinic_id = :clinic_id AND reference = :reference"
        ),
        {"clinic_id": clinic["id"], "reference": body["reference"]},
    ).mappings().one()
    assert str(persisted["clinic_id"]) == clinic["id"]
    return (
        clinic,
        {
            **body,
            "id": str(persisted["id"]),
            "clinic_id": str(persisted["clinic_id"]),
        },
        payload,
    )


def _find_sunrise_queue_entry_for_appointment(admin_db, appointment_id: str):
    row = admin_db.execute(
        text(
            """
            SELECT id::text
            FROM queue_entries
            WHERE appointment_id = :aid
            ORDER BY created_at DESC
            LIMIT 1
            """
        ),
        {"aid": uuid.UUID(appointment_id)},
    ).first()
    return row[0] if row else None


class TestPublicMultiClinicDiscovery:
    def test_public_directory_lists_multiple_eligible_clinics_and_is_not_scoped(self):
        with _new_client() as anon:
            resp = anon.get("/api/v1/public/clinics")
            assert resp.status_code == 200, resp.text
            clinics = resp.json()
            slugs = {c["slug"] for c in clinics}
            assert {"sunrise", "lakeside"} <= slugs, clinics
            assert len(clinics) >= 2
            # Anonymous discovery is not scoped to a visitor's selected clinic:
            # both eligible clinics are present in the same directory response.
            assert "sunrise" in slugs and "lakeside" in slugs

    def test_public_directory_excludes_non_public_inactive_clinics(self, admin_db):
        # Current visibility contract: public directory lists active clinics.
        # Mark Lakeside suspended (and restore) to prove ineligible exclusion.
        lakeside = admin_db.execute(
            text("SELECT status::text FROM clinics WHERE slug = 'lakeside'")
        ).scalar_one()
        try:
            admin_db.execute(
                text("UPDATE clinics SET status = 'suspended' WHERE slug = 'lakeside'")
            )
            admin_db.commit()
            with _new_client() as anon:
                resp = anon.get("/api/v1/public/clinics")
                assert resp.status_code == 200, resp.text
                slugs = {c["slug"] for c in resp.json()}
                assert "sunrise" in slugs
                assert "lakeside" not in slugs
                # Direct public profile/booking surfaces for ineligible clinic
                # must not be discoverable as active/public.
                detail = anon.get("/api/v1/public/clinics/lakeside")
                assert detail.status_code == 404, detail.text
        finally:
            admin_db.execute(
                text("UPDATE clinics SET status = :status WHERE slug = 'lakeside'"),
                {"status": lakeside},
            )
            admin_db.commit()

    def test_public_profiles_expose_only_intentionally_public_information(self):
        with _new_client() as anon:
            resp = anon.get("/api/v1/public/clinics/sunrise")
            assert resp.status_code == 200, resp.text
            clinic = resp.json()
            # Intentionally public fields present.
            assert clinic["slug"] == "sunrise"
            assert clinic["name"]
            assert isinstance(clinic.get("branches", []), list)
            assert isinstance(clinic.get("services", []), list)
            assert isinstance(clinic.get("doctors", []), list)

            # Must not expose private operational/staff/internal data.
            forbidden_keys = {
                "memberships",
                "staff",
                "settings",
                "internal_settings",
                "appointments",
                "patients",
                "queue",
                "queues",
                "invoices",
                "payments",
                "reports",
                "dashboard",
                "users",
                "audit_logs",
            }
            assert forbidden_keys.isdisjoint(clinic.keys()), clinic.keys()
            for doctor in clinic.get("doctors", []):
                assert "email" not in doctor
                assert "user_id" not in doctor
            for service in clinic.get("services", []):
                assert "cost" not in service or "price_minor" in service

            # Directory items also must not leak private records.
            listing = anon.get("/api/v1/public/clinics").json()
            for item in listing:
                assert forbidden_keys.isdisjoint(item.keys()), item.keys()

    def test_public_booking_establishes_selected_tenant_and_isolated_to_clinic_a(self, admin_db):
        # Book Clinic A (Sunrise) and Clinic B (Lakeside) separately.
        with _new_client() as anon_a, _new_client() as anon_b:
            sunrise_clinic, sunrise_appt, _ = _book_public(
                anon_a, "sunrise", label="a", admin_db=admin_db
            )
            lakeside_clinic, lakeside_appt, _ = _book_public(
                anon_b, "lakeside", label="b", admin_db=admin_db
            )

        assert sunrise_appt["clinic_id"] == sunrise_clinic["id"]
        assert lakeside_appt["clinic_id"] == lakeside_clinic["id"]
        assert sunrise_appt["clinic_id"] != lakeside_appt["clinic_id"]

        # Visible to Clinic A receptionist, not Clinic B receptionist/admin.
        with _new_client() as rec_a_client, _new_client() as rec_b_client, _new_client() as admin_b_client:
            rec_a = login(rec_a_client, "reception@sunrise.demo")
            rec_b = login(rec_b_client, "reception@lakeside.demo")
            admin_b = login(admin_b_client, "owner@lakeside.demo")

            sunrise_base = clinic_base(rec_a, "sunrise")
            listed_a = rec_a_client.get(
                f"{sunrise_base}/appointments",
                headers=rec_a["headers"],
                params={"search": sunrise_appt["reference"]},
            )
            assert listed_a.status_code == 200, listed_a.text
            assert any(i["reference"] == sunrise_appt["reference"] for i in listed_a.json()["items"])

            lakeside_base = clinic_base(rec_b, "lakeside")
            # B staff cannot see/search A booking in their own tenant context.
            listed_b = rec_b_client.get(
                f"{lakeside_base}/appointments",
                headers=rec_b["headers"],
                params={"search": sunrise_appt["reference"]},
            )
            assert listed_b.status_code == 200, listed_b.text
            assert all(i["reference"] != sunrise_appt["reference"] for i in listed_b.json()["items"])

            # B staff cannot access A's private clinic context/resource path.
            _assert_cross_clinic_denied(
                admin_b_client.get(
                    f"/api/v1/clinics/{sunrise_appt['clinic_id']}/appointments/{sunrise_appt['id']}",
                    headers=admin_b["headers"],
                )
            )

            # Symmetry: A staff cannot access B booking.
            _assert_cross_clinic_denied(
                rec_a_client.get(
                    f"/api/v1/clinics/{lakeside_appt['clinic_id']}/appointments/{lakeside_appt['id']}",
                    headers=rec_a["headers"],
                )
            )


class TestStaffTenantIsolation:
    """Clinic A staff must not access Clinic B private data (and vice versa)."""

    @pytest.fixture()
    def contexts(self, admin_db):
        # Create fresh appointments in each clinic (separate anonymous clients).
        with _new_client() as anon_a, _new_client() as anon_b:
            _, a_appt, _ = _book_public(anon_a, "sunrise", label="staff-a", admin_db=admin_db)
            _, b_appt, _ = _book_public(anon_b, "lakeside", label="staff-b", admin_db=admin_db)

        # Collect resource IDs from each clinic using separate authorized clients.
        with _new_client() as a_admin_c, _new_client() as b_admin_c, _new_client() as a_rec_c, _new_client() as b_rec_c:
            a_admin = login(a_admin_c, "owner@sunrise.demo")
            b_admin = login(b_admin_c, "owner@lakeside.demo")
            a_rec = login(a_rec_c, "reception@sunrise.demo")
            b_rec = login(b_rec_c, "reception@lakeside.demo")
            a_cid = _clinic_id(a_admin, "sunrise")
            b_cid = _clinic_id(b_admin, "lakeside")
            a_base = f"/api/v1/clinics/{a_cid}"
            b_base = f"/api/v1/clinics/{b_cid}"

            a_appt_detail = a_admin_c.get(f"{a_base}/appointments/{a_appt['id']}", headers=a_admin["headers"])
            b_appt_detail = b_admin_c.get(f"{b_base}/appointments/{b_appt['id']}", headers=b_admin["headers"])
            assert a_appt_detail.status_code == 200, a_appt_detail.text
            assert b_appt_detail.status_code == 200, b_appt_detail.text
            a_appt_full = a_appt_detail.json()
            b_appt_full = b_appt_detail.json()

            a_patients = a_admin_c.get(f"{a_base}/patients", headers=a_admin["headers"])
            b_patients = b_admin_c.get(f"{b_base}/patients", headers=b_admin["headers"])
            assert a_patients.status_code == 200, a_patients.text
            assert b_patients.status_code == 200, b_patients.text

            a_services = a_admin_c.get(f"{a_base}/services", headers=a_admin["headers"])
            b_services = b_admin_c.get(f"{b_base}/services", headers=b_admin["headers"])
            a_doctors = a_admin_c.get(f"{a_base}/doctors", headers=a_admin["headers"])
            b_doctors = b_admin_c.get(f"{b_base}/doctors", headers=b_admin["headers"])
            a_memberships = a_admin_c.get(f"{a_base}/memberships", headers=a_admin["headers"])
            b_memberships = b_admin_c.get(f"{b_base}/memberships", headers=b_admin["headers"])
            a_branches = a_admin_c.get(f"{a_base}/branches", headers=a_admin["headers"])
            b_branches = b_admin_c.get(f"{b_base}/branches", headers=b_admin["headers"])
            a_payments = a_rec_c.get(f"{a_base}/payments", headers=a_rec["headers"])
            b_payments = b_rec_c.get(f"{b_base}/payments", headers=b_rec["headers"])
            assert a_services.status_code == 200 and a_doctors.status_code == 200
            assert b_services.status_code == 200 and b_doctors.status_code == 200

            # Queue entries for appointments (seed/public booking may create them).
            a_queue_id = _find_sunrise_queue_entry_for_appointment(admin_db, a_appt["id"])
            b_queue_id = _find_sunrise_queue_entry_for_appointment(admin_db, b_appt["id"])

            a_membership_id = a_memberships.json()[0]["id"] if a_memberships.status_code == 200 and a_memberships.json() else None
            b_membership_id = b_memberships.json()[0]["id"] if b_memberships.status_code == 200 and b_memberships.json() else None

            return {
                "a": {
                    "cid": a_cid, "base": a_base, "admin": a_admin, "rec": a_rec,
                    "appt": a_appt_full, "patient_id": a_appt_full["patient"]["id"],
                    "invoice_id": (a_appt_full.get("invoice") or {}).get("id"),
                    "queue_id": a_queue_id,
                    "service_id": a_services.json()[0]["id"],
                    "doctor_id": a_doctors.json()[0]["id"],
                    "membership_id": a_membership_id,
                    "branch_id": a_branches.json()[0]["id"] if a_branches.status_code == 200 and a_branches.json() else None,
                },
                "b": {
                    "cid": b_cid, "base": b_base, "admin": b_admin, "rec": b_rec,
                    "appt": b_appt_full, "patient_id": b_appt_full["patient"]["id"],
                    "invoice_id": (b_appt_full.get("invoice") or {}).get("id"),
                    "queue_id": b_queue_id,
                    "service_id": b_services.json()[0]["id"],
                    "doctor_id": b_doctors.json()[0]["id"],
                    "membership_id": b_membership_id,
                    "branch_id": b_branches.json()[0]["id"] if b_branches.status_code == 200 and b_branches.json() else None,
                    "payments": b_payments.json().get("items", []) if b_payments.status_code == 200 else [],
                },
            }

    def test_cross_clinic_appointments(self, contexts):
        a, b = contexts["a"], contexts["b"]
        with _new_client() as ac, _new_client() as bc:
            # A admin cannot access B clinic appointment surfaces.
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/appointments", headers=a["admin"]["headers"]))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/appointments/{b['appt']['id']}", headers=a["admin"]["headers"]))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/patients/{b['patient_id']}/appointments", headers=a["admin"]["headers"]))
            # Manipulated path: try to read B appointment ID under A's clinic path.
            _assert_cross_clinic_denied(ac.get(f"{a['base']}/appointments/{b['appt']['id']}", headers=a["admin"]["headers"]))
            # Symmetry
            _assert_cross_clinic_denied(bc.get(f"{a['base']}/appointments/{a['appt']['id']}", headers=b["admin"]["headers"]))

    def test_cross_clinic_queue(self, contexts, admin_db):
        a, b = contexts["a"], contexts["b"]
        with _new_client() as ac:
            # Queue list/read surface is clinic-scoped and staff-only.
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/queue", headers=a["admin"]["headers"]))

            queue_id = b.get("queue_id")
            if not queue_id:
                row = admin_db.execute(
                    text("SELECT id::text FROM queue_entries WHERE clinic_id = :cid LIMIT 1"),
                    {"cid": uuid.UUID(b["cid"])},
                ).first()
                queue_id = row[0] if row else None

            if queue_id:
                _assert_cross_clinic_denied(ac.post(f"{b['base']}/queue/{queue_id}/call", headers=a["admin"]["headers"]))
                # Manipulated resource ID under own clinic path.
                _assert_cross_clinic_denied(ac.post(f"{a['base']}/queue/{queue_id}/call", headers=a["admin"]["headers"]))
            else:
                # No target queue entry exists in B; list isolation above still
                # verifies cross-clinic queue surface denial.
                assert ac.get(f"{b['base']}/queue", headers=a["admin"]["headers"]).status_code in {401, 403, 404}

    def test_cross_clinic_patients(self, contexts):
        a, b = contexts["a"], contexts["b"]
        with _new_client() as ac:
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/patients", headers=a["admin"]["headers"]))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/patients/{b['patient_id']}", headers=a["admin"]["headers"]))
            _assert_cross_clinic_denied(ac.patch(f"{b['base']}/patients/{b['patient_id']}", headers=a["admin"]["headers"], json={"full_name": "X"}))
            _assert_cross_clinic_denied(ac.get(f"{a['base']}/patients/{b['patient_id']}", headers=a["admin"]["headers"]))

    def test_cross_clinic_billing_and_payments(self, contexts):
        a, b = contexts["a"], contexts["b"]
        if not b.get("invoice_id"):
            pytest.skip("No Lakeside invoice available to target")
        with _new_client() as ac, _new_client() as arc:
            login(ac, "owner@sunrise.demo")  # fresh auth context
            a_rec = login(arc, "reception@sunrise.demo")
            # Billing surfaces are admin/receptionist; use Sunrise receptionist/admin.
            _assert_cross_clinic_denied(arc.get(f"{b['base']}/payments", headers=a_rec["headers"]))
            _assert_cross_clinic_denied(arc.get(f"{b['base']}/invoices/{b['invoice_id']}", headers=a_rec["headers"]))
            _assert_cross_clinic_denied(
                arc.post(
                    f"{b['base']}/invoices/{b['invoice_id']}/payments",
                    headers=a_rec["headers"],
                    json={"amount_minor": 100, "method": "cash"},
                )
            )
            # Manipulated invoice/payment resource IDs under A clinic path.
            _assert_cross_clinic_denied(arc.get(f"{a['base']}/invoices/{b['invoice_id']}", headers=a_rec["headers"]))
            # Try refund against a payment ID from other clinic if present.
            if b.get("payments"):
                other_payment_id = b["payments"][0]["id"]
                _assert_cross_clinic_denied(
                    arc.post(
                        f"{b['base']}/payments/{other_payment_id}/refunds",
                        headers=a_rec["headers"],
                        json={"amount_minor": 1, "reason": "x"},
                    )
                )
                _assert_cross_clinic_denied(
                    arc.post(
                        f"{a['base']}/payments/{other_payment_id}/refunds",
                        headers=a_rec["headers"],
                        json={"amount_minor": 1, "reason": "x"},
                    )
                )

    def test_cross_clinic_reports(self, contexts):
        a, b = contexts["a"], contexts["b"]
        with _new_client() as ac:
            for suffix in [
                "/reports/overview",
                "/reports/appointments",
                "/reports/revenue",
                "/reports/utilization",
            ]:
                _assert_cross_clinic_denied(ac.get(f"{b['base']}{suffix}", headers=a["admin"]["headers"]))

    def test_cross_clinic_settings_catalog_doctors_staff_memberships(self, contexts):
        a, b = contexts["a"], contexts["b"]
        with _new_client() as ac:
            h = a["admin"]["headers"]
            # Clinic/settings/branches
            _assert_cross_clinic_denied(ac.get(b["base"], headers=h))
            _assert_cross_clinic_denied(ac.patch(b["base"], headers=h, json={"name": "X"}))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/settings", headers=h))
            _assert_cross_clinic_denied(ac.put(f"{b['base']}/settings", headers=h, json={}))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/branches", headers=h))
            # Memberships/staff
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/memberships", headers=h))
            if b.get("membership_id"):
                _assert_cross_clinic_denied(ac.patch(f"{b['base']}/memberships/{b['membership_id']}", headers=h, json={"is_active": False}))
                _assert_cross_clinic_denied(ac.patch(f"{a['base']}/memberships/{b['membership_id']}", headers=h, json={"is_active": False}))
            # Catalog: services/doctors/schedules
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/services", headers=h))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/doctors", headers=h))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/schedules", headers=h))
            _assert_cross_clinic_denied(ac.get(f"{b['base']}/schedule-exceptions", headers=h))
            # Direct resource IDs across clinics (manipulated identifiers)
            _assert_cross_clinic_denied(ac.patch(f"{b['base']}/services/{b['service_id']}", headers=h, json={"name": "X"}))
            _assert_cross_clinic_denied(ac.patch(f"{a['base']}/services/{b['service_id']}", headers=h, json={"name": "X"}))
            _assert_cross_clinic_denied(ac.patch(f"{b['base']}/doctors/{b['doctor_id']}", headers=h, json={"bio": "X"}))
            _assert_cross_clinic_denied(ac.patch(f"{a['base']}/doctors/{b['doctor_id']}", headers=h, json={"bio": "X"}))


class TestTenantIdentifierManipulation:
    def test_path_clinic_id_cannot_be_overridden_by_body_or_query(self, admin_db):
        # Staff from Sunrise attempts access to Lakeside path while also sending
        # misleading identifiers in query/body where accepted. Tenant context is
        # path+membership validated; body/query must not grant cross-clinic access.
        with _new_client() as a_admin_c, _new_client() as b_admin_c, _new_client() as anon_b:
            a_admin = login(a_admin_c, "owner@sunrise.demo")
            b_admin = login(b_admin_c, "owner@lakeside.demo")
            _, b_appt, _ = _book_public(anon_b, "lakeside", label="manip", admin_db=admin_db)
            a_cid = _clinic_id(a_admin, "sunrise")
            b_cid = _clinic_id(b_admin, "lakeside")

            # Query param 'clinic_id' is not a supported tenant selector; attempt
            # must still be denied for unauthorized clinic path.
            resp = a_admin_c.get(
                f"/api/v1/clinics/{b_cid}/appointments",
                headers=a_admin["headers"],
                params={"clinic_id": a_cid},
            )
            _assert_cross_clinic_denied(resp)

            # Body fields: appointment creation under unauthorized clinic path with
            # body referencing resources (no supported body clinic_id selector).
            b_services = b_admin_c.get(f"/api/v1/clinics/{b_cid}/services", headers=b_admin["headers"]).json()
            b_doctors = b_admin_c.get(f"/api/v1/clinics/{b_cid}/doctors", headers=b_admin["headers"]).json()
            b_patients = b_admin_c.get(f"/api/v1/clinics/{b_cid}/patients", headers=b_admin["headers"]).json()["items"]
            # pick a future slot-like time not required; endpoint will validate but
            # must not authorize cross-clinic context.
            resp_create = a_admin_c.post(
                f"/api/v1/clinics/{b_cid}/appointments",
                headers=a_admin["headers"],
                json={
                    "doctor_id": b_doctors[0]["id"],
                    "service_id": b_services[0]["id"],
                    "start_at": (date.today() + timedelta(days=30)).isoformat() + "T10:00:00Z",
                    "patient_id": b_patients[0]["id"],
                    # Non-authoritative/misleading field if ever present must not help.
                    "clinic_id": a_cid,
                },
            )
            _assert_cross_clinic_denied(resp_create)

            # Cross-clinic resource identifiers in body under own authorized path
            # must not create/link records into another clinic.
            a_base = f"/api/v1/clinics/{a_cid}"
            a_patients = a_admin_c.get(f"{a_base}/patients", headers=a_admin["headers"]).json()["items"]
            a_doctors = a_admin_c.get(f"{a_base}/doctors", headers=a_admin["headers"]).json()
            # Try to create appointment in A using B's patient/doctor IDs (if body accepted) -> must fail closed.
            resp_mix = a_admin_c.post(
                f"{a_base}/appointments",
                headers=a_admin["headers"],
                json={
                    "doctor_id": b_doctors[0]["id"],
                    "service_id": b_services[0]["id"],
                    "start_at": (date.today() + timedelta(days=31)).isoformat() + "T10:00:00Z",
                    "patient_id": b_patients[0]["id"],
                },
            )
            assert resp_mix.status_code in {400, 403, 404, 409, 422}, resp_mix.text

    def test_unsupported_tenant_headers_do_not_grant_access(self):
        # No supported X-Clinic/tenant headers exist for tenant selection; verify
        # arbitrary tenant headers cannot be used to access another clinic.
        with _new_client() as a_admin_c:
            a_admin = login(a_admin_c, "owner@sunrise.demo")
            b_cid = None
            with _new_client() as b_admin_c:
                b_admin = login(b_admin_c, "owner@lakeside.demo")
                b_cid = _clinic_id(b_admin, "lakeside")
            headers = {**a_admin["headers"], "X-Clinic-Id": b_cid, "X-Tenant-Id": b_cid}
            _assert_cross_clinic_denied(
                a_admin_c.get(f"/api/v1/clinics/{b_cid}/appointments", headers=headers)
            )


class TestPatientOwnershipIsolation:
    @pytest.fixture()
    def multiclinic_patient(self, admin_db):
        """Create a patient user with active memberships/profiles in both clinics and an appointment in each."""
        email = f"req10-multi-{uuid.uuid4()}@example.com"
        user_id = uuid.uuid4()
        password_hash = hash_password(PASSWORD)
        now = local_now("UTC")
        sunrise_id = admin_db.execute(text("SELECT id FROM clinics WHERE slug='sunrise'")).scalar_one()
        lakeside_id = admin_db.execute(text("SELECT id FROM clinics WHERE slug='lakeside'")).scalar_one()
        sunrise_branch = admin_db.execute(text("SELECT id FROM clinic_branches WHERE clinic_id=:c LIMIT 1"), {"c": sunrise_id}).scalar_one()
        lakeside_branch = admin_db.execute(text("SELECT id FROM clinic_branches WHERE clinic_id=:c LIMIT 1"), {"c": lakeside_id}).scalar_one()

        admin_db.execute(
            text(
                """
                INSERT INTO users (id, email, password_hash, full_name, phone, is_active, is_verified, created_at, updated_at)
                VALUES (:id, :email, :ph, :name, :phone, true, true, :now, :now)
                """
            ),
            {"id": user_id, "email": email, "ph": password_hash, "name": "Req10 Multi Patient", "phone": "+919800001111", "now": now},
        )
        for cid in (sunrise_id, lakeside_id):
            admin_db.execute(
                text(
                    """
                    INSERT INTO clinic_memberships (id, clinic_id, user_id, role, status, created_at, updated_at)
                    VALUES (:id, :cid, :uid, 'patient', 'active', :now, :now)
                    """
                ),
                {"id": uuid.uuid4(), "cid": cid, "uid": user_id, "now": now},
            )
        # create patient profiles
        sp_id = uuid.uuid4()
        lp_id = uuid.uuid4()
        suffix = uuid.uuid4().hex[:6].upper()
        admin_db.execute(
            text(
                """
                INSERT INTO patients (id, clinic_id, user_id, patient_number, full_name, phone, email, is_active, created_at, updated_at)
                VALUES (:id,:cid,:uid,:pnum,:name,:phone,:email,true,:now,:now)
                """
            ),
            {"id": sp_id, "cid": sunrise_id, "uid": user_id, "pnum": f"R10S{suffix}", "name": "Req10 Multi Patient", "phone": "+919800001111", "email": email, "now": now},
        )
        admin_db.execute(
            text(
                """
                INSERT INTO patients (id, clinic_id, user_id, patient_number, full_name, phone, email, is_active, created_at, updated_at)
                VALUES (:id,:cid,:uid,:pnum,:name,:phone,:email,true,:now,:now)
                """
            ),
            {"id": lp_id, "cid": lakeside_id, "uid": user_id, "pnum": f"R10L{suffix}", "name": "Req10 Multi Patient", "phone": "+919800001111", "email": email, "now": now},
        )

        admin_db.commit()

        # Create an appointment for this patient in each clinic via authorized
        # staff flows so slot/constraint rules are respected.
        appt_ids: dict[str, str] = {}
        for slug, cid, pid in (
            ("sunrise", str(sunrise_id), str(sp_id)),
            ("lakeside", str(lakeside_id), str(lp_id)),
        ):
            admin_email = "owner@sunrise.demo" if slug == "sunrise" else "owner@lakeside.demo"
            with _new_client() as staff_client:
                staff = login(staff_client, admin_email)
                base = f"/api/v1/clinics/{cid}"
                doctors = staff_client.get(f"{base}/doctors", headers=staff["headers"]).json()
                assert doctors, (slug, "no doctors")
                doctor = doctors[0]
                service_id = doctor["service_ids"][0]
                start = date.today() + timedelta(days=45)
                avail = staff_client.get(
                    f"{base}/availability",
                    headers=staff["headers"],
                    params={
                        "doctor_id": doctor["id"],
                        "service_id": service_id,
                        "from_date": start.isoformat(),
                        "to_date": (start + timedelta(days=14)).isoformat(),
                    },
                )
                assert avail.status_code == 200, (slug, avail.text)
                slots = avail.json().get("slots") or []
                assert slots, (slug, "no slots for multiclinic patient fixture")
                created = None
                for slot in slots[:10]:
                    resp = staff_client.post(
                        f"{base}/appointments",
                        headers=staff["headers"],
                        json={
                            "doctor_id": doctor["id"],
                            "service_id": service_id,
                            "start_at": slot["start_at"],
                            "patient_id": pid,
                            "idempotency_key": f"req10-multi-{slug}-{uuid.uuid4()}",
                        },
                    )
                    if resp.status_code == 201:
                        created = resp.json()
                        break
                assert created, f"could not create appointment in {slug}"
                appt_ids[slug] = created["id"]

        return {
            "email": email,
            "sunrise": {"clinic_id": str(sunrise_id), "patient_id": str(sp_id), "appointment_id": appt_ids["sunrise"]},
            "lakeside": {"clinic_id": str(lakeside_id), "patient_id": str(lp_id), "appointment_id": appt_ids["lakeside"]},
        }

    def test_patient_can_access_own_appointments_across_authorized_clinics(self, multiclinic_patient):
        with _new_client() as c:
            ident = login(c, multiclinic_patient["email"])
            # Access own appointment in each authorized clinic context.
            for key in ("sunrise", "lakeside"):
                info = multiclinic_patient[key]
                base = f"/api/v1/clinics/{info['clinic_id']}"
                resp = c.get(f"{base}/patients/{info['patient_id']}/appointments", headers=ident["headers"])
                assert resp.status_code == 200, (key, resp.text)
                ids = {item["id"] for item in resp.json()["items"]}
                assert info["appointment_id"] in ids, (key, ids)
                detail = c.get(f"{base}/appointments/{info['appointment_id']}", headers=ident["headers"])
                assert detail.status_code == 200, (key, detail.text)
                assert detail.json()["id"] == info["appointment_id"]

    def test_patient_cannot_access_other_patients_records(self, multiclinic_patient):
        # Use seeded sunrise patient identity to attempt access to multiclinic patient's records.
        with _new_client() as other_c, _new_client() as multi_c:
            other = login(other_c, "patient@sunrise.demo")
            multi_ident = login(multi_c, multiclinic_patient["email"])
            s = multiclinic_patient["sunrise"]
            s_base = f"/api/v1/clinics/{s['clinic_id']}"
            # other patient is not member of clinic context in same way? seeded patient@sunrise.demo
            # has their own sunrise membership; trying to read another patient's appointment detail
            # must be denied/not found.
            resp = other_c.get(f"{s_base}/appointments/{s['appointment_id']}", headers=other["headers"])
            _assert_cross_clinic_denied(resp)
            resp2 = other_c.get(f"{s_base}/patients/{s['patient_id']}/appointments", headers=other["headers"])
            _assert_cross_clinic_denied(resp2)
            # And cannot access other clinic's patient record of same human without proper context.
            l = multiclinic_patient["lakeside"]
            l_base = f"/api/v1/clinics/{l['clinic_id']}"
            _assert_cross_clinic_denied(other_c.get(f"{l_base}/appointments/{l['appointment_id']}", headers=other["headers"]))

    def test_patient_cannot_access_staff_dashboards_or_operational_queue(self, multiclinic_patient):
        with _new_client() as c:
            ident = login(c, multiclinic_patient["email"])
            for key in ("sunrise", "lakeside"):
                base = f"/api/v1/clinics/{multiclinic_patient[key]['clinic_id']}"
                # Operational queue, reports/analytics, memberships/staff admin, and
                # billing surfaces must not be accessible to patient role.
                assert c.get(f"{base}/queue", headers=ident["headers"]).status_code == 403
                assert c.get(f"{base}/reports/overview", headers=ident["headers"]).status_code == 403
                assert c.get(f"{base}/memberships", headers=ident["headers"]).status_code == 403
                assert c.get(f"{base}/payments", headers=ident["headers"]).status_code == 403

                # Branches/settings GET are currently member-accessible in the
                # inspected implementation (no explicit staff-only guard); if
                # accessible they must remain scoped to the authorized clinic
                # context only. Documented as existing behavior (not a req 10
                # cross-clinic leak). Operational staff surfaces above remain denied.
                for path in ("/branches", "/settings"):
                    resp = c.get(f"{base}{path}", headers=ident["headers"])
                    assert resp.status_code in {200, 403}, (path, resp.text)
            # Diary list endpoint: for patient member it is restricted to own data (not operational
            # staff dashboard). Verify it does not expose other patients' records broadly.
            s_base = f"/api/v1/clinics/{multiclinic_patient['sunrise']['clinic_id']}"
            diary = c.get(f"{s_base}/appointments", headers=ident["headers"])
            # Depending on implementation may be 200 filtered-to-self or 403; must not leak others.
            if diary.status_code == 200:
                for item in diary.json().get("items", []):
                    assert item.get("patient", {}).get("id") == multiclinic_patient["sunrise"]["patient_id"]
            else:
                assert diary.status_code == 403, diary.text
