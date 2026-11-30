"""SR-02 Phase 0, slice 0.2: platform credential separation.

These tests run against the real disposable database and prove:

* ``clinicflow_platform`` has the approved least-privilege attributes, no
  memberships, no table/column privileges, ``USAGE`` on schema ``app`` only,
  and ``EXECUTE`` only on F12-F15;
* the runtime credential cannot execute F12-F15 but keeps F11;
* platform functions work and still enforce the platform-admin row;
* ``/platform/*`` is served through the dedicated credential and fails closed
  with 503 when ``DATABASE_PLATFORM_URL`` is missing;
* ordinary clinic routes and ``/auth/me`` keep using the runtime credential.

Review record: docs/security/SR02_PHASE0_SLICE_0_2.md.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import session as db_session
from tests import conftest

PLATFORM = "platform@clinicflow.dev"
OWNER = "owner@sunrise.demo"
PLATFORM_FUNCTIONS = {
    "assert_platform_admin": "SELECT app.assert_platform_admin()",
    "platform_clinic_overview": (
        "SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')"
    ),
    "platform_stats": (
        "SELECT * FROM app.platform_stats(now() - interval '30 days')"
    ),
    "platform_set_clinic_status": (
        "SELECT * FROM app.platform_set_clinic_status(:clinic_id, 'suspended', 'probe')"
    ),
}


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _clinic_id(admin_db: Session, slug: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = :slug"), {"slug": slug}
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


class TestPlatformRoleSurface:
    def test_role_attributes_are_least_privilege(
        self, admin_db: Session, platform_role: str
    ) -> None:
        row = admin_db.execute(
            text(
                """
                SELECT rolcanlogin, rolsuper, rolinherit, rolcreaterole,
                       rolcreatedb, rolbypassrls
                FROM pg_catalog.pg_roles WHERE rolname = :role
                """
            ),
            {"role": platform_role},
        ).one()
        assert tuple(row) == (True, False, False, False, False, False)

    def test_role_has_no_memberships(
        self, admin_db: Session, platform_role: str
    ) -> None:
        memberships = admin_db.execute(
            text(
                """
                SELECT count(*) FROM pg_catalog.pg_auth_members
                WHERE member = CAST(:role AS regrole)
                   OR roleid = CAST(:role AS regrole)
                """
            ),
            {"role": platform_role},
        ).scalar_one()
        assert memberships == 0

        assert admin_db.execute(
            text("SELECT pg_has_role(:role, 'clinicflow_app', 'MEMBER')"),
            {"role": platform_role},
        ).scalar_one() is False
        assert admin_db.execute(
            text("SELECT pg_has_role('clinicflow_app', :role, 'MEMBER')"),
            {"role": platform_role},
        ).scalar_one() is False

    def test_schema_surface_is_usage_only(
        self, admin_db: Session, platform_role: str
    ) -> None:
        assert admin_db.execute(
            text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
            {"role": platform_role},
        ).scalar_one() is True
        assert admin_db.execute(
            text("SELECT has_schema_privilege(:role, 'app', 'CREATE')"),
            {"role": platform_role},
        ).scalar_one() is False

    def test_only_f12_to_f15_are_executable(
        self, admin_db: Session, platform_role: str, runtime_role: str
    ) -> None:
        for signature in (
            "app.assert_platform_admin()",
            "app.platform_clinic_overview(timestamptz)",
            "app.platform_stats(timestamptz)",
            "app.platform_set_clinic_status(uuid, text, text)",
        ):
            assert admin_db.execute(
                text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                {"role": platform_role, "fn": signature},
            ).scalar_one() is True
            assert admin_db.execute(
                text("SELECT has_function_privilege('clinicflow_app', :fn, 'EXECUTE')"),
                {"fn": signature},
            ).scalar_one() is False
            assert admin_db.execute(
                text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                {"role": runtime_role, "fn": signature},
            ).scalar_one() is False

        # F11 stays on the runtime credential for /auth/me and is deliberately
        # not granted to the platform credential.
        assert admin_db.execute(
            text(
                "SELECT has_function_privilege('clinicflow_app', "
                "'app.is_platform_admin()', 'EXECUTE')"
            )
        ).scalar_one() is True
        assert admin_db.execute(
            text("SELECT has_function_privilege(:role, 'app.is_platform_admin()', 'EXECUTE')"),
            {"role": platform_role},
        ).scalar_one() is False

    def test_role_has_no_table_or_column_privileges(
        self, admin_db: Session, platform_role: str
    ) -> None:
        table_grants = admin_db.execute(
            text(
                "SELECT count(*) FROM information_schema.role_table_grants "
                "WHERE grantee = :role"
            ),
            {"role": platform_role},
        ).scalar_one()
        column_grants = admin_db.execute(
            text(
                "SELECT count(*) FROM information_schema.role_column_grants "
                "WHERE grantee = :role"
            ),
            {"role": platform_role},
        ).scalar_one()
        assert table_grants == 0
        assert column_grants == 0


class TestPlatformCredentialBehaviour:
    def test_session_runs_as_platform_role(self, platform_db: Session, platform_role: str) -> None:
        assert platform_db.execute(text("SELECT current_user")).scalar_one() == platform_role

    def test_runtime_cannot_execute_platform_functions(
        self, db: Session, admin_db: Session
    ) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        clinic_id = _clinic_id(admin_db, "lakeside")
        for statement in PLATFORM_FUNCTIONS.values():
            _set_context(db, platform_id)
            with pytest.raises(DBAPIError) as exc:
                db.execute(text(statement), {"clinic_id": clinic_id})
            _expect_permission_denied(exc)
            db.rollback()

    def test_platform_cannot_execute_f11(self, platform_db: Session, admin_db: Session) -> None:
        _set_context(platform_db, _user_id(admin_db, PLATFORM))
        with pytest.raises(DBAPIError) as exc:
            platform_db.execute(text("SELECT app.is_platform_admin()"))
        _expect_permission_denied(exc)
        platform_db.rollback()

    def test_platform_cannot_read_tables_directly(
        self, platform_db: Session
    ) -> None:
        with pytest.raises(DBAPIError) as exc:
            platform_db.execute(text("SELECT count(*) FROM public.users")).scalar_one()
        _expect_permission_denied(exc)
        platform_db.rollback()

    def test_f12_accepts_admin_and_rejects_non_admin(
        self, platform_db: Session, admin_db: Session
    ) -> None:
        owner_id = _user_id(admin_db, OWNER)
        _set_context(platform_db, owner_id)
        conftest.establish_trusted_context(platform_db, admin_db, owner_id)
        with pytest.raises(DBAPIError) as exc:
            platform_db.execute(text("SELECT app.assert_platform_admin()"))
        assert getattr(exc.value.orig, "sqlstate", None) == "42501"
        platform_db.rollback()

        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(platform_db, platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)
        platform_db.execute(text("SELECT app.assert_platform_admin()"))
        platform_db.rollback()

    def test_f13_f14_return_platform_aggregates(
        self, platform_db: Session, admin_db: Session
    ) -> None:
        platform_id = _user_id(admin_db, PLATFORM)
        _set_context(platform_db, platform_id)
        conftest.establish_trusted_context(platform_db, admin_db, platform_id)
        clinics = platform_db.execute(
            text("SELECT * FROM app.platform_clinic_overview(now() - interval '30 days')")
        ).mappings().all()
        assert {row["slug"] for row in clinics} >= {"sunrise", "lakeside"}

        stats = platform_db.execute(
            text("SELECT * FROM app.platform_stats(now() - interval '30 days')")
        ).mappings().one()
        assert stats["clinics_total"] >= 2
        platform_db.rollback()


class TestPlatformHttpRouting:
    def test_platform_routes_use_the_platform_credential(
        self, client, platform_admin: dict, admin_db: Session
    ) -> None:
        # The runtime credential can no longer execute F12-F15, so a 200 here is
        # only possible if the route used the platform engine.
        clinics = client.get("/api/v1/platform/clinics", headers=platform_admin["headers"])
        assert clinics.status_code == 200, clinics.text
        assert {"sunrise", "lakeside"} <= {row["slug"] for row in clinics.json()}

        stats = client.get("/api/v1/platform/stats", headers=platform_admin["headers"])
        assert stats.status_code == 200, stats.text
        assert stats.json()["clinics_total"] >= 2

        clinic_id = _clinic_id(admin_db, "lakeside")
        try:
            changed = client.patch(
                f"/api/v1/platform/clinics/{clinic_id}/status",
                json={"status": "suspended", "reason": "SR-02 0.2 probe"},
                headers=platform_admin["headers"],
            )
            assert changed.status_code == 200, changed.text
            assert changed.json()["status"] == "suspended"
        finally:
            restored = client.patch(
                f"/api/v1/platform/clinics/{clinic_id}/status",
                json={"status": "active", "reason": "SR-02 0.2 cleanup"},
                headers=platform_admin["headers"],
            )
            assert restored.status_code == 200, restored.text

    def test_non_admin_is_forbidden_from_platform_routes(self, client, owner: dict) -> None:
        for path in ("/api/v1/platform/clinics", "/api/v1/platform/stats"):
            response = client.get(path, headers=owner["headers"])
            assert response.status_code == 403, (path, response.text)
            assert response.json()["error"]["code"] == "FORBIDDEN"

    def test_clinic_routes_keep_using_the_runtime_credential(
        self, client, owner: dict
    ) -> None:
        me = client.get("/api/v1/auth/me", headers=owner["headers"])
        assert me.status_code == 200, me.text
        assert me.json()["is_platform_admin"] is False

        patients = client.get(
            f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"]
        )
        assert patients.status_code == 200, patients.text
        assert patients.json()["items"]

    def test_missing_platform_dsn_fails_closed(
        self, client, platform_admin: dict, owner: dict, monkeypatch
    ) -> None:
        monkeypatch.setattr(settings, "database_platform_url", "")
        db_session.reset_platform_engine()
        try:
            blocked = client.get(
                "/api/v1/platform/clinics", headers=platform_admin["headers"]
            )
            assert blocked.status_code == 503, blocked.text
            assert blocked.json()["error"]["code"] == "PLATFORM_UNAVAILABLE"

            # Clinic routes must not fall back to the platform credential and
            # must keep working without the platform DSN.
            clinic = client.get(
                f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"]
            )
            assert clinic.status_code == 200, clinic.text
        finally:
            db_session.reset_platform_engine()


def test_platform_engine_is_separate(platform_role: str, runtime_role: str) -> None:
    engine = db_session.get_platform_engine()
    assert engine.url.username == platform_role
    assert engine.url.username != runtime_role
    assert engine.url.database == conftest._admin_url.database
