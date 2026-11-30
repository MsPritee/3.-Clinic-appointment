"""Stage 2 — self-escalation authorization tests.

These tests exercise the database boundary directly with the restricted runtime
role (``db`` fixture). They prove that an ordinary user cannot change
security-sensitive ``users`` columns, grant themselves a staff role or
platform-admin status, or write memberships in another clinic, while the
legitimate admin and account-management flows still work.

API-level negative tests are blocked until the request-scoped context work
(Stage 3/4); this module covers the DB-level enforcement that Stage 2 adds.

Review record: ``docs/security/STAGE2_SELF_ESCALATION_AUDIT.md``.
"""

import secrets
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.security import hash_token, utcnow
from app.db.session import allow_user_security_updates
from app.services.auth import authenticate

PASSWORD = "DemoPass123!"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _user_id(admin_db: Session, email: str) -> str:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return str(value)


def _clinic_id(admin_db: Session, slug: str) -> str:
    value = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = :slug"), {"slug": slug}
    ).scalar_one()
    return str(value)


def _set_context(db: Session, user_id: str | None = None, clinic_id: str | None = None) -> None:
    if user_id is not None:
        db.execute(
            text("SELECT set_config('app.current_user_id', :value, true)"),
            {"value": user_id},
        )
    if clinic_id is not None:
        db.execute(
            text("SELECT set_config('app.current_clinic_id', :value, true)"),
            {"value": clinic_id},
        )


def _sqlstate(exc: DBAPIError) -> str | None:
    orig = exc.orig
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def _establish_trusted_context(
    db: Session, auth_db: Session, admin_db: Session, user_id: str
) -> uuid.UUID:
    """Create a real auth session proof and establish the A2.0 ledger context.

    The clinic-admin helper now derives identity from ``app.trusted_user_id()``;
    GUC-only setup cannot exercise it. This adds a stronger setup, not a weaker
    assertion. Returns the created session id for test cleanup.
    """
    raw_token = f"a21a-{uuid.uuid4().hex}"
    context_raw = secrets.token_urlsafe(32)
    password_hash = admin_db.execute(
        text("SELECT password_hash FROM users WHERE id = :u"), {"u": user_id}
    ).scalar_one()
    row = (
        auth_db.execute(
            text(
                "SELECT session_id FROM app.auth_create_session("
                ":u, :th, :ctx, :pw, :exp, :ua, :ip)"
            ),
            {
                "u": user_id,
                "th": hash_token(raw_token),
                "ctx": context_raw,
                "pw": password_hash,
                "exp": utcnow() + timedelta(days=1),
                "ua": "pytest-a21a",
                "ip": None,
            },
        )
        .mappings()
        .one()
    )
    auth_db.commit()
    sid = uuid.UUID(str(row["session_id"]))
    db.execute(
        text("SELECT app.begin_request_context(:s, :c, :n)"),
        {"s": sid, "c": context_raw, "n": secrets.token_urlsafe(16)},
    )
    db.commit()
    return sid


def _cleanup_session(admin_db: Session, sid: uuid.UUID) -> None:
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


# ---------------------------------------------------------------------------
# users: security-sensitive columns
# ---------------------------------------------------------------------------


