"""K-07: restricted anonymous account resolution for password recovery.

These DB-backed tests prove that:

* ``app.auth_user_for_recovery(text)`` is a ``SECURITY DEFINER`` function owned
  by ``clinicflow_definer``, pinned to a safe ``search_path``, and executable
  only by ``clinicflow_auth`` (never PUBLIC, ``clinicflow_app``,
  ``clinicflow_rls_runtime``, ``clinicflow_platform`` or the central worker);
* ``clinicflow_auth`` still holds no direct privilege on ``public.users`` and
  the ``users_read_self`` / ``users_update_self`` policies are unchanged;
* the lookup normalizes exactly like registration/login, returns only the
  minimum recovery fields, and fails safe on unknown, malformed and NULL input;
* anonymous ``/auth/forgot-password`` resolves a real account, issues a hashed
  reset token through F24, encrypts and enqueues the central row through
  ``app.auth_outbox_enqueue``, and the dedicated worker delivers it;
* unknown accounts remain externally indistinguishable, and lookup/outbox/
  configuration failures never claim that a message was queued.

A simulated sender is used throughout; no real email is sent.
"""

import logging
import re
import uuid
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.api.v1 import auth as auth_routes
from app.core.config import settings
from app.core.security import hash_token
from app.db import session as db_session
from app.main import app
from app.services import notifications
from app.services.auth import recovery_identity
from app.services.notifications import (
    AUTH_PAYLOAD_PREFIX,
    AUTH_TOKEN_BODY_REDACTED,
    _decrypt_body,
)
from app.tasks.email import EmailSender
from app.worker import run_auth_once

SIGNATURE = "app.auth_user_for_recovery(text)"
FUNCTION = "app.auth_user_for_recovery"
GENERIC_MESSAGE = "If an account exists for that email, a reset link has been sent."
TOKEN_RE = re.compile(r"token=([A-Za-z0-9_\-]+)")
OWNER_EMAIL = "owner@sunrise.demo"


class _RecordingSender(EmailSender):
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))


@pytest.fixture(autouse=True)
def _clean_central_outbox(admin_db: Session) -> Iterator[None]:
    """Keep central rows from other modules/tests out of the worker tick."""

    def clear() -> None:
        admin_db.execute(
            text(
                "DELETE FROM notification_outbox "
                "WHERE clinic_id IS NULL AND kind IN ('password_reset', 'email_verification')"
            )
        )
        admin_db.commit()

    clear()
    try:
        yield
    finally:
        clear()


def _sqlstate(exc: pytest.ExceptionInfo[DBAPIError]) -> str | None:
    return getattr(exc.value.orig, "sqlstate", None)


def _lookup(db: Session, email: str) -> list[dict]:
    return (
        db.execute(
            text(f"SELECT user_id, email, full_name, is_active FROM {FUNCTION}(:email)"),
            {"email": email},
        )
        .mappings()
        .all()
    )


def _owner(admin_db: Session) -> dict:
    return (
        admin_db.execute(
            text("SELECT id, email, full_name, is_active FROM users WHERE email = :email"),
            {"email": OWNER_EMAIL},
        )
        .mappings()
        .one()
    )


def _central_row(admin_db: Session, recipient: str, kind: str) -> dict | None:
    return (
        admin_db.execute(
            text(
                "SELECT id, clinic_id, kind, recipient_email, subject, body, dedupe_key, "
                "status, sent_at, last_error "
                "FROM notification_outbox "
                "WHERE clinic_id IS NULL AND kind = :kind AND recipient_email = :recipient "
                "ORDER BY created_at DESC LIMIT 1"
            ),
            {"kind": kind, "recipient": recipient},
        )
        .mappings()
        .first()
    )


def _tenant_counts(admin_db: Session) -> dict[str, int]:
    """Counts of records the anonymous recovery path must never create."""
    return {
        table: admin_db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
        for table in ("auth_sessions", "patients", "clinics", "clinic_memberships")
    }


