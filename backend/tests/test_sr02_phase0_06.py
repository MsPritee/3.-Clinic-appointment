"""SR-02 Phase 0, slice 0.6: secure authentication session creation.

These tests run against the real disposable database and prove:

* ``app.auth_create_session`` is owned by ``clinicflow_definer``, is
  ``SECURITY DEFINER`` with a pinned ``search_path`` and is executable by the
  dedicated authentication credential only (never by the runtime role, the
  platform role, ``PUBLIC`` or the tenant app role);
* the runtime credential and ``PUBLIC`` cannot execute it, and the runtime
  credential can no longer create or update ``auth_sessions`` rows directly;
* the authentication credential cannot read or insert ``auth_sessions`` rows
  directly — only through the approved function;
* the function rejects unknown users, inactive users, null token hashes and
  expired or unbounded session lifetimes;
* login issues a refresh session through the function, and refresh rotation /
  logout revocation keep working through F7 / F8.

Review record: docs/security/SR02_PHASE0_SLICE_0_6.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §3.4.7 / B4 / acceptance N8.
"""

import hashlib
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.security import hash_token, utcnow
from tests import conftest

OWNER = "owner@sunrise.demo"
SESSION_FUNCTION = "app.auth_create_session(uuid, text, timestamptz, text, text)"
SESSION_TABLE = "public.auth_sessions"
EXPIRY_BOUND = timedelta(days=90)
APP_ROLE = "clinicflow_app"
RUNTIME_ROLE = "clinicflow_rls_runtime"
AUTH_ROLE = "clinicflow_auth"
PLATFORM_ROLE = "clinicflow_platform"
REFRESH_COOKIE = "clinicflow_refresh"


def _user_id(admin_db: Session, email: str = OWNER) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _expect_permission_denied(exc: DBAPIError) -> None:
    assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
    assert "permission denied" in str(exc.value).lower(), str(exc.value)


def _has_function_privilege(
    admin_db: Session, role: str, signature: str = SESSION_FUNCTION
) -> bool:
    return bool(
        admin_db.execute(
            text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
            {"role": role, "fn": signature},
        ).scalar_one()
    )


def _has_table_privilege(
    admin_db: Session, role: str, table: str, privilege: str
) -> bool:
    return bool(
        admin_db.execute(
            text("SELECT has_table_privilege(:role, :table, :priv)"),
            {"role": role, "table": table, "priv": privilege},
        ).scalar_one()
    )


def _auth_create_session(
    auth_db: Session,
    user_id: uuid.UUID,
    token_hash: str | None,
    expires_at,
    user_agent: str | None = None,
    ip: str | None = None,
) -> uuid.UUID:
    session_id = auth_db.execute(
        text(
            "SELECT app.auth_create_session(:user_id, :token_hash, :expires_at, :user_agent, :ip)"
        ),
        {
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "user_agent": user_agent,
            "ip": ip,
        },
    ).scalar_one()
    auth_db.commit()
    return uuid.UUID(str(session_id))


class TestAuthCreateSessionPrivilegeSurface:
    def test_function_owner_security_and_pinned_search_path(self, admin_db: Session) -> None:
        row = admin_db.execute(
            text(
                """
                SELECT r.rolname AS owner, p.prosecdef, p.proconfig
                FROM pg_catalog.pg_proc p
                JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
                JOIN pg_catalog.pg_roles r ON r.oid = p.proowner
                WHERE n.nspname = 'app' AND p.proname = 'auth_create_session'
                """
            )
        ).one()
        owner, security_definer, proconfig = row
        assert owner == "clinicflow_definer"
        assert security_definer is True
        assert proconfig is not None and "search_path=pg_catalog, public" in proconfig

    def test_function_execute_is_exclusive_to_auth(
        self,
        admin_db: Session,
        auth_role: str,
        runtime_role: str,
        platform_role: str,
    ) -> None:
        assert _has_function_privilege(admin_db, auth_role) is True
        assert _has_function_privilege(admin_db, APP_ROLE) is False
        assert _has_function_privilege(admin_db, RUNTIME_ROLE) is False
        assert _has_function_privilege(admin_db, PLATFORM_ROLE) is False
        assert _has_function_privilege(admin_db, "public") is False

    def test_auth_cannot_read_or_insert_auth_sessions_directly(self, auth_db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            auth_db.execute(text(f"SELECT count(*) FROM {SESSION_TABLE}"))
        _expect_permission_denied(exc)
        auth_db.rollback()

        with pytest.raises(DBAPIError) as exc:
            auth_db.execute(
                text(
                    "INSERT INTO auth_sessions "
                    "(id, user_id, token_hash, expires_at, created_at) "
                    "VALUES (:id, :user_id, :hash, now(), now())"
                ),
                {"id": uuid.uuid4(), "user_id": uuid.uuid4(), "hash": "a" * 64},
            )
        _expect_permission_denied(exc)
        auth_db.rollback()


class TestRuntimeSessionCreationRemoved:
    def test_runtime_cannot_create_or_update_auth_sessions(self, admin_db: Session) -> None:
        for privilege in ("INSERT", "UPDATE"):
            assert (
                _has_table_privilege(admin_db, APP_ROLE, SESSION_TABLE, privilege) is False
            ), f"{APP_ROLE} must not hold {privilege} on auth_sessions"
            assert (
                _has_table_privilege(admin_db, RUNTIME_ROLE, SESSION_TABLE, privilege) is False
            ), f"{RUNTIME_ROLE} must not hold {privilege} on auth_sessions"

    def test_runtime_direct_insert_is_denied(self, db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    "INSERT INTO auth_sessions "
                    "(id, user_id, token_hash, expires_at, created_at) "
                    "VALUES (:id, :user_id, :hash, now(), now())"
                ),
                {"id": uuid.uuid4(), "user_id": uuid.uuid4(), "hash": "a" * 64},
            )
        _expect_permission_denied(exc)
        db.rollback()

    def test_runtime_direct_update_is_denied(self, db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("UPDATE auth_sessions SET revoked_at = now() WHERE token_hash = :hash"),
                {"hash": "a" * 64},
            )
        _expect_permission_denied(exc)
        db.rollback()


