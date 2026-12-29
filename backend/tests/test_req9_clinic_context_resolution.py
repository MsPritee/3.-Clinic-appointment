"""Req 9: non-leaking private clinic-context resolution.

Covers identical external 404 behavior for nonexistent/unauthorized clinic
contexts at the private resolution boundary, proof that trusted tenant/RLS
context is established only after successful validation, and preservation of
in-clinic authorization/public behavior.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.core.errors import NotFoundError
from app.main import app
from app.models.clinic import ClinicMembership
from app.models.enums import MembershipStatus
from app.services import tenancy
from app.services.auth import user_by_id
from tests.conftest import clinic_base, login

NOT_FOUND_BODY = {
    "error": {
        "code": "NOT_FOUND",
        "message": "The requested resource was not found.",
        "details": {},
    }
}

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


def _new_client() -> TestClient:
    return TestClient(app)


class TestClinicContextResolutionNonLeaking:
    def test_authorized_active_member_succeeds(self):
        with _new_client() as c:
            owner = login(c, "owner@sunrise.demo")
            base = clinic_base(owner, "sunrise")
            resp = c.get(f"{base}/services", headers=owner["headers"])
            assert resp.status_code == 200, resp.text
            assert isinstance(resp.json(), list)

    def test_nonexistent_and_nonmember_responses_are_indistinguishable(self, admin_db):
        with _new_client() as c:
            owner = login(c, "owner@sunrise.demo")
            lakeside_id = admin_db.execute(
                text("SELECT id FROM clinics WHERE slug = 'lakeside'")
            ).scalar_one()

            nonmember = c.get(
                f"/api/v1/clinics/{lakeside_id}/services", headers=owner["headers"]
            )
            nonexistent = c.get(
                f"/api/v1/clinics/{uuid.uuid4()}/services", headers=owner["headers"]
            )

            assert nonmember.status_code == 404, nonmember.text
            assert nonexistent.status_code == 404, nonexistent.text
            assert nonmember.json() == NOT_FOUND_BODY
            assert nonexistent.json() == NOT_FOUND_BODY
            assert nonmember.json() == nonexistent.json()

    def test_clinic_a_user_requesting_clinic_b_private_context_is_non_leaking(self, admin_db):
        with _new_client() as c:
            owner_a = login(c, "owner@sunrise.demo")
            clinic_b = admin_db.execute(
                text("SELECT id FROM clinics WHERE slug = 'lakeside'")
            ).scalar_one()
            resp = c.get(f"/api/v1/clinics/{clinic_b}/appointments", headers=owner_a["headers"])
            assert resp.status_code == 404, resp.text
            assert resp.json() == NOT_FOUND_BODY

    def test_inactive_membership_is_non_leaking(self, admin_db):
        # Revoke Sunrise owner's membership temporarily; response must match
        # nonexistent/non-member and not reveal membership state.
        membership_id = admin_db.execute(
            text(
                """
                SELECT cm.id
                FROM clinic_memberships cm
                JOIN users u ON u.id = cm.user_id
                JOIN clinics c ON c.id = cm.clinic_id
                WHERE u.email = 'owner@sunrise.demo' AND c.slug = 'sunrise'
                """
            )
        ).scalar_one()
        original = admin_db.execute(
            text("SELECT status FROM clinic_memberships WHERE id = :id"), {"id": membership_id}
        ).scalar_one()
        try:
            admin_db.execute(
                text("UPDATE clinic_memberships SET status = 'inactive' WHERE id = :id"),
                {"id": membership_id},
            )
            admin_db.commit()

            with _new_client() as c:
                owner = login(c, "owner@sunrise.demo")
                sunrise_id = admin_db.execute(
                    text("SELECT id FROM clinics WHERE slug = 'sunrise'")
                ).scalar_one()
                inactive = c.get(
                    f"/api/v1/clinics/{sunrise_id}/services", headers=owner["headers"]
                )
                nonexistent = c.get(
                    f"/api/v1/clinics/{uuid.uuid4()}/services", headers=owner["headers"]
                )
                assert inactive.status_code == 404, inactive.text
                assert inactive.json() == NOT_FOUND_BODY
                assert inactive.json() == nonexistent.json()
        finally:
            admin_db.execute(
                text("UPDATE clinic_memberships SET status = :status WHERE id = :id"),
                {"status": original, "id": membership_id},
            )
            admin_db.commit()

    def test_unauthenticated_request_preserves_auth_contract(self):
        with _new_client() as c:
            # No token -> authentication boundary rejects before/independent of
            # clinic-context resolution normalization.
            resp = c.get("/api/v1/clinics/00000000-0000-0000-0000-000000000000/services")
            assert resp.status_code == 401, resp.text


class TestTrustedContextEstablishedOnlyAfterValidation:
    def test_resolve_clinic_sets_context_only_on_success(self, admin_db, monkeypatch):
        calls: list[uuid.UUID] = []

        def fake_set(db, clinic_id):
            calls.append(clinic_id)
            return None

        monkeypatch.setattr(tenancy, "set_clinic_context", fake_set)

        owner = user_by_id(
            admin_db,
            admin_db.execute(text("SELECT id FROM users WHERE email = 'owner@sunrise.demo'")).scalar_one(),
        )
        sunrise_id = admin_db.execute(text("SELECT id FROM clinics WHERE slug = 'sunrise'")).scalar_one()
        lakeside_id = admin_db.execute(text("SELECT id FROM clinics WHERE slug = 'lakeside'")).scalar_one()

        # Unauthorized/nonexistent must not establish trusted clinic context.
        for bad_id in (lakeside_id, uuid.uuid4()):
            calls.clear()
            try:
                tenancy.resolve_clinic(admin_db, owner, bad_id)
                assert False, "expected NotFoundError"
            except NotFoundError:
                pass
            assert calls == [], f"context set for unauthorized clinic {bad_id}"

        # Authorized active member establishes context exactly for validated clinic.
        calls.clear()
        ctx = tenancy.resolve_clinic(admin_db, owner, sunrise_id)
        assert ctx.clinic_id == sunrise_id
        assert calls == [sunrise_id]

    def test_inactive_membership_does_not_set_context(self, admin_db, monkeypatch):
        calls: list[uuid.UUID] = []

        def fake_set(db, clinic_id):
            calls.append(clinic_id)
            return None

        monkeypatch.setattr(tenancy, "set_clinic_context", fake_set)

        # Temporarily mark membership inactive and attempt resolve.
        membership_id = admin_db.execute(
            text(
                """
                SELECT cm.id
                FROM clinic_memberships cm
                JOIN users u ON u.id = cm.user_id
                JOIN clinics c ON c.id = cm.clinic_id
                WHERE u.email = 'owner@sunrise.demo' AND c.slug = 'sunrise'
                """
            )
        ).scalar_one()
        original = admin_db.execute(
            text("SELECT status FROM clinic_memberships WHERE id = :id"), {"id": membership_id}
        ).scalar_one()
        owner = user_by_id(
            admin_db,
            admin_db.execute(text("SELECT id FROM users WHERE email = 'owner@sunrise.demo'")).scalar_one(),
        )
        sunrise_id = admin_db.execute(text("SELECT id FROM clinics WHERE slug = 'sunrise'")).scalar_one()
        try:
            admin_db.execute(
                text("UPDATE clinic_memberships SET status = 'inactive' WHERE id = :id"),
                {"id": membership_id},
            )
            admin_db.commit()
            calls.clear()
            try:
                tenancy.resolve_clinic(admin_db, owner, sunrise_id)
                assert False, "expected NotFoundError"
            except NotFoundError:
                pass
            assert calls == []
        finally:
            admin_db.execute(
                text("UPDATE clinic_memberships SET status = :status WHERE id = :id"),
                {"status": original, "id": membership_id},
            )
            admin_db.commit()


class TestInClinicRolesAndPublicBehaviorPreserved:
    def test_role_restrictions_inside_authorized_clinic_unchanged(self):
        with _new_client() as c:
            reception = login(c, "reception@sunrise.demo")
            base = clinic_base(reception, "sunrise")
            # Receptionist cannot update clinic settings (existing in-clinic role restriction).
            resp = c.put(
                f"{base}/settings",
                headers=reception["headers"],
                json={"slot_granularity_minutes": 30},
            )
            assert resp.status_code == 403, resp.text

        with _new_client() as c2:
            patient = login(c2, "patient@sunrise.demo")
            # Queue is staff-only within authorized clinic context for patient member behavior;
            # patient accessing own authorized clinic must not bypass role checks.
            # (If not a member this would be 404; as member, role restriction applies.)
            base = clinic_base(patient, "sunrise")
            q = c2.get(f"{base}/queue", headers=patient["headers"])
            assert q.status_code == 403, q.text

    def test_public_directory_profiles_availability_booking_unchanged(self, admin_db):
        with _new_client() as anon:
            listing = anon.get("/api/v1/public/clinics")
            assert listing.status_code == 200, listing.text
            slugs = {c["slug"] for c in listing.json()}
            assert {"sunrise", "lakeside"} <= slugs

            detail = anon.get("/api/v1/public/clinics/sunrise")
            assert detail.status_code == 200, detail.text
            doctor = detail.json()["doctors"][0]
            service_id = doctor["service_ids"][0]

            from datetime import date, timedelta

            start = date.today() + timedelta(days=40)
            avail = anon.get(
                "/api/v1/public/clinics/sunrise/availability",
                params={
                    "doctor_id": doctor["id"],
                    "service_id": service_id,
                    "from_date": start.isoformat(),
                    "to_date": (start + timedelta(days=7)).isoformat(),
                },
            )
            assert avail.status_code == 200, avail.text
            slots = avail.json().get("slots") or []
            assert slots

            booking = anon.post(
                "/api/v1/public/clinics/sunrise/book",
                json={
                    "doctor_id": doctor["id"],
                    "service_id": service_id,
                    "start_at": slots[0]["start_at"],
                    "patient_name": "Req9 Public Patient",
                    "phone": "+919900001234",
                    "email": f"req9-public-{uuid.uuid4()}@example.com",
                    "idempotency_key": f"req9-{uuid.uuid4()}",
                },
            )
            assert booking.status_code == 201, booking.text
            body = booking.json()
            assert set(body) == MINIMAL_BOOKING_FIELDS
            assert body["clinic_name"] == detail.json()["name"]
            clinic_id = admin_db.execute(
                text(
                    """
                    SELECT clinic_id FROM appointments
                    WHERE clinic_id = :clinic_id AND reference = :reference
                    """
                ),
                {"clinic_id": detail.json()["id"], "reference": body["reference"]},
            ).scalar_one()
            assert str(clinic_id) == detail.json()["id"]
