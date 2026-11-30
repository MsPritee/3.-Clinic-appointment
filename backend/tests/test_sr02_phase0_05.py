"""SR-02 Phase 0, slice 0.5: the user-security GUC is not authorization.

These tests run against the real disposable database with the real credentials.
They prove:

* setting ``app.allow_user_security_update='on'`` from the ordinary runtime
  credential does not authorize a protected-column update (test N9);
* every protected ``users`` column is denied to a runtime caller that both
  forges the tenant context and sets the legacy flag;
* the application helper ``allow_user_security_updates()`` is likewise not
  authorization on the runtime credential;
* the dedicated auth login role has no ``users`` privilege, so the gated flag
  is not a usable bypass even for that principal;
* the runtime login cannot become ``clinicflow_auth`` via ``SET ROLE`` or
  ``SET SESSION AUTHORIZATION``;
* the legitimate paths still work: F2 ``auth_record_login`` (definer branch),
  the full ``authenticate()`` login flow, ordinary profile updates, and the
  migration/admin bypass.

Review record: docs/security/SR02_PHASE0_SLICE_0_5.md.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import allow_user_security_updates
from app.services.auth import authenticate
from tests import conftest

OWNER = "owner@sunrise.demo"
PROTECTED_ASSIGNMENTS = (
    "password_hash = 'sr02-phase05-not-a-real-hash'",
    "is_verified = false",
    "is_active = false",
    "email = 'phase05-escalated@example.com'",
    "last_login_at = now()",
    "id = gen_random_uuid()",
)


def _user_id(admin_db: Session, email: str = OWNER) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _set_context(db: Session, user_id: uuid.UUID) -> None:
    db.rollback()
    db.execute(
        text("SELECT set_config('app.current_user_id', :value, true)"),
        {"value": str(user_id)},
    )


def _set_flag(db: Session) -> None:
    db.execute(
        text("SELECT set_config('app.allow_user_security_update', 'on', true)")
    )


def _assert_42501(exc: DBAPIError) -> None:
    assert getattr(exc.orig, "sqlstate", None) == "42501", str(exc)


class TestCallerFlagIsNotAuthorization:
    @pytest.mark.parametrize("assignment", PROTECTED_ASSIGNMENTS)
    def test_runtime_flag_does_not_authorize_protected_columns(
        self, db: Session, admin_db: Session, assignment: str
    ) -> None:
        user_id = _user_id(admin_db)
        # Forge the tenant context too: Phase 1 closes that hole, but 0.5 must
        # already refuse the protected write on its own.
        _set_context(db, user_id)
        _set_flag(db)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(f"UPDATE users SET {assignment} WHERE id = :user_id"),
                {"user_id": user_id},
            )

        _assert_42501(exc.value)
        db.rollback()

    def test_flagged_password_takeover_is_impossible(
        self, client, db: Session, admin_db: Session
    ) -> None:
        attacker_password = "SR02-Phase05-Attacker-Pass!"
        user_id = _user_id(admin_db)
        _set_context(db, user_id)
        _set_flag(db)

        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("UPDATE users SET password_hash = :hash WHERE id = :user_id"),
                {"hash": hash_password(attacker_password), "user_id": user_id},
            )
        _assert_42501(exc.value)
        db.rollback()

        rejected = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": attacker_password},
        )
        assert rejected.status_code == 401, rejected.text

        accepted = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": conftest.PASSWORD},
        )
        assert accepted.status_code == 200, accepted.text

    def test_application_helper_is_not_authorization(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        _set_context(db, user_id)

        with pytest.raises(DBAPIError) as exc:
            with allow_user_security_updates(db):
                db.execute(
                    text("UPDATE users SET password_hash = 'sr02-phase05' WHERE id = :user_id"),
                    {"user_id": user_id},
                )

        _assert_42501(exc.value)
        db.rollback()

    def test_auth_principal_cannot_use_the_gated_flag(
        self, auth_db: Session, admin_db: Session
    ) -> None:
        """The auth login role has no table access, so the gate is not usable."""
        user_id = _user_id(admin_db)
        _set_flag(auth_db)

        with pytest.raises(DBAPIError) as exc:
            auth_db.execute(
                text("UPDATE users SET password_hash = 'sr02-phase05' WHERE id = :user_id"),
                {"user_id": user_id},
            )

        _assert_42501(exc.value)
        auth_db.rollback()

    def test_runtime_cannot_become_the_auth_role(self, db: Session, auth_role: str) -> None:
        assert db.execute(
            text("SELECT pg_has_role(current_user, :role, 'MEMBER')"),
            {"role": auth_role},
        ).scalar_one() is False

        with pytest.raises(DBAPIError) as exc:
            db.execute(text("SET ROLE clinicflow_auth"))
        _assert_42501(exc.value)
        db.rollback()

        with pytest.raises(DBAPIError) as exc:
            db.execute(text("SET SESSION AUTHORIZATION clinicflow_auth"))
        _assert_42501(exc.value)
        db.rollback()

    def test_flag_does_not_survive_the_failed_transaction(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        _set_context(db, user_id)
        _set_flag(db)

        with pytest.raises(DBAPIError):
            db.execute(
                text("UPDATE users SET is_verified = NOT is_verified WHERE id = :user_id"),
                {"user_id": user_id},
            )

        db.rollback()
        value = db.execute(
            text("SELECT current_setting('app.allow_user_security_update', true)")
        ).scalar_one_or_none()
        assert value in (None, ""), "The transaction-local flag must not survive rollback"


class TestLegitimateFlowsStillWork:
    def test_f2_definer_updates_last_login(self, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        _set_context(auth_db, user_id)

        # Even with the legacy flag set, F2 succeeds because it runs as the
        # reviewed definer and only touches last_login_at.
        _set_flag(auth_db)
        auth_db.execute(text("SELECT app.auth_record_login(:user_id)"), {"user_id": user_id})
        auth_db.commit()

        value = admin_db.execute(
            text("SELECT last_login_at FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
        assert value is not None
        auth_db.rollback()

    def test_authenticate_records_login(self, db: Session, admin_db: Session) -> None:
        identity = authenticate(db, OWNER, conftest.PASSWORD)
        row = admin_db.execute(
            text("SELECT email, last_login_at FROM users WHERE id = :u"),
            {"u": identity.user_id},
        ).mappings().one()
        assert row["email"] == OWNER
        assert row["last_login_at"] is not None
        db.rollback()

    def test_ordinary_profile_update_still_works(
        self, db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        _set_context(db, user_id)

        updated = db.execute(
            text(
                "UPDATE users SET full_name = 'Sunrise Owner', phone = '+91 99999 00000' "
                "WHERE id = :user_id RETURNING id"
            ),
            {"user_id": user_id},
        ).fetchall()

        assert len(updated) == 1
        db.rollback()

    def test_migration_role_bypasses_without_the_flag(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db)

        updated = admin_db.execute(
            text(
                "UPDATE users SET is_verified = NOT is_verified "
                "WHERE id = :user_id RETURNING id"
            ),
            {"user_id": user_id},
        ).fetchall()

        assert len(updated) == 1
        admin_db.rollback()


class TestGuardCatalog:
    def test_guard_is_invoker_with_principal_gate(self, admin_db: Session) -> None:
        row = admin_db.execute(
            text(
                """
                SELECT p.prosrc, p.prosecdef, p.proconfig
                FROM pg_catalog.pg_proc p
                WHERE p.pronamespace = 'app'::regnamespace
                  AND p.proname = 'guard_user_security_columns'
                """
            )
        ).one()
        source, security_definer, proconfig = row

        assert security_definer is False, "the guard must stay SECURITY INVOKER"
        assert proconfig is not None and "search_path=pg_catalog, public" in proconfig
        assert "session_user = 'clinicflow_auth'" in source
        assert "current_user = 'clinicflow_definer'" in source

    def test_guard_trigger_is_enabled(self, admin_db: Session) -> None:
        enabled = admin_db.execute(
            text(
                """
                SELECT tgenabled FROM pg_catalog.pg_trigger
                WHERE tgname = 'users_guard_security_columns'
                  AND tgrelid = 'public.users'::regclass
                """
            )
        ).scalar_one_or_none()
        assert enabled in {"O", "A"}

    def test_credentials_keep_their_users_privileges(
        self, admin_db: Session, auth_role: str, platform_role: str
    ) -> None:
        # OD-10/F25: runtime keeps UPDATE on users for non-protected profile
        # fields; protected columns are guarded by the trigger. Auth and platform
        # credentials must not gain UPDATE.
        assert admin_db.execute(
            text("SELECT has_table_privilege('clinicflow_app', 'public.users', 'UPDATE')")
        ).scalar_one() is True
        assert admin_db.execute(
            text("SELECT has_table_privilege(:role, 'public.users', 'UPDATE')"),
            {"role": auth_role},
        ).scalar_one() is False
        assert admin_db.execute(
            text("SELECT has_table_privilege(:role, 'public.users', 'UPDATE')"),
            {"role": platform_role},
        ).scalar_one() is False

    def test_auth_role_has_no_column_grants(self, admin_db: Session, auth_role: str) -> None:
        count = admin_db.execute(
            text(
                "SELECT count(*) FROM information_schema.role_column_grants "
                "WHERE grantee = :role"
            ),
            {"role": auth_role},
        ).scalar_one()
        assert count == 0