def _delete_user(admin_db: Session, user_id: uuid.UUID) -> None:
    params = {"id": user_id}
    admin_db.execute(
        text(
            "DELETE FROM app_private.auth_session_context WHERE session_id IN "
            "(SELECT id FROM auth_sessions WHERE user_id = :id)"
        ),
        params,
    )
    admin_db.execute(
        text(
            "DELETE FROM notification_outbox WHERE recipient_email = "
            "(SELECT email FROM users WHERE id = :id)"
        ),
        params,
    )
    admin_db.execute(text("DELETE FROM auth_sessions WHERE user_id = :id"), params)
    admin_db.execute(text("DELETE FROM auth_tokens WHERE user_id = :id"), params)
    admin_db.execute(text("DELETE FROM users WHERE id = :id"), params)
    admin_db.commit()


# ---------------------------------------------------------------------------
# Function contract and privileges
# ---------------------------------------------------------------------------


def test_lookup_function_catalog_contract(admin_db: Session, auth_role: str) -> None:
    row = (
        admin_db.execute(
            text(
                "SELECT p.prosecdef, p.proowner::regrole::text AS owner, p.proconfig, "
                "p.provolatile, p.proisstrict, p.pronargdefaults "
                "FROM pg_proc p WHERE p.oid = to_regprocedure(:signature)"
            ),
            {"signature": SIGNATURE},
        )
        .mappings()
        .one()
    )
    assert row["owner"] == "clinicflow_definer"
    assert row["prosecdef"] is True
    assert row["provolatile"] == "s"
    assert row["proisstrict"] is True
    assert row["pronargdefaults"] == 0
    assert list(row["proconfig"]) == ["search_path=pg_catalog, public"]

    acl = admin_db.execute(
        text(
            "SELECT CASE WHEN a.grantee = 0 THEN 'PUBLIC' "
            "ELSE a.grantee::regrole::text END AS grantee, "
            "a.privilege_type, a.is_grantable "
            "FROM pg_proc p, aclexplode(p.proacl) a "
            "WHERE p.oid = to_regprocedure(:signature)"
        ),
        {"signature": SIGNATURE},
    ).mappings()
    entries = list(acl)
    assert {entry["grantee"] for entry in entries} == {"clinicflow_definer", auth_role}
    assert all(entry["privilege_type"] == "EXECUTE" for entry in entries)
    assert all(entry["is_grantable"] is False for entry in entries)


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        ("clinicflow_auth", True),
        ("clinicflow_app", False),
        ("clinicflow_rls_runtime", False),
        ("clinicflow_platform", False),
        ("clinicflow_auth_worker", False),
    ],
)
def test_lookup_execute_privilege_matrix(admin_db: Session, role: str, expected: bool) -> None:
    granted = admin_db.execute(
        text("SELECT has_function_privilege(:role, to_regprocedure(:signature), 'EXECUTE')"),
        {"role": role, "signature": SIGNATURE},
    ).scalar_one()
    assert granted is expected


def test_auth_role_still_has_no_direct_users_privilege(admin_db: Session, auth_role: str) -> None:
    for privilege, expected in (
        ("SELECT", False),
        ("INSERT", False),
        ("UPDATE", False),
        ("DELETE", False),
    ):
        assert (
            admin_db.execute(
                text("SELECT has_table_privilege(:role, 'public.users', :privilege)"),
                {"role": auth_role, "privilege": privilege},
            ).scalar_one()
            is expected
        )


def test_users_self_access_policies_are_unchanged(admin_db: Session) -> None:
    policies = {
        row["policyname"]: row["qual"]
        for row in admin_db.execute(
            text(
                "SELECT policyname, qual FROM pg_policies "
                "WHERE schemaname = 'public' AND tablename = 'users'"
            )
        ).mappings()
    }
    assert set(policies) == {"users_read_self", "users_update_self"}
    expected = "((id = app.current_user_id()) AND (app.current_user_id() IS NOT NULL))"
    assert policies["users_read_self"] == expected
    assert policies["users_update_self"] == expected


def test_no_role_membership_or_ownership_escalation(admin_db: Session, auth_role: str) -> None:
    memberships = admin_db.execute(
        text(
            "SELECT count(*) FROM pg_auth_members "
            "WHERE member = CAST(:role AS regrole) OR roleid = CAST(:role AS regrole)"
        ),
        {"role": auth_role},
    ).scalar_one()
    assert memberships == 0
    owner = admin_db.execute(
        text(
            "SELECT p.proowner::regrole::text FROM pg_proc p "
            "WHERE p.oid = to_regprocedure(:signature)"
        ),
        {"signature": SIGNATURE},
    ).scalar_one()
    assert owner == "clinicflow_definer"


