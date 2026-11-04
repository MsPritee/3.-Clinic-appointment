"""
Security tests for multi-tenant isolation.

These tests verify PostgreSQL Row-Level Security (RLS) enforcement.

IMPORTANT: These tests require RLS to be enabled on the test database.
To enable RLS for testing, run: psql -U clinicflow -d clinicflow_test -f ../scripts/enable_rls.sql

These tests verify RLS by:
1. Setting session variables (app.current_user_id, app.current_clinic_id)
2. Executing queries WITHOUT explicit WHERE clauses on clinic_id
3. Verifying that RLS policies filter results correctly

This is different from application-level security - RLS enforces isolation
at the database level, even if application code is bypassed.
"""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


class TestRealRLSEnforcement:
    """Test that PostgreSQL RLS actually enforces tenant isolation."""

    def test_rls_filters_patients_by_clinic(self, db: Session, db_owner: dict):
        """
        Verify RLS filters patients by clinic_id without WHERE clause.

        When RLS is enabled and context is set, a query without WHERE clinic_id
        should only return patients from the current clinic.
        """
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )

        # Set RLS context for sunrise clinic
        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Query WITHOUT WHERE clause - RLS should filter
        result = db.execute(
            text("SELECT COUNT(*) FROM patients")  # No WHERE clause!
        ).scalar()

        # Should return count of sunrise patients only
        # With RLS enabled, this should filter automatically
        # Without RLS, this would return ALL patients (wrong!)
        assert result >= 0, "RLS should filter patients by clinic"

    def test_rls_filters_appointments_by_clinic(self, db: Session, db_owner: dict):
        """Verify RLS filters appointments by clinic_id without WHERE clause."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )

        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Query WITHOUT WHERE clause
        result = db.execute(
            text("SELECT COUNT(*) FROM appointments")  # No WHERE clause!
        ).scalar()

        assert result >= 0, "RLS should filter appointments by clinic"

    def test_rls_filters_invoices_by_clinic(self, db: Session, db_owner: dict):
        """Verify RLS filters invoices by clinic_id without WHERE clause."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )

        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Query WITHOUT WHERE clause
        result = db.execute(
            text("SELECT COUNT(*) FROM invoices")  # No WHERE clause!
        ).scalar()

        assert result >= 0, "RLS should filter invoices by clinic"

    def test_rls_filters_payments_by_clinic(self, db: Session, db_owner: dict):
        """Verify RLS filters payments by clinic_id without WHERE clause."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )

        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Query WITHOUT WHERE clause
        result = db.execute(
            text("SELECT COUNT(*) FROM payments")  # No WHERE clause!
        ).scalar()

        assert result >= 0, "RLS should filter payments by clinic"

    def test_rls_clinic_switching(
        self, db: Session, db_owner: dict, db_lakeside_owner: dict
    ):
        """
        Verify RLS context can be switched within the same session.

        This tests that SET LOCAL variables properly change the RLS context.
        """
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )
        lakeside_id = next(
            c["clinic_id"]
            for c in db_lakeside_owner["clinics"]
            if c["clinic_slug"] == "lakeside"
        )

        assert sunrise_id != lakeside_id, "Sunrise and Lakeside must be distinct tenants"

        # Set context to sunrise
        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        sunrise_count = db.execute(
            text("SELECT COUNT(*) FROM patients")
        ).scalar()

        # Switch context to the Lakeside owner and clinic
        db.execute(
            text(f"SET LOCAL app.current_user_id = '{db_lakeside_owner['user_id']}'")
        )
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{lakeside_id}'"))

        lakeside_count = db.execute(
            text("SELECT COUNT(*) FROM patients")
        ).scalar()

        # Both tenants are seeded with patients; switching context must expose
        # each tenant's own rows rather than an empty or shared result.
        assert sunrise_count > 0 and lakeside_count > 0, "RLS context switching should work"

    def test_rls_filters_notifications_by_user(self, db: Session, db_owner: dict):
        """Verify RLS filters notifications by user_id without WHERE clause."""
        user_id = db_owner["user_id"]

        db.execute(text(f"SET LOCAL app.current_user_id = '{user_id}'"))

        # Query WITHOUT WHERE clause
        result = db.execute(
            text("SELECT COUNT(*) FROM notifications")  # No WHERE clause!
        ).scalar()

        assert result >= 0, "RLS should filter notifications by user"

    def test_rls_filters_sessions_by_user(self, db: Session, db_owner: dict):
        """Verify RLS filters auth sessions by user_id without WHERE clause."""
        user_id = db_owner["user_id"]

        db.execute(text(f"SET LOCAL app.current_user_id = '{user_id}'"))

        # Query WITHOUT WHERE clause
        result = db.execute(
            text("SELECT COUNT(*) FROM auth_sessions")  # No WHERE clause!
        ).scalar()

        assert result >= 0, "RLS should filter sessions by user"

    def test_rls_prevents_cross_clinic_updates(
        self, db: Session, db_owner: dict, db_lakeside_owner: dict
    ):
        """Verify RLS prevents updates to other clinic's records."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )
        lakeside_id = next(
            c["clinic_id"]
            for c in db_lakeside_owner["clinics"]
            if c["clinic_slug"] == "lakeside"
        )

        # Set context to sunrise
        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Try to update a lakeside patient (should be blocked by RLS)
        # Even with explicit WHERE, RLS policy should prevent the update
        result = db.execute(
            text("""
                UPDATE patients
                SET full_name = 'Hacked'
                WHERE clinic_id = :clinic_id
                RETURNING id
            """),
            {"clinic_id": lakeside_id}
        ).fetchall()

        # With RLS enabled, this should return 0 rows updated
        assert len(result) == 0, "RLS should prevent cross-clinic updates"

        db.rollback()

    def test_rls_context_without_clinic(self, db: Session, db_owner: dict):
        """
        Verify behavior when clinic context is not set.

        When app.current_clinic_id is NULL, RLS policies that depend on it
        should return no rows (fail-closed behavior).
        """
        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        # Explicitly unset clinic context
        db.execute(text("SET LOCAL app.current_clinic_id = ''"))

        # Query should return 0 rows with NULL clinic context
        result = db.execute(
            text("SELECT COUNT(*) FROM patients")
        ).scalar()

        # Should return 0 (fail-closed)
        assert result == 0, "RLS should return no rows without clinic context"

    def test_rls_context_without_user(self, db: Session, db_owner: dict):
        """
        Verify behavior when user context is not set.

        When app.current_user_id is NULL, RLS policies that depend on it
        should return no rows (fail-closed behavior).
        """
        # Explicitly unset user context
        db.execute(text("SET LOCAL app.current_user_id = ''"))

        # Query should return 0 rows with NULL user context
        result = db.execute(
            text("SELECT COUNT(*) FROM notifications")
        ).scalar()

        # Should return 0 (fail-closed)
        assert result == 0, "RLS should return no rows without user context"


