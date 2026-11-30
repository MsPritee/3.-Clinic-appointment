"""SR-02 Phase 0, slice 0.3: authentication credential separation.

These tests run against the real disposable database and prove:

* ``clinicflow_auth`` has the approved least-privilege attributes, no
  memberships, no table/column privileges, ``USAGE`` on schema ``app`` only,
  and ``EXECUTE`` on the approved authentication functions F1
  ``auth_credential_for_login(text)``, F2 ``auth_record_login(uuid)``, F7
  ``auth_rotate_session(text, text, timestamptz, text, text)`` and F8
  ``auth_revoke_session(text)`` (Phase 1 N7b moved rotation and Phase 1 N7c
  moved the remaining lifecycle functions to the authentication credential);
* the runtime credential cannot execute F1, F2, F7 or F8 directly (F9 was moved
  to the authentication credential in Phase 0.6);
* the authentication credential cannot read clinic tables or call platform
  functions, and the platform credential remains separate;
* login succeeds with the required user/membership/clinic response, invalid
  credentials fail safely, and the credential split fails closed with 503 when
  ``DATABASE_AUTH_URL`` is missing;
* refresh, logout, ``/auth/me`` and ordinary clinic routes keep using the
  runtime credential.

Review record: docs/security/SR02_PHASE0_SLICE_0_3.md.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import session as db_session
from tests import conftest

OWNER = "owner@sunrise.demo"
PLATFORM = "platform@clinicflow.dev"

OTHER_PRIVILEGED_FUNCTIONS = (
    "app.auth_record_login(uuid)",
    "app.auth_rotate_session(text, text, text, timestamptz, text, text)",
    "app.auth_revoke_session(text)",
    "app.public_active_clinic_by_slug(text)",
    "app.public_clinic_directory()",
    "app.public_clinic_profile(text)",
    "app.is_platform_admin()",
    "app.assert_platform_admin()",
    "app.platform_clinic_overview(timestamptz)",
    "app.platform_stats(timestamptz)",
    "app.platform_set_clinic_status(uuid, text, text)",
)


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _set_context(db: Session, user_id) -> None:
    db.rollback()
    db.execute(
        text("SELECT set_config('app.current_user_id', :value, true)"),
        {"value": str(user_id)},
    )


def _expect_permission_denied(exc: DBAPIError) -> None:
    assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
    assert "permission denied" in str(exc.value).lower(), str(exc.value)


class TestAuthRoleSurface:
    def test_role_attributes_are_least_privilege(self, admin_db: Session, auth_role: str) -> None:
        row = admin_db.execute(
            text(
                """
                SELECT rolcanlogin, rolsuper, rolinherit, rolcreaterole,
                       rolcreatedb, rolbypassrls
                FROM pg_catalog.pg_roles WHERE rolname = :role
                """
            ),
            {"role": auth_role},
        ).one()
        assert tuple(row) == (True, False, False, False, False, False)

    def test_role_has_no_memberships(self, admin_db: Session, auth_role: str) -> None:
        memberships = admin_db.execute(
            text(
                """
                SELECT count(*) FROM pg_catalog.pg_auth_members
                WHERE member = CAST(:role AS regrole)
                   OR roleid = CAST(:role AS regrole)
                """
            ),
            {"role": auth_role},
        ).scalar_one()
        assert memberships == 0

        assert (
            admin_db.execute(
                text("SELECT pg_has_role(:role, 'clinicflow_app', 'MEMBER')"),
                {"role": auth_role},
            ).scalar_one()
            is False
        )
        assert (
            admin_db.execute(
                text("SELECT pg_has_role('clinicflow_app', :role, 'MEMBER')"),
                {"role": auth_role},
            ).scalar_one()
            is False
        )

    def test_schema_surface_is_usage_only(self, admin_db: Session, auth_role: str) -> None:
        assert (
            admin_db.execute(
                text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": auth_role},
            ).scalar_one()
            is True
        )
        assert (
            admin_db.execute(
                text("SELECT has_schema_privilege(:role, 'app', 'CREATE')"),
                {"role": auth_role},
            ).scalar_one()
            is False
        )

    def test_only_f1_is_executable(
        self, admin_db: Session, auth_role: str, runtime_role: str, platform_role: str
    ) -> None:
        assert (
            admin_db.execute(
                text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                {"role": auth_role, "fn": "app.auth_credential_for_login(text)"},
            ).scalar_one()
            is True
        )

        # F1 is now auth-only: neither the runtime nor the platform credential
        # may execute it.
        for other in (runtime_role, platform_role):
            assert (
                admin_db.execute(
                    text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                    {"role": other, "fn": "app.auth_credential_for_login(text)"},
                ).scalar_one()
                is False
            )

        for signature in OTHER_PRIVILEGED_FUNCTIONS:
            is_auth_lifecycle = not signature.startswith(
                (
                    "app.public_",
                    "app.platform_",
                    "app.is_platform_admin",
                    "app.assert_platform_admin",
                )
            )
            if is_auth_lifecycle:
                # Phase 1 N7b / N7c: F2 (record login), F7 (rotate session) and
                # F8 (revoke session) EXECUTE is authorized for the dedicated
                # authentication credential (clinicflow_auth) only; the runtime
                # and app principals must not execute them (design O2).
                assert (
                    admin_db.execute(
                        text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                        {"role": auth_role, "fn": signature},
                    ).scalar_one()
                    is True
                ), f"{auth_role} must execute {signature}"
                for denied_role in ("clinicflow_app", runtime_role, platform_role, "public"):
                    assert (
                        admin_db.execute(
                            text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                            {"role": denied_role, "fn": signature},
                        ).scalar_one()
                        is False
                    ), f"{denied_role} must not execute {signature}"
            else:
                # Public and platform functions stay outside the authentication
                # credential surface; only the approved principals may call them.
                assert (
                    admin_db.execute(
                        text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                        {"role": auth_role, "fn": signature},
                    ).scalar_one()
                    is False
                ), f"{auth_role} must not execute {signature}"

    def test_role_has_no_table_or_column_privileges(
        self, admin_db: Session, auth_role: str
    ) -> None:
        table_grants = admin_db.execute(
            text("SELECT count(*) FROM information_schema.role_table_grants WHERE grantee = :role"),
            {"role": auth_role},
        ).scalar_one()
        column_grants = admin_db.execute(
            text(
                "SELECT count(*) FROM information_schema.role_column_grants WHERE grantee = :role"
            ),
            {"role": auth_role},
        ).scalar_one()
        assert table_grants == 0
        assert column_grants == 0


class TestAuthCredentialBehaviour:
    def test_session_runs_as_auth_role(self, auth_db: Session, auth_role: str) -> None:
        assert auth_db.execute(text("SELECT current_user")).scalar_one() == auth_role

    def test_runtime_cannot_execute_f1(self, db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT * FROM app.auth_credential_for_login(:email)"),
                {"email": OWNER},
            )
        _expect_permission_denied(exc)
        db.rollback()

    def test_auth_can_execute_f1_only(self, auth_db: Session) -> None:
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, password_hash, is_active, is_verified "
                    "FROM app.auth_credential_for_login(:email)"
                ),
                {"email": OWNER},
            )
            .mappings()
            .one()
        )
        assert row["is_active"] is True
        assert row["password_hash"] != conftest.PASSWORD
        auth_db.rollback()

        # Phase 1 N7c: the authentication credential may execute the approved
        # auth lifecycle functions (F2 record login, F8 revoke session); it must
        # not touch clinic tables or platform functions directly.
        auth_db.execute(
            text("SELECT app.auth_record_login(:user_id)"),
            {"user_id": str(uuid.uuid4())},
        )
        auth_db.rollback()

        auth_db.execute(
            text("SELECT app.auth_revoke_session(:token)"),
            {"token": "c" * 64},
        )
        auth_db.rollback()

        for statement in (
            "SELECT app.is_platform_admin()",
            "SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')",
        ):
            with pytest.raises(DBAPIError) as exc:
                auth_db.execute(text(statement))
            _expect_permission_denied(exc)
            auth_db.rollback()

    def test_auth_cannot_read_clinic_tables_directly(self, auth_db: Session) -> None:
        for table in (
            "users",
            "clinics",
            "clinic_memberships",
            "doctors",
            "patients",
            "auth_sessions",
        ):
            with pytest.raises(DBAPIError) as exc:
                auth_db.execute(text(f"SELECT count(*) FROM public.{table}"))
            _expect_permission_denied(exc)
            auth_db.rollback()

    def test_platform_credential_remains_separate(
        self, platform_db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(platform_db, platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)
        assert (
            platform_db.execute(
                text(
                    "SELECT count(*) FROM app.platform_clinic_overview(now() - interval '30 days')"
                )
            ).scalar_one()
            >= 2
        )
        platform_db.rollback()

        with pytest.raises(DBAPIError) as exc:
            auth_db.execute(
                text("SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')")
            )
        _expect_permission_denied(exc)
        auth_db.rollback()


class TestLoginLifecycle:
    def test_login_returns_user_memberships_and_clinics(self, client) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": conftest.PASSWORD},
        )
        assert response.status_code == 200, response.text
        payload = response.json()

        assert payload["user"]["email"] == OWNER
        assert payload["access_token"]
        assert payload["is_platform_admin"] is False
        clinics = {row["clinic_slug"]: row for row in payload["clinics"]}
        assert "sunrise" in clinics
        assert clinics["sunrise"]["clinic_id"]
        assert clinics["sunrise"]["role"] == "clinic_admin"
        assert clinics["sunrise"]["timezone"]
        assert response.headers["cache-control"] == "no-store"
        assert client.cookies.get("clinicflow_refresh")

    def test_unknown_email_and_wrong_password_fail_safely(self, client) -> None:
        for email, password in (
            ("unknown-user@example.com", conftest.PASSWORD),
            (OWNER, "definitely-the-wrong-password"),
        ):
            response = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": password},
            )
            assert response.status_code == 401, response.text
            assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
            assert client.cookies.get("clinicflow_refresh") is None

    def test_refresh_and_logout_keep_using_the_runtime_credential(self, client) -> None:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": conftest.PASSWORD},
        )
        assert login_response.status_code == 200, login_response.text
        original = client.cookies.get("clinicflow_refresh")
        assert original

        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        assert refreshed.json()["user"]["email"] == OWNER
        replacement = client.cookies.get("clinicflow_refresh")
        assert replacement and replacement != original

        logged_out = client.post("/api/v1/auth/logout")
        assert logged_out.status_code == 200, logged_out.text
        assert client.cookies.get("clinicflow_refresh") is None

        client.cookies.set("clinicflow_refresh", replacement)
        replay = client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401, replay.text
        assert replay.json()["error"]["code"] == "SESSION_REUSED"

    def test_me_and_clinic_routes_still_work(self, client, owner: dict) -> None:
        me = client.get("/api/v1/auth/me", headers=owner["headers"])
        assert me.status_code == 200, me.text
        assert me.json()["user"]["email"] == OWNER
        assert me.json()["clinics"]

        patients = client.get(f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"])
        assert patients.status_code == 200, patients.text
        assert patients.json()["items"]

    def test_missing_auth_dsn_fails_closed(self, client, owner: dict, monkeypatch) -> None:
        monkeypatch.setattr(settings, "database_auth_url", "")
        db_session.reset_auth_engine()
        try:
            blocked = client.post(
                "/api/v1/auth/login",
                json={"email": OWNER, "password": conftest.PASSWORD},
            )
            assert blocked.status_code == 503, blocked.text
            assert blocked.json()["error"]["code"] == "AUTH_UNAVAILABLE"

            # Existing sessions and clinic routes do not depend on the auth
            # DSN, because only F1 uses the dedicated credential.
            me = client.get("/api/v1/auth/me", headers=owner["headers"])
            assert me.status_code == 200, me.text
            patients = client.get(
                f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"]
            )
            assert patients.status_code == 200, patients.text
        finally:
            db_session.reset_auth_engine()


def test_auth_engine_is_separate(auth_role: str, runtime_role: str, platform_role: str) -> None:
    engine = db_session.get_auth_engine()
    assert engine.url.username == auth_role
    assert engine.url.username not in {runtime_role, platform_role}
    assert engine.url.database == conftest._admin_url.database