def test_public_and_unrelated_role_cannot_execute_lookup(admin_db: Session) -> None:
    role = "k07_public_probe"
    admin_db.execute(text(f"CREATE ROLE {role} NOLOGIN NOSUPERUSER NOBYPASSRLS"))
    try:
        with pytest.raises(DBAPIError) as exc:
            admin_db.execute(text(f"SET LOCAL ROLE {role}"))
            admin_db.execute(text(f"SELECT * FROM {FUNCTION}('owner@sunrise.demo')"))
        assert _sqlstate(exc) == "42501"
    finally:
        admin_db.rollback()
        admin_db.execute(text(f"DROP ROLE IF EXISTS {role}"))
        admin_db.commit()


def test_runtime_role_cannot_execute_lookup(db: Session) -> None:
    with pytest.raises(DBAPIError) as exc:
        db.execute(text(f"SELECT * FROM {FUNCTION}('owner@sunrise.demo')"))
    assert _sqlstate(exc) == "42501"


def test_platform_and_central_worker_cannot_execute_lookup(
    platform_db: Session, auth_worker_db: Session
) -> None:
    for session in (platform_db, auth_worker_db):
        with pytest.raises(DBAPIError) as exc:
            session.execute(text(f"SELECT * FROM {FUNCTION}('owner@sunrise.demo')"))
        assert _sqlstate(exc) == "42501"


def test_runtime_still_cannot_read_users_anonymously(db: Session) -> None:
    db.execute(text("SELECT set_config('app.current_user_id', '', true)"))
    assert db.execute(text("SELECT count(*) FROM users")).scalar_one() == 0


# ---------------------------------------------------------------------------
# Lookup behaviour
# ---------------------------------------------------------------------------


def test_existing_normalized_email_resolves_correct_user(
    admin_db: Session, auth_db: Session
) -> None:
    owner = _owner(admin_db)
    rows = _lookup(auth_db, OWNER_EMAIL)
    assert len(rows) == 1
    assert rows[0]["user_id"] == owner["id"]
    assert rows[0]["email"] == owner["email"]
    assert rows[0]["full_name"] == owner["full_name"]
    assert rows[0]["is_active"] is True
    assert set(rows[0]) == {"user_id", "email", "full_name", "is_active"}


@pytest.mark.parametrize(
    "variant",
    [OWNER_EMAIL, "OWNER@SUNRISE.DEMO", "  Owner@Sunrise.Demo  "],
)
def test_lookup_normalization_matches_registration(
    admin_db: Session, auth_db: Session, variant: str
) -> None:
    owner = _owner(admin_db)
    assert [row["user_id"] for row in _lookup(auth_db, variant)] == [owner["id"]]


def test_service_normalization_strips_all_whitespace(
    admin_db: Session,
) -> None:
    owner = _owner(admin_db)
    identity = recovery_identity(f" \t\n{OWNER_EMAIL.upper()}\r\n ")
    assert identity is not None
    assert identity.user_id == owner["id"]
    assert identity.email == owner["email"]


def test_unknown_email_returns_no_identity(admin_db: Session, auth_db: Session) -> None:
    assert _lookup(auth_db, "nobody@example.invalid") == []
    assert recovery_identity("nobody@example.invalid") is None


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "not-an-email",
        "a@" * 200,
        "'; DROP TABLE users; --",
        "user@exämple.invalid",
        "owner@sunrise.demo\nOR 1=1",
    ],
)
def test_malformed_input_is_handled_safely(admin_db: Session, auth_db: Session, value: str) -> None:
    assert _lookup(auth_db, value) == []
    assert admin_db.execute(text("SELECT count(*) FROM users")).scalar_one() >= 1


def test_null_input_returns_no_rows(auth_db: Session) -> None:
    rows = auth_db.execute(text(f"SELECT user_id FROM {FUNCTION}(NULL)")).fetchall()
    assert rows == []