class TestAuthCreateSessionBehaviour:
    def test_creates_session_for_active_user(self, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        raw_token = f"sr02-phase06-{uuid.uuid4().hex}"
        token_hash = hash_token(raw_token)
        session_id = _auth_create_session(
            auth_db, user_id, token_hash, utcnow() + timedelta(days=7), "pytest-sr02-phase06"
        )

        row = (
            admin_db.execute(
                text(
                    "SELECT id, user_id, token_hash, expires_at, revoked_at, user_agent "
                    "FROM auth_sessions WHERE token_hash = :hash"
                ),
                {"hash": token_hash},
            )
            .mappings()
            .one()
        )
        assert str(row["id"]) == str(session_id)
        assert row["user_id"] == user_id
        assert row["token_hash"] == token_hash
        assert row["revoked_at"] is None
        assert row["user_agent"] == "pytest-sr02-phase06"
        admin_db.rollback()

    def test_rejects_unknown_user(self, auth_db: Session) -> None:
        with pytest.raises(DBAPIError):
            _auth_create_session(
                auth_db,
                uuid.uuid4(),
                hash_token(f"sr02-phase06-unknown-{uuid.uuid4().hex}"),
                utcnow() + timedelta(days=7),
            )
        auth_db.rollback()

    def test_rejects_inactive_user(self, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        admin_db.execute(
            text("UPDATE users SET is_active = false WHERE id = :user_id"),
            {"user_id": user_id},
        )
        admin_db.commit()

        with pytest.raises(DBAPIError):
            _auth_create_session(
                auth_db,
                user_id,
                hash_token(f"sr02-phase06-inactive-{uuid.uuid4().hex}"),
                utcnow() + timedelta(days=7),
            )
        auth_db.rollback()

        admin_db.execute(
            text("UPDATE users SET is_active = true WHERE id = :user_id"),
            {"user_id": user_id},
        )
        admin_db.commit()

    def test_rejects_null_token_hash(self, auth_db: Session, admin_db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            _auth_create_session(
                auth_db,
                _user_id(admin_db),
                None,
                utcnow() + timedelta(days=7),
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "22023", str(exc.value)
        auth_db.rollback()

    def test_rejects_expired_or_unbounded_expiry(self, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        for expires_at in (
            utcnow() - timedelta(days=1),
            utcnow() + EXPIRY_BOUND + timedelta(days=1),
        ):
            with pytest.raises(DBAPIError) as exc:
                _auth_create_session(
                    auth_db,
                    user_id,
                    hash_token(f"sr02-phase06-expiry-{uuid.uuid4().hex}"),
                    expires_at,
                )
            assert getattr(exc.value.orig, "sqlstate", None) == "22023", str(exc.value)
            auth_db.rollback()


class TestLoginSessionLifecycle:
    def test_login_issues_refresh_session_through_auth_create_function(
        self, client: TestClient, admin_db: Session
    ) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": conftest.PASSWORD},
        )
        assert response.status_code == 200, response.text
        raw_token = client.cookies.get("clinicflow_refresh")
        assert raw_token

        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        row = (
            admin_db.execute(
                text(
                    "SELECT user_id, token_hash, expires_at, revoked_at FROM auth_sessions "
                    "WHERE token_hash = :hash"
                ),
                {"hash": token_hash},
            )
            .mappings()
            .one()
        )
        assert row["token_hash"] == token_hash
        assert row["revoked_at"] is None
        assert row["expires_at"] is not None
        admin_db.rollback()

        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        assert refreshed.json()["user"]["email"] == OWNER
        replacement = client.cookies.get(REFRESH_COOKIE)
        assert replacement and replacement != raw_token

        # F7: presenting the pre-rotation token again must be treated as reuse.
        client.cookies.set(REFRESH_COOKIE, raw_token)
        replay = client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401, replay.text
        assert replay.json()["error"]["code"] == "SESSION_REUSED"

        client.cookies.set(REFRESH_COOKIE, replacement)
        after = client.post("/api/v1/auth/refresh")
        assert after.status_code == 401, after.text
        assert after.json()["error"]["code"] == "SESSION_REUSED"

    def test_logout_revokes_the_refresh_session(self, client: TestClient) -> None:
        conftest.login(client, OWNER)

        token = client.cookies.get(REFRESH_COOKIE)
        assert token

        logout = client.post("/api/v1/auth/logout")
        assert logout.status_code == 200, logout.text
        assert REFRESH_COOKIE not in client.cookies

        # F8: replaying the revoked token must no longer be accepted.
        client.cookies.set(REFRESH_COOKIE, token)
        replay = client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401, replay.text
        assert replay.json()["error"]["code"] == "SESSION_REUSED"
