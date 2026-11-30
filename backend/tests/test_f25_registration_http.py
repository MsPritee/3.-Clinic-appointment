"""F25 registration HTTP integration (DB-backed).

These tests prove that the public ``/auth/register`` route works under RLS by
integrating with the approved ``app.auth_register_user`` primitive (F25,
AUTH_ONLY). No mocked F25 results are used: every assertion runs against the
disposable PostgreSQL database.
"""

import concurrent.futures
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import auth as auth_routes
from app.core.config import settings
from app.core.security import verify_password
from app.db import session as db_session
from app.main import app
from app.services.auth import normalize_email

PASSWORD = "F25RegisterPass123!"


@pytest.fixture(autouse=True)
def _clean_registered_users(admin_db: Session) -> Iterator[None]:
    """Remove any leftover rows created by a previous failed run."""

    def clear() -> None:
        admin_db.execute(
            text(
                "DELETE FROM app_private.auth_session_context WHERE session_id IN "
                "(SELECT id FROM auth_sessions WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'f25.reg.%@k07.demo'))"
            )
        )
        admin_db.execute(
            text(
                "DELETE FROM auth_sessions WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'f25.reg.%@k07.demo')"
            )
        )
        admin_db.execute(
            text(
                "DELETE FROM auth_tokens WHERE user_id IN "
                "(SELECT id FROM users WHERE email LIKE 'f25.reg.%@k07.demo')"
            )
        )
        admin_db.execute(text("DELETE FROM users WHERE email LIKE 'f25.reg.%@k07.demo'"))
        admin_db.commit()

    clear()
    try:
        yield
    finally:
        clear()


def _email() -> str:
    return f"f25.reg.{uuid.uuid4().hex}@k07.demo"


def _delete_user(admin_db: Session, user_id: uuid.UUID) -> None:
    params = {"id": user_id}
    admin_db.execute(
        text(
            "DELETE FROM app_private.auth_session_context WHERE session_id IN "
            "(SELECT id FROM auth_sessions WHERE user_id = :id)"
        ),
        params,
    )
    admin_db.execute(text("DELETE FROM auth_sessions WHERE user_id = :id"), params)
    admin_db.execute(text("DELETE FROM auth_tokens WHERE user_id = :id"), params)
    admin_db.execute(text("DELETE FROM users WHERE id = :id"), params)
    admin_db.commit()


def _user_row(admin_db: Session, email: str) -> dict | None:
    return (
        admin_db.execute(
            text(
                "SELECT id, email, password_hash, full_name, phone, is_active, "
                "is_verified, last_login_at FROM users WHERE email = :email"
            ),
            {"email": email},
        )
        .mappings()
        .first()
    )


# ---------------------------------------------------------------------------
# Catalog / privilege
# ---------------------------------------------------------------------------


def test_runtime_cannot_insert_users(admin_db: Session) -> None:
    assert (
        admin_db.execute(
            text("SELECT has_table_privilege('clinicflow_rls_runtime', 'public.users', 'INSERT')")
        ).scalar_one()
        is False
    )
    assert (
        admin_db.execute(
            text("SELECT has_table_privilege('clinicflow_app', 'public.users', 'INSERT')")
        ).scalar_one()
        is False
    )


def test_runtime_cannot_perform_unauthorized_user_lookup(db: Session) -> None:
    db.execute(text("SELECT set_config('app.current_user_id', '', true)"))
    assert db.execute(text("SELECT count(*) FROM users")).scalar_one() == 0


def test_no_direct_orm_or_raw_sql_user_insert_in_auth_service() -> None:
    with open("app/services/auth.py", encoding="utf-8") as handle:
        source = handle.read()
    assert "app.auth_register_user(" in source
    assert "INSERT INTO users" not in source
    assert "db.add(" not in source


# ---------------------------------------------------------------------------
# HTTP registration
# ---------------------------------------------------------------------------


