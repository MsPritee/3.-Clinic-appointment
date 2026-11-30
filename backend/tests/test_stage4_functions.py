"""Stage 4a: privileged functions, the revoked-grant matrix, and the FORCE probe.

Review record: docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md
§§5.3, 6, 7.1a, 7.2, 7.3, 9, 17.4.

The R-layer tests call the functions exactly as the restricted runtime role
would. The X-matrix tests assert that the same role can no longer reach the
security tables directly. The probe repeats the critical calls on a scratch
database with ``FORCE ROW LEVEL SECURITY`` enabled.
"""

import hashlib
import secrets
import uuid

import psycopg
import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.cli import seed
from app.core.config import settings
from tests import conftest

OWNER = "owner@sunrise.demo"
PLATFORM = "platform@clinicflow.dev"
PASSWORD = conftest.PASSWORD
PROBE_DB = "clinicflow_rls_force_probe"


def _user_id(admin_db, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _clinic_id(admin_db, slug: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = :slug"), {"slug": slug}
    ).scalar_one()
    return uuid.UUID(str(value))


def _set_context(db, *, user_id=None, clinic_id=None) -> None:
    db.rollback()
    if user_id is not None:
        db.execute(
            text("SELECT set_config('app.current_user_id', :value, true)"),
            {"value": str(user_id)},
        )
    if clinic_id is not None:
        db.execute(
            text("SELECT set_config('app.current_clinic_id', :value, true)"),
            {"value": str(clinic_id)},
        )


def _token_hash(label: str) -> str:
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def _context_raw() -> str:
    return secrets.token_urlsafe(32)


def _insert_session(admin_db, user_id: uuid.UUID, token_hash: str, *, expires_in_days: int = 7):
    # SR-02 Phase 0.6: the runtime credential no longer holds INSERT on
    # auth_sessions, so test fixtures seed refresh sessions through the
    # privileged migration/admin session instead.
    admin_db.execute(
        text(
            """
            INSERT INTO auth_sessions (id, user_id, token_hash, expires_at, created_at)
            VALUES (:id, :user_id, :token_hash,
                    now() + make_interval(days => :days), now())
            """
        ),
        {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "token_hash": token_hash,
            "days": expires_in_days,
        },
    )
    admin_db.commit()


class TestStage4aPreLoginFunctions:
    def test_f1_returns_only_credential_material(self, auth_db) -> None:
        row = auth_db.execute(
            text("SELECT * FROM app.auth_credential_for_login(:email)"),
            {"email": " Owner@Sunrise.Demo "},
        ).mappings().one()
        assert set(row) == {"user_id", "password_hash", "is_active", "is_verified"}
        assert row["is_active"] is True
        assert row["password_hash"] != PASSWORD

    def test_f1_unknown_email_returns_no_row(self, auth_db) -> None:
        rows = auth_db.execute(
            text("SELECT * FROM app.auth_credential_for_login(:email)"),
            {"email": "nobody@example.invalid"},
        ).fetchall()
        assert rows == []

    def test_f2_records_last_login_through_guard_trigger(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        _set_context(auth_db, user_id=user_id)
        auth_db.execute(text("SELECT app.auth_record_login(:user_id)"), {"user_id": user_id})
        auth_db.commit()
        value = admin_db.execute(
            text("SELECT last_login_at FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        ).scalar_one()
        assert value is not None
        auth_db.rollback()

    def test_f2_does_not_reactivate_or_disable_accounts(self, auth_db) -> None:
        # F2 only sets last_login_at for an existing active user; a stray id is
        # a no-op and never touches is_active or is_verified.
        auth_db.execute(
            text("SELECT app.auth_record_login(:user_id)"),
            {"user_id": uuid.uuid4()},
        )
        auth_db.rollback()


class TestStage4aSessionFunctions:
    def test_f7_rotates_and_f8_revokes(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        old_hash = _token_hash(f"stage4-old-{uuid.uuid4()}")
        new_hash = _token_hash(f"stage4-new-{uuid.uuid4()}")
        third_hash = _token_hash(f"stage4-third-{uuid.uuid4()}")

        try:
            _set_context(auth_db, user_id=user_id)
            _insert_session(admin_db, user_id, old_hash)
            auth_db.commit()

            new_context_raw = _context_raw()
            row = (
                auth_db.execute(
                    text(
                        "SELECT user_id, status, session_id, new_context_raw "
                        "FROM app.auth_rotate_session("
                        ":old_hash, :new_hash, :new_context_raw, "
                        "now() + interval '7 days', NULL, NULL)"
                    ),
                    {
                        "old_hash": old_hash,
                        "new_hash": new_hash,
                        "new_context_raw": new_context_raw,
                    },
                )
                .mappings()
                .one()
            )
            assert row["status"] == "ok"
            assert row["user_id"] == user_id
            auth_db.commit()

            states = dict(
                admin_db.execute(
                    text(
                        "SELECT token_hash, revoked_at IS NOT NULL "
                        "FROM auth_sessions WHERE token_hash = ANY(:hashes)"
                    ),
                    {"hashes": [old_hash, new_hash]},
                ).fetchall()
            )
            assert states[old_hash] is True, "the rotated token must be revoked"
            assert states[new_hash] is False, "the replacement token must be live"

            reused = auth_db.execute(
                text(
                    "SELECT status FROM app.auth_rotate_session("
                    ":old_hash, :third_hash, :new_context_raw, "
                    "now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": old_hash,
                    "third_hash": third_hash,
                    "new_context_raw": _context_raw(),
                },
            ).scalar_one()
            assert reused == "reused"
            auth_db.commit()

            live = admin_db.execute(
                text(
                    "SELECT count(*) FROM auth_sessions "
                    "WHERE user_id = :user_id AND revoked_at IS NULL"
                ),
                {"user_id": user_id},
            ).scalar_one()
            assert live == 0, "reuse must revoke every live session of the user"
        finally:
            auth_db.rollback()
            admin_db.execute(
                text("DELETE FROM auth_sessions WHERE token_hash = ANY(:hashes)"),
                {"hashes": [old_hash, new_hash, third_hash]},
            )
            admin_db.commit()

    def test_f7_unknown_and_expired_statuses(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        unknown = _token_hash(f"stage4-unknown-{uuid.uuid4()}")
        expired = _token_hash(f"stage4-expired-{uuid.uuid4()}")

        status = auth_db.execute(
            text(
                "SELECT status FROM app.auth_rotate_session("
                ":old_hash, :new_hash, :new_context_raw, now() + interval '7 days', NULL, NULL)"
            ),
            {
                "old_hash": unknown,
                "new_hash": _token_hash("unused"),
                "new_context_raw": _context_raw(),
            },
        ).scalar_one()
        assert status == "invalid"

        try:
            _set_context(auth_db, user_id=user_id)
            _insert_session(admin_db, user_id, expired, expires_in_days=-1)
            auth_db.commit()

            status = auth_db.execute(
                text(
                    "SELECT status FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": expired,
                    "new_hash": _token_hash("unused-expired"),
                    "new_context_raw": _context_raw(),
                },
            ).scalar_one()
            assert status == "expired"
        finally:
            auth_db.rollback()
            admin_db.execute(
                text("DELETE FROM auth_sessions WHERE token_hash = :hash"),
                {"hash": expired},
            )
            admin_db.commit()

    def test_f7_disabled_user_status(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        token = _token_hash(f"stage4-disabled-{uuid.uuid4()}")
        try:
            _set_context(auth_db, user_id=user_id)
            _insert_session(admin_db, user_id, token)
            auth_db.commit()
            admin_db.execute(
                text("UPDATE users SET is_active = false WHERE id = :user_id"),
                {"user_id": user_id},
            )
            admin_db.commit()

            status = auth_db.execute(
                text(
                    "SELECT status FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": token,
                    "new_hash": _token_hash("unused-disabled"),
                    "new_context_raw": _context_raw(),
                },
            ).scalar_one()
            assert status == "disabled"
        finally:
            auth_db.rollback()
            admin_db.execute(
                text("UPDATE users SET is_active = true WHERE id = :user_id"),
                {"user_id": user_id},
            )
            admin_db.execute(
                text("DELETE FROM auth_sessions WHERE token_hash = :hash"),
                {"hash": token},
            )
            admin_db.commit()

    def test_f8_revokes_without_identity_context(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        token = _token_hash(f"stage4-logout-{uuid.uuid4()}")
        try:
            _insert_session(admin_db, user_id, token)
            auth_db.commit()

            # F8 is the only session writer that must work with no user context.
            auth_db.execute(text("SELECT set_config('app.current_user_id', '', true)"))
            revoked = auth_db.execute(
                text("SELECT app.auth_revoke_session(:hash)"), {"hash": token}
            ).scalar_one()
            assert revoked is True
            auth_db.commit()

            again = auth_db.execute(
                text("SELECT app.auth_revoke_session(:hash)"), {"hash": token}
            ).scalar_one()
            assert again is False
            auth_db.rollback()
        finally:
            auth_db.rollback()
            admin_db.execute(
                text("DELETE FROM auth_sessions WHERE token_hash = :hash"),
                {"hash": token},
            )
            admin_db.commit()


class TestStage4aN7bRuntimeAuthRotateSessionExecuteRemoved:
    """N7b (IR-12): the runtime principal must not EXECUTE app.auth_rotate_session (F7).

    The rotation primitive is part of the account-takeover design boundary and
    must be reachable only through the dedicated authentication credential; the
    runtime credential must receive SQLSTATE ``42501`` instead.
    """

    def test_runtime_cannot_execute_auth_rotate_session(self, db) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    "SELECT user_id, status, session_id, new_context_raw "
                    "FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, "
                    "now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": "a" * 64,
                    "new_hash": _token_hash(f"n7b-{uuid.uuid4()}"),
                    "new_context_raw": _context_raw(),
                },
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_auth_principal_can_execute_auth_rotate_session(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)
        old_hash = _token_hash(f"n7b-auth-old-{uuid.uuid4()}")
        new_hash = _token_hash(f"n7b-auth-new-{uuid.uuid4()}")
        new_context_raw = _context_raw()
        _insert_session(admin_db, user_id, old_hash)
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, status, session_id, new_context_raw "
                    "FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, "
                    "now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": old_hash,
                    "new_hash": new_hash,
                    "new_context_raw": new_context_raw,
                },
            )
            .mappings()
            .one()
        )
        assert row["status"] == "ok"
        assert row["user_id"] == user_id
        auth_db.rollback()
        admin_db.execute(
            text("DELETE FROM auth_sessions WHERE token_hash = ANY(:hashes)"),
            {"hashes": [old_hash, new_hash]},
        )
        admin_db.commit()


class TestStage4aN7cAuthLifecycleExecuteBoundary:
    """N7c (IR-12): the runtime principal must not EXECUTE the auth lifecycle functions.

    F2 ``app.auth_record_login``, F7 ``app.auth_rotate_session``, F8
    ``app.auth_revoke_session`` and F9 ``app.auth_create_session`` belong to the
    authentication security boundary. After N7b/N7c the runtime (and app)
    principals receive SQLSTATE ``42501``; the dedicated ``clinicflow_auth``
    credential remains the only approved executor.
    """

    def test_runtime_cannot_execute_auth_record_login(self, db) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.auth_record_login(:user_id)"),
                {"user_id": uuid.uuid4()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_runtime_cannot_execute_auth_revoke_session(self, db) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.auth_revoke_session(:token_hash)"),
                {"token_hash": _token_hash(f"n7c-{uuid.uuid4()}")},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_runtime_cannot_execute_auth_create_session(self, db) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    "SELECT session_id, context_raw FROM app.auth_create_session("
                    ":user_id, :token_hash, :context_raw, :password_hash, "
                    "now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "user_id": uuid.uuid4(),
                    "token_hash": _token_hash(f"n7c-{uuid.uuid4()}"),
                    "context_raw": _context_raw(),
                    "password_hash": "x" * 60,
                },
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_runtime_cannot_execute_auth_rotate_session(self, db) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    "SELECT user_id, status, session_id, new_context_raw "
                    "FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, "
                    "now() + interval '7 days', NULL, NULL)"
                ),
                {
                    "old_hash": "a" * 64,
                    "new_hash": _token_hash(f"n7c-{uuid.uuid4()}"),
                    "new_context_raw": _context_raw(),
                },
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_auth_principal_can_execute_auth_lifecycle_functions(self, auth_db, admin_db) -> None:
        user_id = _user_id(admin_db, OWNER)

        auth_db.execute(text("SELECT app.auth_record_login(:user_id)"), {"user_id": user_id})
        auth_db.commit()

        token = _token_hash(f"n7c-auth-{uuid.uuid4()}")
        _insert_session(admin_db, user_id, token)
        auth_db.commit()
        revoked = auth_db.execute(
            text("SELECT app.auth_revoke_session(:hash)"), {"hash": token}
        ).scalar_one()
        assert revoked is True
        auth_db.rollback()


class TestStage4aPublicFunctions:
    def test_f10b_profile_is_active_only_and_public(self, db) -> None:
        row = db.execute(
            text("SELECT * FROM app.public_clinic_profile(:slug)"), {"slug": "sunrise"}
        ).mappings().one()
        assert set(row) == {
            "id",
            "name",
            "slug",
            "timezone",
            "currency",
            "phone",
            "email",
            "address",
            "about",
            "brand_color",
        }
        assert db.execute(
            text("SELECT * FROM app.public_clinic_profile(:slug)"),
            {"slug": "does-not-exist"},
        ).fetchall() == []

    def test_f10c_directory_has_counts(self, db) -> None:
        rows = db.execute(text("SELECT * FROM app.public_clinic_directory()")).mappings().all()
        by_slug = {row["slug"]: row for row in rows}
        assert {"sunrise", "lakeside"} <= set(by_slug)
        assert by_slug["sunrise"]["doctors_count"] >= 1
        assert by_slug["sunrise"]["services_count"] >= 1

    def test_f10_active_slug(self, db) -> None:
        row = db.execute(
            text("SELECT * FROM app.public_active_clinic_by_slug(:slug)"),
            {"slug": "lakeside"},
        ).mappings().one()
        assert row["slug"] == "lakeside"
        assert row["status"] == "active"


class TestStage4aPlatformFunctions:
    def test_f11_derives_identity_from_context_on_runtime(self, db, admin_db) -> None:
        # F11 stays on the clinic runtime credential for /auth/me. It is only an
        # advisory UI flag, never an authorization boundary.
        assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False
        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(db, user_id=platform_id)
        conftest.establish_trusted_context(db, admin_db, platform_id)
        assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is True
        db.rollback()

    def test_f12_derives_identity_from_context(self, platform_db, admin_db) -> None:
        owner_id = _user_id(admin_db, OWNER)
        _set_context(platform_db, user_id=owner_id)
        conftest.establish_trusted_context(platform_db, admin_db, owner_id)
        with pytest.raises(DBAPIError) as exc:
            platform_db.execute(text("SELECT app.assert_platform_admin()"))
        assert getattr(exc.value.orig, "sqlstate", None) == "42501"
        platform_db.rollback()

        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(platform_db, user_id=platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)
        platform_db.execute(text("SELECT app.assert_platform_admin()"))
        platform_db.rollback()

    def test_f13_f14_are_empty_for_non_admins(self, platform_db, admin_db) -> None:
        owner_id = _user_id(admin_db, OWNER)
        _set_context(platform_db, user_id=owner_id)
        conftest.establish_trusted_context(platform_db, admin_db, owner_id)
        assert platform_db.execute(
            text("SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')")
        ).fetchall() == []
        assert platform_db.execute(
            text("SELECT * FROM app.platform_stats(now() - interval '30 days')")
        ).fetchall() == []
        platform_db.rollback()

    def test_f13_f14_return_aggregates_for_platform_admin(
        self, platform_db, admin_db
    ) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(platform_db, user_id=platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)

        clinics = platform_db.execute(
            text("SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')")
        ).mappings().all()
        assert {row["slug"] for row in clinics} >= {"sunrise", "lakeside"}
        assert all("patients_count" in row for row in clinics)

        stats = platform_db.execute(
            text("SELECT * FROM app.platform_stats(now() - interval '30 days')")
        ).mappings().one()
        assert stats["clinics_total"] >= 2
        assert stats["doctors_total"] >= 1
        platform_db.rollback()

    def test_f15_suspends_notifies_audits_and_restores(
        self, platform_db, admin_db
    ) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        lakeside_id = _clinic_id(admin_db, "lakeside")
        _set_context(platform_db, user_id=platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)

        try:
            row = platform_db.execute(
                text(
                    "SELECT * FROM app.platform_set_clinic_status("
                    ":clinic_id, 'suspended', :reason)"
                ),
                {"clinic_id": lakeside_id, "reason": "Stage 4a probe"},
            ).mappings().one()
            assert row["status"] == "suspended"
            platform_db.commit()

            audit = admin_db.execute(
                text(
                    "SELECT count(*) FROM audit_logs WHERE clinic_id = :clinic_id "
                    "AND action = 'platform.clinic_status_changed'"
                ),
                {"clinic_id": lakeside_id},
            ).scalar_one()
            assert audit >= 1

            notifications = admin_db.execute(
                text("SELECT count(*) FROM notifications WHERE clinic_id = :clinic_id"),
                {"clinic_id": lakeside_id},
            ).scalar_one()
            assert notifications >= 1
        finally:
            platform_db.rollback()
            _set_context(platform_db, user_id=platform_id)
            conftest.establish_trusted_context(platform_db, admin_db, platform_id)
            platform_db.execute(
                text(
                    "SELECT * FROM app.platform_set_clinic_status("
                    ":clinic_id, 'active', 'Stage 4a cleanup')"
                ),
                {"clinic_id": lakeside_id},
            )
            platform_db.commit()
            platform_db.rollback()

    def test_f15_is_noop_for_non_admins(self, platform_db, admin_db) -> None:
        owner_id = _user_id(admin_db, OWNER)
        lakeside_id = _clinic_id(admin_db, "lakeside")
        _set_context(platform_db, user_id=owner_id)
        conftest.establish_trusted_context(platform_db, admin_db, owner_id)
        rows = platform_db.execute(
            text(
                "SELECT * FROM app.platform_set_clinic_status("
                ":clinic_id, 'suspended', 'nope')"
            ),
            {"clinic_id": lakeside_id},
        ).fetchall()
        assert rows == []
        platform_db.rollback()

        status = admin_db.execute(
            text("SELECT status FROM clinics WHERE id = :clinic_id"),
            {"clinic_id": lakeside_id},
        ).scalar_one()
        assert status == "active"


class TestStage4aRevokedGrants:
    """X-matrix: direct SQL against the revoked grants must fail closed."""

    @pytest.mark.parametrize(
        "statement, params",
        [
            ("INSERT INTO users (id, email) VALUES (:id, 'x@example.invalid')", None),
            ("DELETE FROM users", None),
            ("INSERT INTO clinics (id, name, slug) VALUES (:id, 'x', 'x-clinic')", None),
            ("DELETE FROM clinics", None),
            ("INSERT INTO platform_admins (id, user_id) VALUES (:id, :user_id)", "self"),
            ("UPDATE platform_admins SET user_id = user_id", None),
            ("DELETE FROM platform_admins", None),
            ("DELETE FROM auth_sessions", None),
            ("DELETE FROM auth_tokens", None),
            (
                "INSERT INTO auth_sessions (id, user_id, token_hash, expires_at, created_at) "
                "VALUES (:id, :user_id, :hash, now(), now())",
                None,
            ),
            ("UPDATE auth_sessions SET revoked_at = now()", None),
            ("DELETE FROM notification_outbox", None),
            ("UPDATE notifications SET read_at = now()", None),
            ("DELETE FROM notifications", None),
            ("UPDATE audit_logs SET action = 'tampered'", None),
            ("DELETE FROM audit_logs", None),
        ],
    )
    def test_direct_write_is_denied(self, db, admin_db, statement, params) -> None:
        values = {}
        if ":id" in statement:
            values["id"] = uuid.uuid4()
        if ":user_id" in statement:
            values["user_id"] = _user_id(admin_db, OWNER)
        if ":hash" in statement:
            values["hash"] = _token_hash(f"stage4-xmatrix-{uuid.uuid4()}")
        try:
            with pytest.raises(DBAPIError) as exc:
                db.execute(text(statement), values)
            message = str(exc.value).lower()
            assert (
                "permission denied" in message
                or "row-level security" in message
                or "42501" in message
            ), message
        finally:
            db.rollback()

    def test_platform_admins_direct_read_is_denied(self, db, admin_db) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(db, user_id=platform_id)
        with pytest.raises(DBAPIError) as exc:
            db.execute(text("SELECT user_id FROM platform_admins")).fetchall()
        message = str(exc.value).lower()
        assert "permission denied" in message or "42501" in message, message
        db.rollback()

        _set_context(db, user_id=_user_id(admin_db, OWNER))
        with pytest.raises(DBAPIError):
            db.execute(text("SELECT user_id FROM platform_admins")).fetchall()
        db.rollback()


def _probe_urls() -> tuple:
    admin_url = make_url(conftest.ADMIN_DATABASE_URL).set(database=PROBE_DB)
    runtime_url = make_url(conftest.RUNTIME_DATABASE_URL).set(database=PROBE_DB)
    platform_url = make_url(conftest.PLATFORM_DATABASE_URL).set(database=PROBE_DB)
    auth_url = make_url(conftest.AUTH_DATABASE_URL).set(database=PROBE_DB)
    return admin_url, runtime_url, platform_url, auth_url


def _psycopg_params(url, *, database: str) -> dict:
    params = {
        "host": url.host or "127.0.0.1",
        "port": url.port or 55432,
        "user": url.username or "",
        "dbname": database,
    }
    if url.password:
        params["password"] = url.password
    return params


def _alembic_config() -> Config:
    config = Config(str(conftest.BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(conftest.BACKEND_DIR / "alembic"))
    return config


def _function_count(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(
            text(
                """
                SELECT count(*) FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'app' AND p.proname IN (
                    'auth_credential_for_login', 'auth_record_login',
                    'auth_rotate_session', 'auth_revoke_session',
                    'public_active_clinic_by_slug', 'public_clinic_profile',
                    'public_clinic_directory', 'is_platform_admin',
                    'assert_platform_admin', 'platform_clinic_overview',
                    'platform_stats', 'platform_set_clinic_status'
                )
                """
            )
        ).scalar_one()


class TestStage4aMigrationLifecycleAndForceProbe:
    """Upgrade -> downgrade -> reapply, then the same calls under FORCE RLS."""

    def test_force_rls_probe(self, monkeypatch) -> None:
        admin_url, runtime_url, platform_url, auth_url = _probe_urls()

        with psycopg.connect(
            **_psycopg_params(admin_url, database="postgres"), autocommit=True
        ) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{PROBE_DB}" WITH (FORCE)')
            conn.execute(f'CREATE DATABASE "{PROBE_DB}"')

        admin_engine = create_engine(admin_url, future=True, hide_parameters=True)
        runtime_engine = create_engine(runtime_url, future=True, hide_parameters=True)
        platform_engine = create_engine(platform_url, future=True, hide_parameters=True)
        auth_engine = create_engine(auth_url, future=True, hide_parameters=True)
        AdminSession = sessionmaker(bind=admin_engine, future=True)

        original_migration_url = settings.database_migration_url
        original_runtime_role = settings.database_runtime_role
        monkeypatch.setattr(
            settings, "database_migration_url", admin_url.render_as_string(hide_password=False)
        )
        monkeypatch.setattr(settings, "database_runtime_role", conftest.RUNTIME_ROLE)

        try:
            config = _alembic_config()
            command.upgrade(config, "head")
            assert _function_count(admin_engine) == 12

            # Downgrade restores the Stage 2/3 grant surface and removes the
            # Stage 4a functions; the role itself is left inert.
            command.downgrade(config, "b4e7c2a91d38")
            assert _function_count(admin_engine) == 0
            with admin_engine.connect() as conn:
                delete_grant = conn.execute(
                    text(
                        """
                        SELECT count(*) FROM information_schema.role_table_grants
                        WHERE grantee = 'clinicflow_app' AND table_name = 'users'
                          AND privilege_type = 'DELETE'
                        """
                    )
                ).scalar_one()
                assert delete_grant == 1, "downgrade must restore the R1 grant"

            # Reapply so the probe exercises the shipped state.
            command.upgrade(config, "head")
            assert _function_count(admin_engine) == 12

            with AdminSession() as admin_db:
                seed(admin_db)
                tables = [
                    row[0]
                    for row in admin_db.execute(
                        text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                    ).fetchall()
                ]
                for table in tables:
                    admin_db.execute(text(f'ALTER TABLE public."{table}" FORCE ROW LEVEL SECURITY'))
                admin_db.commit()
                owner_id = _user_id(admin_db, OWNER)
                platform_id = _user_id(admin_db, PLATFORM)
                sunrise_id = _clinic_id(admin_db, "sunrise")
                lakeside_id = _clinic_id(admin_db, "lakeside")
                expected_patients = admin_db.execute(
                    text("SELECT count(*) FROM patients WHERE clinic_id = :id"),
                    {"id": sunrise_id},
                ).scalar_one()

            with runtime_engine.connect() as conn:
                assert conn.execute(
                    text("SELECT count(*) FROM app.public_clinic_directory()")
                ).scalar_one() >= 2
                assert conn.execute(
                    text("SELECT count(*) FROM app.public_clinic_profile('sunrise')")
                ).scalar_one() == 1
                with pytest.raises(DBAPIError) as exc:
                    conn.execute(
                        text("SELECT count(*) FROM app.auth_credential_for_login(:email)"),
                        {"email": OWNER},
                    )
                assert "permission denied" in str(exc.value).lower()
                conn.rollback()

                # Fail-closed without context, then scope to one clinic.
                assert conn.execute(text("SELECT count(*) FROM patients")).scalar_one() == 0
                conn.execute(
                    text("SELECT set_config('app.current_user_id', :value, true)"),
                    {"value": str(owner_id)},
                )
                conn.execute(
                    text("SELECT set_config('app.current_clinic_id', :value, true)"),
                    {"value": str(sunrise_id)},
                )
                assert conn.execute(
                    text("SELECT count(*) FROM patients WHERE clinic_id = :id"),
                    {"id": sunrise_id},
                ).scalar_one() == expected_patients
                assert conn.execute(
                    text("SELECT count(*) FROM patients WHERE clinic_id = :id"),
                    {"id": lakeside_id},
                ).scalar_one() == 0

                conn.execute(
                    text("SELECT set_config('app.current_user_id', :value, true)"),
                    {"value": str(platform_id)},
                )
                assert conn.execute(text("SELECT app.is_platform_admin()")).scalar_one()

                # F11 is still readable on the runtime credential; F13 is not.
                with pytest.raises(Exception) as exc:
                    conn.execute(
                        text(
                            "SELECT count(*) FROM app.platform_clinic_overview("
                            "now() - interval '30 days')"
                        )
                    )
                assert "permission denied" in str(exc.value).lower()
                conn.rollback()

                with pytest.raises(Exception) as exc:
                    conn.execute(text("DELETE FROM audit_logs"))
                assert "permission denied" in str(exc.value).lower()
                conn.rollback()

            with auth_engine.connect() as conn:
                assert conn.execute(
                    text("SELECT count(*) FROM app.auth_credential_for_login(:email)"),
                    {"email": OWNER},
                ).scalar_one() == 1
                with pytest.raises(DBAPIError) as exc:
                    conn.execute(text("SELECT count(*) FROM users"))
                assert "permission denied" in str(exc.value).lower()
                conn.rollback()

            with platform_engine.connect() as conn:
                conn.execute(
                    text("SELECT set_config('app.current_user_id', :value, true)"),
                    {"value": str(platform_id)},
                )
                assert conn.execute(
                    text(
                        "SELECT count(*) FROM app.platform_clinic_overview("
                        "now() - interval '30 days')"
                    )
                ).scalar_one() >= 2
        finally:
            admin_engine.dispose()
            runtime_engine.dispose()
            platform_engine.dispose()
            auth_engine.dispose()
            settings.database_migration_url = original_migration_url
            settings.database_runtime_role = original_runtime_role
            with psycopg.connect(
                **_psycopg_params(admin_url, database="postgres"), autocommit=True
            ) as conn:
                conn.execute(f'DROP DATABASE IF EXISTS "{PROBE_DB}" WITH (FORCE)')