def test_lookup_follows_database_uniqueness_contract(admin_db: Session, auth_db: Session) -> None:
    suffix = uuid.uuid4().hex
    normalized = f"k07.case.{suffix}@example.invalid"
    mixed_case = normalized.upper()
    normalized_id = uuid.uuid4()
    mixed_id = uuid.uuid4()
    admin_db.execute(
        text(
            "INSERT INTO users (id, email, password_hash, full_name, is_active, is_verified) "
            "VALUES (:id, :email, 'x', 'K07 Case', true, true)"
        ),
        [
            {"id": normalized_id, "email": normalized},
            {"id": mixed_id, "email": mixed_case},
        ],
    )
    admin_db.commit()
    try:
        for variant in (normalized, mixed_case, f"  {normalized.upper()}  "):
            rows = _lookup(auth_db, variant)
            assert [row["user_id"] for row in rows] == [normalized_id]
    finally:
        admin_db.execute(
            text("DELETE FROM users WHERE email IN (:first, :second)"),
            {"first": normalized, "second": mixed_case},
        )
        admin_db.commit()


def test_lookup_does_not_create_or_modify_records(admin_db: Session, auth_db: Session) -> None:
    owner = _owner(admin_db)
    users_before = admin_db.execute(text("SELECT count(*) FROM users")).scalar_one()
    row_before = admin_db.execute(
        text("SELECT xmin::text AS xmin, updated_at FROM users WHERE id = :id"),
        {"id": owner["id"]},
    ).one()
    _lookup(auth_db, OWNER_EMAIL)
    users_after = admin_db.execute(text("SELECT count(*) FROM users")).scalar_one()
    row_after = admin_db.execute(
        text("SELECT xmin::text AS xmin, updated_at FROM users WHERE id = :id"),
        {"id": owner["id"]},
    ).one()
    assert users_before == users_after
    assert tuple(row_before) == tuple(row_after)


# ---------------------------------------------------------------------------
# HTTP integration
# ---------------------------------------------------------------------------