class TestSensitiveUserColumns:
    @pytest.mark.parametrize(
        "assignment",
        [
            "is_active = false",
            "is_verified = false",
            "password_hash = 'not-a-real-hash'",
            "email = 'escalated@example.com'",
            "last_login_at = now()",
            "id = gen_random_uuid()",
        ],
    )
    def test_self_cannot_change_sensitive_user_columns(
        self, db: Session, auth_db: Session, admin_db: Session, assignment: str
    ) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        # users_update_self now reads app.trusted_user_id() (Group 1), so a real
        # proof-bound ledger context is required for the guard trigger to be reached.
        sid = _establish_trusted_context(db, auth_db, admin_db, user_id)

        try:
            with pytest.raises(DBAPIError) as exc:
                db.execute(
                    text(f"UPDATE users SET {assignment} WHERE id = :user_id"),
                    {"user_id": user_id},
                )

            assert _sqlstate(exc.value) == "42501", (
                f"Expected permission error for {assignment!r}, got {exc.value!r}"
            )
        finally:
            db.rollback()
            _cleanup_session(admin_db, sid)

    def test_self_can_update_profile_fields(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        # Genuine trusted context so users_update_self permits the row to be updated.
        sid = _establish_trusted_context(db, auth_db, admin_db, user_id)

        try:
            updated = db.execute(
                text(
                    """
                    UPDATE users
                    SET full_name = 'Sunrise Owner', phone = '+91 99999 00000'
                    WHERE id = :user_id
                    RETURNING id
                    """
                ),
                {"user_id": user_id},
            ).fetchall()

            assert len(updated) == 1, "Ordinary profile updates must remain allowed"
        finally:
            db.rollback()
            _cleanup_session(admin_db, sid)

    def test_flagged_auth_update_is_denied(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        """The legacy application flag is not authorization (SR-02 Phase 0.5)."""
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sid = _establish_trusted_context(db, auth_db, admin_db, user_id)

        try:
            with pytest.raises(DBAPIError) as exc:
                with allow_user_security_updates(db):
                    db.execute(
                        text("UPDATE users SET last_login_at = now() WHERE id = :user_id"),
                        {"user_id": user_id},
                    )

            assert _sqlstate(exc.value) == "42501", (
                "A runtime caller must not gain protected-column access by setting the flag"
            )
        finally:
            db.rollback()
            _cleanup_session(admin_db, sid)

    def test_authenticate_flow_updates_last_login(self, db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        _set_context(db, user_id=user_id)

        identity = authenticate(db, "owner@sunrise.demo", PASSWORD)
        last_login = admin_db.execute(
            text("SELECT last_login_at FROM users WHERE id = :u"), {"u": identity.user_id}
        ).scalar_one()
        assert last_login is not None
        db.rollback()

    def test_migrator_can_update_sensitive_columns_without_flag(
        self, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")

        updated = admin_db.execute(
            text("UPDATE users SET is_verified = NOT is_verified WHERE id = :user_id RETURNING id"),
            {"user_id": user_id},
        ).fetchall()

        assert len(updated) == 1, "The migration/seed role must bypass the guard trigger"
        admin_db.rollback()


# ---------------------------------------------------------------------------
# clinic_memberships: role and clinic boundary
# ---------------------------------------------------------------------------


class TestMembershipEscalation:
    def test_user_cannot_promote_self_to_clinic_admin(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "reception@sunrise.demo")
        clinic_id = _clinic_id(admin_db, "sunrise")
        _set_context(db, user_id=user_id, clinic_id=clinic_id)

        result = db.execute(
            text(
                """
                UPDATE clinic_memberships
                SET role = 'clinic_admin'
                WHERE user_id = :user_id AND clinic_id = :clinic_id
                RETURNING id
                """
            ),
            {"user_id": user_id, "clinic_id": clinic_id},
        ).fetchall()

        assert result == [], "A non-admin must not be able to promote themselves"
        db.rollback()

    def test_user_cannot_insert_self_as_staff(self, db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "platform@clinicflow.dev")
        clinic_id = _clinic_id(admin_db, "lakeside")
        _set_context(db, user_id=user_id, clinic_id=clinic_id)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    """
                    INSERT INTO clinic_memberships (id, clinic_id, user_id, role, status)
                    VALUES (:id, :clinic_id, :user_id, 'clinic_admin', 'active')
                    """
                ),
                {"id": uuid.uuid4(), "clinic_id": clinic_id, "user_id": user_id},
            )

        assert "row-level security" in str(exc.value).lower()
        db.rollback()

    def test_user_can_self_enroll_as_patient(self, db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "patient@sunrise.demo")
        clinic_id = _clinic_id(admin_db, "lakeside")
        _set_context(db, user_id=user_id)

        db.execute(
            text(
                """
                INSERT INTO clinic_memberships (id, clinic_id, user_id, role, status)
                VALUES (:id, :clinic_id, :user_id, 'patient', 'active')
                """
            ),
            {"id": uuid.uuid4(), "clinic_id": clinic_id, "user_id": user_id},
        )

        count = db.execute(
            text(
                """
                SELECT COUNT(*) FROM clinic_memberships
                WHERE clinic_id = :clinic_id AND user_id = :user_id AND role = 'patient'
                """
            ),
            {"clinic_id": clinic_id, "user_id": user_id},
        ).scalar_one()
        assert count == 1, "Self-service patient enrollment must remain allowed"
        db.rollback()

    def test_admin_can_insert_staff_in_own_clinic(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        admin_id = _user_id(admin_db, "owner@sunrise.demo")
        staff_id = _user_id(admin_db, "owner@lakeside.demo")
        clinic_id = _clinic_id(admin_db, "sunrise")
        sid = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        sid2 = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        _set_context(db, clinic_id=clinic_id)

        db.execute(
            text(
                """
                INSERT INTO clinic_memberships (id, clinic_id, user_id, role, status)
                VALUES (:id, :clinic_id, :user_id, 'receptionist', 'active')
                """
            ),
            {"id": uuid.uuid4(), "clinic_id": clinic_id, "user_id": staff_id},
        )

        count = db.execute(
            text(
                """
                SELECT COUNT(*) FROM clinic_memberships
                WHERE clinic_id = :clinic_id AND user_id = :user_id
                """
            ),
            {"clinic_id": clinic_id, "user_id": staff_id},
        ).scalar_one()
        assert count == 1, "Clinic admins must still be able to add staff"
        db.rollback()
        _cleanup_session(admin_db, sid)
        _cleanup_session(admin_db, sid2)

    def test_admin_can_update_staff_status_in_own_clinic(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        admin_id = _user_id(admin_db, "owner@sunrise.demo")
        staff_id = _user_id(admin_db, "reception@sunrise.demo")
        clinic_id = _clinic_id(admin_db, "sunrise")
        sid = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        sid2 = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        _set_context(db, clinic_id=clinic_id)

        updated = db.execute(
            text(
                """
                UPDATE clinic_memberships
                SET status = 'inactive'
                WHERE user_id = :user_id AND clinic_id = :clinic_id
                RETURNING id
                """
            ),
            {"user_id": staff_id, "clinic_id": clinic_id},
        ).fetchall()

        assert len(updated) == 1, "Clinic admins must still manage staff status"
        db.rollback()
        _cleanup_session(admin_db, sid)
        _cleanup_session(admin_db, sid2)

    def test_admin_cannot_insert_membership_in_other_clinic(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        admin_id = _user_id(admin_db, "owner@sunrise.demo")
        staff_id = _user_id(admin_db, "dr.rao@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")
        lakeside_id = _clinic_id(admin_db, "lakeside")
        sid = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        sid2 = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        _set_context(db, clinic_id=sunrise_id)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    """
                    INSERT INTO clinic_memberships (id, clinic_id, user_id, role, status)
                    VALUES (:id, :clinic_id, :user_id, 'doctor', 'active')
                    """
                ),
                {"id": uuid.uuid4(), "clinic_id": lakeside_id, "user_id": staff_id},
            )

        assert "row-level security" in str(exc.value).lower()
        db.rollback()
        _cleanup_session(admin_db, sid)
        _cleanup_session(admin_db, sid2)

    def test_admin_cannot_update_membership_in_other_clinic(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        admin_id = _user_id(admin_db, "owner@sunrise.demo")
        other_user_id = _user_id(admin_db, "owner@lakeside.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")
        lakeside_id = _clinic_id(admin_db, "lakeside")
        sid = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        sid2 = _establish_trusted_context(db, auth_db, admin_db, admin_id)
        _set_context(db, clinic_id=sunrise_id)

        updated = db.execute(
            text(
                """
                UPDATE clinic_memberships
                SET status = 'inactive'
                WHERE user_id = :user_id AND clinic_id = :clinic_id
                RETURNING id
                """
            ),
            {"user_id": other_user_id, "clinic_id": lakeside_id},
        ).fetchall()

        assert updated == [], "Cross-clinic membership writes must be blocked"
        db.rollback()
        _cleanup_session(admin_db, sid)
        _cleanup_session(admin_db, sid2)


# ---------------------------------------------------------------------------
# platform_admins: no app-role writes
# ---------------------------------------------------------------------------


class TestPlatformAdminEscalation:
    def test_user_cannot_grant_self_platform_admin(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "reception@sunrise.demo")
        _set_context(db, user_id=user_id)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("INSERT INTO platform_admins (id, user_id) VALUES (:id, :user_id)"),
                {"id": uuid.uuid4(), "user_id": user_id},
            )

        # Stage 4a revokes INSERT on platform_admins at the grant level (R3), so
        # the write can now fail before the RLS policy is evaluated. Either
        # denial preserves the Stage 2 invariant: the app role cannot self-grant.
        message = str(exc.value).lower()
        assert (
            "row-level security" in message
            or "permission denied for table platform_admins" in message
        )
        db.rollback()

    def test_clinic_admin_cannot_grant_platform_admin(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        clinic_id = _clinic_id(admin_db, "sunrise")
        _set_context(db, user_id=user_id, clinic_id=clinic_id)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("INSERT INTO platform_admins (id, user_id) VALUES (:id, :user_id)"),
                {"id": uuid.uuid4(), "user_id": user_id},
            )

        message = str(exc.value).lower()
        assert (
            "row-level security" in message
            or "permission denied for table platform_admins" in message
        )
        db.rollback()


# ---------------------------------------------------------------------------
# Helper function and catalog invariants
# ---------------------------------------------------------------------------


class TestStage2Catalog:
    def test_clinic_admin_helper_matches_membership(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        owner_id = _user_id(admin_db, "owner@sunrise.demo")
        reception_id = _user_id(admin_db, "reception@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")
        lakeside_id = _clinic_id(admin_db, "lakeside")

        owner_sid = _establish_trusted_context(db, auth_db, admin_db, owner_id)
        _set_context(db, clinic_id=sunrise_id)
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:clinic_id)"),
                {"clinic_id": sunrise_id},
            ).scalar_one()
            is True
        )
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:clinic_id)"),
                {"clinic_id": lakeside_id},
            ).scalar_one()
            is False
        )

        reception_sid = _establish_trusted_context(db, auth_db, admin_db, reception_id)
        # Forge the caller-settable GUC to the clinic owner while the ledger still
        # identifies the receptionist: the helper must stay false.
        _set_context(db, user_id=owner_id, clinic_id=sunrise_id)
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:clinic_id)"),
                {"clinic_id": sunrise_id},
            ).scalar_one()
            is False
        )
        db.rollback()
        _cleanup_session(admin_db, owner_sid)
        _cleanup_session(admin_db, reception_sid)

    def test_helper_fails_closed_without_or_expired_trusted_context(
        self, db: Session, admin_db: Session, auth_db: Session
    ) -> None:
        owner_id = _user_id(admin_db, "owner@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")

        # No ledger row at all: fail closed even with a forged GUC.
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        _set_context(db, user_id=owner_id, clinic_id=sunrise_id)
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:c)"), {"c": sunrise_id}
            ).scalar_one()
            is False
        )

        sid = _establish_trusted_context(db, auth_db, admin_db, owner_id)
        sid2 = _establish_trusted_context(db, auth_db, admin_db, owner_id)
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:c)"), {"c": sunrise_id}
            ).scalar_one()
            is True
        )
        # Expire the ledger row on the very backend that answers the helper call.
        pid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
        admin_db.execute(
            text(
                "UPDATE app_private.request_context "
                "SET created_at = now() - interval '2 minutes', "
                "expires_at = now() - interval '1 minute' "
                "WHERE backend_pid = :p"
            ),
            {"p": pid},
        )
        admin_db.commit()
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:c)"), {"c": sunrise_id}
            ).scalar_one()
            is False
        )
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        _cleanup_session(admin_db, sid)
        _cleanup_session(admin_db, sid2)

    def test_public_context_cannot_be_used_as_staff_identity(
        self, db: Session, admin_db: Session
    ) -> None:
        sunrise_id = _clinic_id(admin_db, "sunrise")
        db.execute(
            text("SELECT app.begin_public_context(:c, :n)"),
            {"c": sunrise_id, "n": secrets.token_urlsafe(16)},
        )
        db.commit()
        db.execute(
            text("SELECT app.begin_public_context(:c, :n)"),
            {"c": sunrise_id, "n": secrets.token_urlsafe(16)},
        )
        db.commit()
        assert (
            db.execute(
                text("SELECT app.is_active_clinic_admin(:c)"), {"c": sunrise_id}
            ).scalar_one()
            is False
        )
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()

    def test_helper_owner_bypasses_rls(self, admin_db: Session) -> None:
        row = admin_db.execute(
            text(
                """
                SELECT r.rolsuper OR r.rolbypassrls
                FROM pg_proc p
                JOIN pg_roles r ON r.oid = p.proowner
                WHERE p.pronamespace = 'app'::regnamespace
                  AND p.proname = 'is_active_clinic_admin'
                """
            )
        ).scalar_one_or_none()
        assert row is True, (
            "app.is_active_clinic_admin must be owned by a superuser/BYPASSRLS role; "
            "otherwise its read of clinic_memberships recurses under RLS"
        )

    def test_membership_policies_are_split(self, db: Session) -> None:
        rows = db.execute(
            text(
                """
                SELECT policyname, cmd FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'clinic_memberships'
                ORDER BY policyname
                """
            )
        ).fetchall()
        assert dict(rows) == {
            "membership_select": "SELECT",
            "membership_insert": "INSERT",
            "membership_update": "UPDATE",
            "membership_delete": "DELETE",
        }

    def test_platform_admins_has_no_app_policy_or_select(self, db: Session) -> None:
        rows = db.execute(
            text(
                """
                SELECT policyname, cmd FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'platform_admins'
                """
            )
        ).fetchall()
        assert rows == []

        grants = db.execute(
            text(
                """
                SELECT privilege_type FROM information_schema.role_table_grants
                WHERE grantee = 'clinicflow_app' AND table_name = 'platform_admins'
                """
            )
        ).fetchall()
        assert grants == []

    def test_users_guard_trigger_enabled(self, db: Session) -> None:
        value = db.execute(
            text(
                """
                SELECT tgenabled FROM pg_trigger
                WHERE tgname = 'users_guard_security_columns'
                  AND tgrelid = 'users'::regclass
                """
            )
        ).scalar_one_or_none()
        assert value in {"O", "A"}, "The users security-column guard trigger must be enabled"

    def test_security_update_flag_is_not_left_on(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sid = _establish_trusted_context(db, auth_db, admin_db, user_id)

        try:
            with pytest.raises(DBAPIError):
                with allow_user_security_updates(db):
                    db.execute(
                        text("UPDATE users SET last_login_at = now() WHERE id = :user_id"),
                        {"user_id": user_id},
                    )

            db.rollback()
            value = db.execute(
                text("SELECT current_setting('app.allow_user_security_update', true)")
            ).scalar_one_or_none()
            assert value in (None, ""), (
                "A transaction-local security flag must not survive the failed attempt"
            )
        finally:
            db.rollback()
            _cleanup_session(admin_db, sid)