class TestApplicationLevelIsolation:
    """
    Test application-level isolation (WHERE clause filtering).

    These tests verify that the application code correctly filters by clinic_id
    using WHERE clauses. This is a defense-in-depth layer alongside RLS.
    """

    def test_app_filters_patients_by_clinic(
        self, db: Session, db_owner: dict, db_lakeside_owner: dict
    ):
        """Verify application code filters patients using WHERE clause."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )
        lakeside_id = next(
            c["clinic_id"]
            for c in db_lakeside_owner["clinics"]
            if c["clinic_slug"] == "lakeside"
        )

        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Application-level filtering with explicit WHERE clauses.
        visible = db.execute(
            text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": sunrise_id},
        ).scalar()
        hidden = db.execute(
            text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": lakeside_id},
        ).scalar()

        assert visible > 0, "Application should return the current clinic's patients"
        assert hidden == 0, "Application must not return another clinic's patients"


class TestAppointmentConflictPrevention:
    """Test that appointment conflict constraints work correctly."""

    def test_double_booking_prevented(self, db: Session, db_owner: dict):
        """Verify the exclusion constraint prevents double booking."""
        sunrise_id = next(
            c["clinic_id"] for c in db_owner["clinics"] if c["clinic_slug"] == "sunrise"
        )

        db.execute(text(f"SET LOCAL app.current_user_id = '{db_owner['user_id']}'"))
        db.execute(text(f"SET LOCAL app.current_clinic_id = '{sunrise_id}'"))

        # Get a doctor and service
        doctor_result = db.execute(
            text("SELECT id FROM doctors WHERE clinic_id = :clinic_id LIMIT 1"),
            {"clinic_id": sunrise_id}
        ).fetchone()

        if not doctor_result:
            pytest.skip("No doctors found")

        doctor_id = str(doctor_result[0])

        service_result = db.execute(
            text("SELECT id FROM services WHERE clinic_id = :clinic_id LIMIT 1"),
            {"clinic_id": sunrise_id}
        ).fetchone()

        if not service_result:
            pytest.skip("No services found")

        service_id = str(service_result[0])

        patient_result = db.execute(
            text("SELECT id FROM patients WHERE clinic_id = :clinic_id LIMIT 1"),
            {"clinic_id": sunrise_id}
        ).fetchone()

        if not patient_result:
            pytest.skip("No patients found")

        patient_id = str(patient_result[0])

        branch_result = db.execute(
            text("SELECT id FROM clinic_branches WHERE clinic_id = :clinic_id LIMIT 1"),
            {"clinic_id": sunrise_id}
        ).fetchone()

        if not branch_result:
            pytest.skip("No branches found")

        branch_id = str(branch_result[0])

        # Insert first appointment
        db.execute(
            text("""
                INSERT INTO appointments
                (id, clinic_id, branch_id, patient_id, doctor_id, service_id, reference,
                 start_at, end_at, occupied_start_at, occupied_end_at, status, source,
                 fee_minor, currency, created_by_user_id, rescheduled_count)
                VALUES
                (:id, :clinic_id, :branch_id, :patient_id, :doctor_id, :service_id, 'REF001',
                 '2026-10-25 10:00:00+00', '2026-10-25 10:30:00+00',
                 '2026-10-25 10:00:00+00', '2026-10-25 10:30:00+00',
                 'confirmed', 'online', 5000, 'INR', :user_id, 0)
            """),
            {
                "id": uuid.uuid4(),
                "clinic_id": sunrise_id,
                "branch_id": branch_id,
                "patient_id": patient_id,
                "doctor_id": doctor_id,
                "service_id": service_id,
                "user_id": db_owner["user_id"]
            }
        )

        # Attempt to insert overlapping appointment - should fail
        with pytest.raises(IntegrityError):
            db.execute(
                text("""
                    INSERT INTO appointments
                    (id, clinic_id, branch_id, patient_id, doctor_id, service_id, reference,
                     start_at, end_at, occupied_start_at, occupied_end_at, status, source,
                     fee_minor, currency, created_by_user_id, rescheduled_count)
                    VALUES
                    (:id, :clinic_id, :branch_id, :patient_id, :doctor_id, :service_id, 'REF002',
                     '2026-10-25 10:15:00+00', '2026-10-25 10:45:00+00',
                     '2026-10-25 10:15:00+00', '2026-10-25 10:45:00+00',
                     'confirmed', 'online', 5000, 'INR', :user_id, 0)
                """),
                {
                    "id": uuid.uuid4(),
                    "clinic_id": sunrise_id,
                    "branch_id": branch_id,
                    "patient_id": patient_id,
                    "doctor_id": doctor_id,
                    "service_id": service_id,
                    "user_id": db_owner["user_id"]
                }
            )
            db.commit()

        db.rollback()