def test_anonymous_registration_succeeds(client: TestClient, admin_db: Session) -> None:
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["user"]["email"] == email
    assert payload["user"]["is_verified"] is False
    assert payload["access_token"]
    user_id = uuid.UUID(payload["user"]["id"])

    row = _user_row(admin_db, email)
    assert row is not None
    assert row["id"] == user_id
    assert row["is_active"] is True
    assert row["is_verified"] is False
    assert row["full_name"] == "F25 Reg User"

    # The issued access token must authenticate the new account.
    me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {payload['access_token']}"}
    )
    assert me.status_code == 200, me.text
    assert me.json()["user"]["id"] == str(user_id)

    # Login with the registered credentials also works.
    logged_in = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert logged_in.status_code == 200, logged_in.text

    _delete_user(admin_db, user_id)


def test_duplicate_registration_is_handled_safely(client: TestClient, admin_db: Session) -> None:
    email = _email()
    first = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert first.status_code == 201, first.text
    user_id = uuid.UUID(first.json()["user"]["id"])

    second = client.post(
        "/api/v1/auth/register",
        json={"email": email.upper(), "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert second.status_code == 409, second.text
    assert second.json()["error"]["code"] == "EMAIL_TAKEN"

    count = admin_db.execute(
        text("SELECT count(*) FROM users WHERE email = :email"),
        {"email": normalize_email(email)},
    ).scalar_one()
    assert count == 1

    _delete_user(admin_db, user_id)


def test_password_hashing_remains_correct(client: TestClient, admin_db: Session) -> None:
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert response.status_code == 201, response.text
    user_id = uuid.UUID(response.json()["user"]["id"])

    row = _user_row(admin_db, email)
    assert row is not None
    stored_hash = row["password_hash"]
    assert stored_hash != PASSWORD
    assert verify_password(PASSWORD, stored_hash) is True
    assert verify_password("wrong-password", stored_hash) is False

    _delete_user(admin_db, user_id)


def test_registration_does_not_create_clinic_patient_or_membership(
    client: TestClient, admin_db: Session
) -> None:
    before = {
        table: admin_db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        for table in ("clinics", "patients", "clinic_memberships")
    }
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert response.status_code == 201, response.text
    user_id = uuid.UUID(response.json()["user"]["id"])

    after = {
        table: admin_db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        for table in ("clinics", "patients", "clinic_memberships")
    }
    assert before == after

    _delete_user(admin_db, user_id)


def test_missing_auth_configuration_fails_closed(
    client: TestClient, admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = _email()
    monkeypatch.setattr(settings, "database_auth_url", "")
    db_session.reset_auth_engine()
    try:
        response = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
        )
        assert response.status_code == 503, response.text
        assert response.json()["error"]["code"] == "AUTH_UNAVAILABLE"
        assert _user_row(admin_db, email) is None
    finally:
        db_session.reset_auth_engine()


def test_database_failure_does_not_return_false_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args, **_kwargs):
        raise RuntimeError("registration unavailable")

    monkeypatch.setattr(auth_routes, "register", fail)
    failing_client = TestClient(app, raise_server_exceptions=False)
    response = failing_client.post(
        "/api/v1/auth/register",
        json={"email": _email(), "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"


def test_email_verification_policy_unchanged(client: TestClient, admin_db: Session) -> None:
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
    )
    assert response.status_code == 201, response.text
    user_id = uuid.UUID(response.json()["user"]["id"])
    assert _user_row(admin_db, email)["is_verified"] is False

    _delete_user(admin_db, user_id)


def test_concurrent_duplicate_registration_creates_one_identity(
    client: TestClient, admin_db: Session
) -> None:
    email = _email()

    def attempt() -> int:
        local = TestClient(app)
        try:
            result = local.post(
                "/api/v1/auth/register",
                json={"email": email, "password": PASSWORD, "full_name": "F25 Reg User"},
            )
            return result.status_code
        finally:
            local.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: attempt(), range(2)))

    assert sorted(statuses) == [201, 409], statuses
    count = admin_db.execute(
        text("SELECT count(*) FROM users WHERE email = :email"),
        {"email": normalize_email(email)},
    ).scalar_one()
    assert count == 1

    row = _user_row(admin_db, email)
    assert row is not None
    _delete_user(admin_db, uuid.UUID(str(row["id"])))