def test_forgot_password_existing_account_end_to_end(
    client: TestClient,
    admin_db: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    owner = _owner(admin_db)
    counts_before = _tenant_counts(admin_db)

    with caplog.at_level(logging.DEBUG):
        response = client.post("/api/v1/auth/forgot-password", json={"email": "OWNER@SUNRISE.DEMO"})
        assert response.status_code == 200, response.text
        assert response.json() == {"message": GENERIC_MESSAGE}

        row = _central_row(admin_db, owner["email"], "password_reset")
        assert row is not None, "the public route must persist a central reset row"
        assert row["clinic_id"] is None
        assert row["status"] == "pending"
        assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
        assert "token=" not in row["body"]
        assert re.fullmatch(r"password_reset:[0-9a-f]{64}", row["dedupe_key"])

        plaintext = _decrypt_body(row["body"], kind="password_reset")
        match = TOKEN_RE.search(plaintext)
        assert match is not None, "the queued message must contain the reset link"
        raw_token = match.group(1)
        assert raw_token not in response.text

        issued = admin_db.execute(
            text(
                "SELECT count(*) FROM auth_tokens WHERE user_id = :user_id "
                "AND purpose = 'password_reset' AND token_hash = :token_hash "
                "AND used_at IS NULL"
            ),
            {"user_id": owner["id"], "token_hash": hash_token(raw_token)},
        ).scalar_one()
        assert issued == 1
        assert (
            admin_db.execute(
                text("SELECT count(*) FROM auth_tokens WHERE token_hash = :raw"),
                {"raw": raw_token},
            ).scalar_one()
            == 0
        )

        assert _tenant_counts(admin_db) == counts_before
        assert run_auth_once() == 1

    assert len(sender.sent) == 1
    to, subject, body = sender.sent[0]
    assert to == owner["email"]
    assert "reset-password" in subject.lower() or "reset" in subject.lower()
    assert raw_token in body

    delivered = _central_row(admin_db, owner["email"], "password_reset")
    assert delivered is not None
    assert delivered["status"] == "sent"
    assert delivered["sent_at"] is not None
    assert delivered["body"] == AUTH_TOKEN_BODY_REDACTED
    assert raw_token not in caplog.text


def test_forgot_password_unknown_account_is_indistinguishable(
    client: TestClient, admin_db: Session
) -> None:
    unknown = f"nobody.{uuid.uuid4().hex}@k07.demo"
    existing = client.post("/api/v1/auth/forgot-password", json={"email": OWNER_EMAIL})
    anonymous = client.post("/api/v1/auth/forgot-password", json={"email": unknown})

    assert existing.status_code == 200, existing.text
    assert anonymous.status_code == 200, anonymous.text
    assert existing.json() == anonymous.json() == {"message": GENERIC_MESSAGE}
    assert existing.headers["content-type"] == anonymous.headers["content-type"]
    assert _central_row(admin_db, unknown, "password_reset") is None
    assert (
        admin_db.execute(
            text("SELECT count(*) FROM users WHERE email = :email"), {"email": unknown}
        ).scalar_one()
        == 0
    )


def test_forgot_password_malformed_email_is_rejected_before_lookup(
    client: TestClient, admin_db: Session
) -> None:
    response = client.post("/api/v1/auth/forgot-password", json={"email": "not-an-email"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert (
        admin_db.execute(
            text(
                "SELECT count(*) FROM notification_outbox "
                "WHERE clinic_id IS NULL AND kind = 'password_reset'"
            )
        ).scalar_one()
        == 0
    )


def test_forgot_password_missing_auth_configuration_fails_closed(
    client: TestClient, admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "database_auth_url", "")
    db_session.reset_auth_engine()
    try:
        response = client.post("/api/v1/auth/forgot-password", json={"email": OWNER_EMAIL})
        assert response.status_code == 503, response.text
        assert response.json()["error"]["code"] == "AUTH_UNAVAILABLE"
        assert GENERIC_MESSAGE not in response.text
        assert _central_row(admin_db, OWNER_EMAIL, "password_reset") is None
    finally:
        db_session.reset_auth_engine()


def test_forgot_password_outbox_failure_does_not_claim_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(**_kwargs) -> bool:
        raise RuntimeError("outbox unavailable")

    monkeypatch.setattr(auth_routes, "enqueue_auth_email", fail)
    # A raw infrastructure error must surface as the sanitized 500 response, not
    # as the generic "a reset link has been sent" message.
    failing_client = TestClient(app, raise_server_exceptions=False)
    response = failing_client.post("/api/v1/auth/forgot-password", json={"email": OWNER_EMAIL})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert GENERIC_MESSAGE not in response.text


def test_forgot_password_route_never_opens_runtime_session() -> None:
    """The anonymous recovery route must not depend on the runtime database."""

    dependency_names = {
        dependency.call.__name__
        for route in auth_routes.router.routes
        if getattr(route, "path", "") == "/auth/forgot-password"
        for dependency in route.dependant.dependencies
    }
    assert "get_db" not in dependency_names


def test_resend_verification_uses_authenticated_identity_only(
    client: TestClient, admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    email = f"k07.verify.{uuid.uuid4().hex}@k07.demo"
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "K07VerifyPass123!", "full_name": "K07 Verify"},
    )
    assert registered.status_code == 201, registered.text
    user_id = uuid.UUID(registered.json()["user"]["id"])
    access_token = registered.json()["access_token"]

    try:
        anonymous = client.post("/api/v1/auth/resend-verification")
        assert anonymous.status_code == 401
        assert _central_row(admin_db, email, "email_verification") is None

        response = client.post(
            "/api/v1/auth/resend-verification",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"message": "Verification email sent."}

        row = _central_row(admin_db, email, "email_verification")
        assert row is not None, "resend-verification must enqueue a central row"
        assert row["clinic_id"] is None
        assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
        plaintext = _decrypt_body(row["body"], kind="email_verification")
        match = TOKEN_RE.search(plaintext)
        assert match is not None
        raw_token = match.group(1)
        assert raw_token not in response.text

        assert run_auth_once() == 1
        assert [sent_to for sent_to, _, _ in sender.sent] == [email]
        assert raw_token in sender.sent[0][2]
        delivered = _central_row(admin_db, email, "email_verification")
        assert delivered is not None
        assert delivered["body"] == AUTH_TOKEN_BODY_REDACTED
    finally:
        _delete_user(admin_db, user_id)
