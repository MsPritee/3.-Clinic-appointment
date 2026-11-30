"""AF-14 central authentication outbox integration (DB-backed).

These tests prove that password-reset and email-verification messages enqueued
with ``clinic_id = NULL`` are:

* encrypted before the insert and persisted without the raw token,
* visible to, and processable by, the dedicated ``clinicflow_auth_worker``
  credential,
* invisible to the tenant runtime/workers, while tenant notifications remain
  invisible to the central worker,
* protected from modification/deletion by every other role,
* retried/redacted/fail-closed exactly like the AF-14 tenant path.

A simulated sender is used throughout; no real email is sent. The disposable
PostgreSQL fixture set is required.
"""

import base64
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import (
    SessionLocal,
    create_auth_worker_session,
    set_clinic_context,
)
from app.models.enums import OutboxStatus
from app.models.platform import NotificationOutbox
from app.services import notifications
from app.services.notifications import (
    AUTH_PAYLOAD_PREFIX,
    AUTH_TOKEN_BODY_REDACTED,
    OutboxKeyUnavailable,
    _decrypt_body,
    enqueue_auth_email,
    enqueue_email,
    process_outbox,
)
from app.tasks.email import EmailSender
from app.worker import run_auth_once

RESET_TOKEN = "central-reset-token-0123456789abcdef0123456789abcdef"
VERIFY_TOKEN = "central-verify-token-fedcba9876543210fedcba9876543210"
CENTRAL_UPDATE_COLUMNS = {
    "status",
    "attempts",
    "last_error",
    "scheduled_at",
    "sent_at",
    "body",
}
CENTRAL_KINDS = ("password_reset", "email_verification")


class _RecordingSender(EmailSender):
    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append((to, subject, body))


@pytest.fixture(autouse=True)
def _clean_outbox(admin_db: Session) -> Iterator[None]:
    admin_db.execute(text("DELETE FROM notification_outbox"))
    admin_db.commit()
    try:
        yield
    finally:
        admin_db.execute(text("DELETE FROM notification_outbox"))
        admin_db.commit()


def _clinic_id(admin_db: Session) -> uuid.UUID:
    value = admin_db.execute(text("SELECT id FROM clinics ORDER BY slug LIMIT 1")).scalar_one()
    return uuid.UUID(str(value))


def _row(admin_db: Session, dedupe: str) -> dict:
    return (
        admin_db.execute(
            text(
                "SELECT id, clinic_id, kind, body, dedupe_key, last_error, "
                "status, attempts, sent_at "
                "FROM notification_outbox WHERE dedupe_key = :dedupe"
            ),
            {"dedupe": dedupe},
        )
        .mappings()
        .one()
    )


def _count(admin_db: Session, dedupe: str) -> int:
    return admin_db.execute(
        text("SELECT count(*) FROM notification_outbox WHERE dedupe_key = :dedupe"),
        {"dedupe": dedupe},
    ).scalar_one()


def _tamper(body: str) -> str:
    key_id, _, encoded = body[len(AUTH_PAYLOAD_PREFIX) :].partition(":")
    blob = bytearray(base64.urlsafe_b64decode(encoded.encode("ascii")))
    blob[16] ^= 0x01
    return f"{AUTH_PAYLOAD_PREFIX}{key_id}:{base64.urlsafe_b64encode(bytes(blob)).decode('ascii')}"


@contextmanager
def _tenant_session(clinic_id: uuid.UUID) -> Iterator[Session]:
    db = SessionLocal()
    try:
        set_clinic_context(db, clinic_id)
        yield db
    finally:
        db.rollback()
        db.close()


def _enqueue_central(kind: str, token: str) -> str:
    dedupe = f"{kind}:{uuid.uuid4().hex}"
    inserted = enqueue_auth_email(
        recipient_email="account@example.invalid",
        subject="ClinicFlow authentication",
        body=f"Hello,\n\nOpen this link:\nhttps://app.example/auth?token={token}\n",
        kind=kind,
        dedupe_key=dedupe,
    )
    assert inserted is True
    return dedupe


def _assert_sqlstate(exc: DBAPIError, state: str = "42501") -> None:
    assert getattr(exc.value.orig, "sqlstate", None) == state, str(exc.value)


# ---------------------------------------------------------------------------
# Central enqueue: encrypted, processable, redacted after delivery
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("kind", "token"),
    [("password_reset", RESET_TOKEN), ("email_verification", VERIFY_TOKEN)],
)
def test_central_enqueue_creates_processable_encrypted_row(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch, kind: str, token: str
) -> None:
    dedupe = _enqueue_central(kind, token)

    row = _row(admin_db, dedupe)
    assert row["clinic_id"] is None
    assert row["kind"] == kind
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
    assert token not in row["body"]
    assert token not in row["dedupe_key"]
    assert row["last_error"] is None
    assert row["status"] == OutboxStatus.pending.value
    assert token in _decrypt_body(row["body"], kind=kind)

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 1
    finally:
        db.close()

    assert len(sender.sent) == 1
    assert token in sender.sent[0][2], "the token must reach the provider in memory"
    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.sent.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED
    assert row["sent_at"] is not None
    assert token not in row["body"]


def test_central_worker_entry_point_delivers(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    assert run_auth_once() == 1
    assert len(sender.sent) == 1
    assert RESET_TOKEN in sender.sent[0][2]
    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.sent.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED


# ---------------------------------------------------------------------------
# Worker isolation
# ---------------------------------------------------------------------------


def test_tenant_worker_cannot_read_or_claim_central_rows(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)
    clinic_id = _clinic_id(admin_db)
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    with _tenant_session(clinic_id) as db:
        assert db.execute(select(NotificationOutbox)).scalars().all() == []
        assert process_outbox(db) == 0

    # A tenant session without any context also sees nothing (fail closed).
    with SessionLocal() as db:
        assert db.execute(select(NotificationOutbox)).scalars().all() == []
        assert process_outbox(db) == 0

    assert sender.sent == []
    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.pending.value
    assert row["attempts"] == 0
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)


def test_central_worker_cannot_read_or_claim_tenant_rows(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    tenant_dedupe = f"appointment_confirmed:{uuid.uuid4().hex}"

    with _tenant_session(clinic_id) as db:
        enqueue_email(
            db,
            clinic_id=clinic_id,
            recipient_email="patient@example.invalid",
            subject="Appointment confirmed",
            body="Your appointment is confirmed.",
            kind="appointment_confirmed",
            dedupe_key=tenant_dedupe,
        )
        db.commit()

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    db = create_auth_worker_session()
    try:
        assert db.execute(select(NotificationOutbox)).scalars().all() == []
        assert process_outbox(db) == 0
    finally:
        db.close()
    assert sender.sent == []
    assert _row(admin_db, tenant_dedupe)["status"] == OutboxStatus.pending.value

    # The tenant worker still delivers its own notification.
    with _tenant_session(clinic_id) as db:
        assert process_outbox(db) == 1
    assert len(sender.sent) == 1
    assert _row(admin_db, tenant_dedupe)["status"] == OutboxStatus.sent.value


# ---------------------------------------------------------------------------
# Unauthorized roles cannot modify or delete central rows
# ---------------------------------------------------------------------------


def test_unauthorized_roles_cannot_modify_or_delete_central_rows(
    admin_db: Session, auth_db: Session, platform_db: Session
) -> None:
    dedupe = _enqueue_central("email_verification", VERIFY_TOKEN)
    original = _row(admin_db, dedupe)

    # Tenant runtime: RLS hides the row from UPDATE, and rejects a central INSERT.
    with SessionLocal() as db:
        updated = db.execute(
            text("UPDATE notification_outbox SET body = 'tampered' WHERE dedupe_key = :dedupe"),
            {"dedupe": dedupe},
        )
        assert updated.rowcount == 0
        db.rollback()
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(
                    "INSERT INTO notification_outbox "
                    "(id, clinic_id, kind, recipient_email, subject, body, scheduled_at, "
                    " status, attempts, dedupe_key, created_at) "
                    "VALUES (gen_random_uuid(), NULL, 'password_reset', "
                    " 'x@example.invalid', 's', 'body', now(), 'pending', 0, :dedupe, now())"
                ),
                {"dedupe": f"runtime:{uuid.uuid4().hex}"},
            )
        _assert_sqlstate(exc)
        db.rollback()

    # Authentication credential: no table DML at all.
    for statement in (
        "UPDATE notification_outbox SET body = 'tampered' WHERE dedupe_key = :dedupe",
        "DELETE FROM notification_outbox WHERE dedupe_key = :dedupe",
    ):
        with pytest.raises(DBAPIError) as exc:
            auth_db.execute(text(statement), {"dedupe": dedupe})
        _assert_sqlstate(exc)
        auth_db.rollback()

    # Platform credential: no outbox privileges.
    for statement in (
        "UPDATE notification_outbox SET body = 'tampered' WHERE dedupe_key = :dedupe",
        "DELETE FROM notification_outbox WHERE dedupe_key = :dedupe",
    ):
        with pytest.raises(DBAPIError) as exc:
            platform_db.execute(text(statement), {"dedupe": dedupe})
        _assert_sqlstate(exc)
        platform_db.rollback()

    after = _row(admin_db, dedupe)
    assert after["body"] == original["body"]
    assert after["status"] == original["status"]


def test_central_worker_has_no_insert_delete_or_kind_update(
    admin_db: Session,
) -> None:
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)
    db = create_auth_worker_session()
    try:
        for statement in (
            "DELETE FROM notification_outbox WHERE dedupe_key = :dedupe",
            "UPDATE notification_outbox SET kind = 'appointment_confirmed' "
            "WHERE dedupe_key = :dedupe",
            "UPDATE notification_outbox SET clinic_id = gen_random_uuid() "
            "WHERE dedupe_key = :dedupe",
            "INSERT INTO notification_outbox "
            "(id, clinic_id, kind, recipient_email, subject, body, scheduled_at, "
            " status, attempts, dedupe_key, created_at) "
            "VALUES (gen_random_uuid(), NULL, 'password_reset', "
            " 'x@example.invalid', 's', 'body', now(), 'pending', 0, :dedupe, now())",
        ):
            with pytest.raises(DBAPIError) as exc:
                db.execute(text(statement), {"dedupe": f"new:{uuid.uuid4().hex}"})
            _assert_sqlstate(exc)
            db.rollback()
    finally:
        db.close()
    assert _row(admin_db, dedupe)["status"] == OutboxStatus.pending.value


# ---------------------------------------------------------------------------
# Duplicate control
# ---------------------------------------------------------------------------


def test_duplicate_central_enqueue_is_controlled(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    common = {
        "recipient_email": "account@example.invalid",
        "subject": "ClinicFlow authentication",
        "body": f"https://app.example/auth?token={RESET_TOKEN}",
        "kind": "password_reset",
        "dedupe_key": dedupe,
    }
    assert enqueue_auth_email(**common) is True
    assert enqueue_auth_email(**common) is False
    assert _count(admin_db, dedupe) == 1

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 1
        assert process_outbox(db) == 0
    finally:
        db.close()
    assert len(sender.sent) == 1


# ---------------------------------------------------------------------------
# Crash / retry / redaction
# ---------------------------------------------------------------------------


def test_crash_after_send_leaves_only_ciphertext_then_retry_redacts(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)
    crash_sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: crash_sender)

    crashing = create_auth_worker_session()
    try:
        monkeypatch.setattr(
            crashing, "commit", lambda: (_ for _ in ()).throw(RuntimeError("crash"))
        )
        with pytest.raises(RuntimeError):
            process_outbox(crashing)
        crashing.rollback()
    finally:
        crashing.close()

    assert len(crash_sender.sent) == 1
    assert RESET_TOKEN in crash_sender.sent[0][2]
    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.pending.value
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
    assert RESET_TOKEN not in row["body"]
    assert row["last_error"] is None

    retry_sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: retry_sender)
    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 1
    finally:
        db.close()
    assert len(retry_sender.sent) == 1
    assert RESET_TOKEN in retry_sender.sent[0][2]

    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.sent.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED
    assert row["attempts"] == 1
    assert row["last_error"] is None

    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 0
    finally:
        db.close()
    assert len(retry_sender.sent) == 1


def test_terminal_failure_redacts_token(admin_db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)
    sender = _RecordingSender(error=RuntimeError(f"smtp rejected token={RESET_TOKEN}"))
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    for attempt in range(1, 6):
        admin_db.execute(
            text("UPDATE notification_outbox SET scheduled_at = now() WHERE dedupe_key = :dedupe"),
            {"dedupe": dedupe},
        )
        admin_db.commit()
        db = create_auth_worker_session()
        try:
            assert process_outbox(db) == 0
        finally:
            db.close()
        row = _row(admin_db, dedupe)
        assert row["attempts"] == attempt

    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.failed.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED
    assert RESET_TOKEN not in row["body"]
    assert RESET_TOKEN not in (row["last_error"] or "")
    assert "[REDACTED]" in (row["last_error"] or "")
    assert len(sender.sent) == 0


# ---------------------------------------------------------------------------
# Fail-closed crypto
# ---------------------------------------------------------------------------


def test_missing_key_prevents_central_plaintext_persistence(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    monkeypatch.setattr(settings, "auth_outbox_key", "")
    monkeypatch.setattr(settings, "secret_key", "")

    with pytest.raises(OutboxKeyUnavailable):
        enqueue_auth_email(
            recipient_email="account@example.invalid",
            subject="ClinicFlow authentication",
            body=f"https://app.example/auth?token={RESET_TOKEN}",
            kind="password_reset",
            dedupe_key=dedupe,
        )
    assert _count(admin_db, dedupe) == 0


def test_tampered_central_ciphertext_fails_closed(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    dedupe = _enqueue_central("email_verification", VERIFY_TOKEN)
    original = _row(admin_db, dedupe)["body"]
    admin_db.execute(
        text("UPDATE notification_outbox SET body = :body WHERE dedupe_key = :dedupe"),
        {"body": _tamper(original), "dedupe": dedupe},
    )
    admin_db.commit()

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 0
    finally:
        db.close()

    assert sender.sent == []
    row = _row(admin_db, dedupe)
    assert row["last_error"] == "decryption_failed"
    assert row["status"] == OutboxStatus.pending.value
    assert VERIFY_TOKEN not in row["body"]


def test_wrong_key_fails_closed_without_sending(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "auth_outbox_key", "central-key-A")
    monkeypatch.setattr(settings, "auth_outbox_previous_keys", "")
    dedupe = _enqueue_central("password_reset", RESET_TOKEN)

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    monkeypatch.setattr(settings, "auth_outbox_key", "central-key-B")
    db = create_auth_worker_session()
    try:
        assert process_outbox(db) == 0
    finally:
        db.close()

    assert sender.sent == []
    row = _row(admin_db, dedupe)
    assert row["last_error"] == "decryption_failed"
    assert RESET_TOKEN not in row["body"]


# ---------------------------------------------------------------------------
# Catalog contract: role, grants and policies
# ---------------------------------------------------------------------------


def test_central_worker_role_grants_and_policies(admin_db: Session, auth_worker_role: str) -> None:
    attrs = admin_db.execute(
        text(
            "SELECT rolcanlogin, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolbypassrls "
            "FROM pg_roles WHERE rolname = :role"
        ),
        {"role": auth_worker_role},
    ).one()
    assert tuple(attrs) == (True, False, False, False, False, False)
    assert (
        admin_db.execute(
            text(
                "SELECT count(*) FROM pg_auth_members "
                "WHERE member = CAST(:role AS regrole) OR roleid = CAST(:role AS regrole)"
            ),
            {"role": auth_worker_role},
        ).scalar_one()
        == 0
    )
    assert (
        admin_db.execute(
            text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
            {"role": auth_worker_role},
        ).scalar_one()
        is False
    )
    assert (
        admin_db.execute(
            text("SELECT has_schema_privilege(:role, 'public', 'USAGE')"),
            {"role": auth_worker_role},
        ).scalar_one()
        is True
    )

    table_privileges = {
        privilege
        for (privilege,) in admin_db.execute(
            text(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = :role AND table_name = 'notification_outbox'"
            ),
            {"role": auth_worker_role},
        ).fetchall()
    }
    assert table_privileges == {"SELECT"}

    # ``role_column_grants`` expands table-level grants to every column, so the
    # UPDATE filter isolates the narrow column grant; a table-level UPDATE would
    # list every column and fail the equality below.
    column_privileges = {
        column
        for (column,) in admin_db.execute(
            text(
                "SELECT column_name FROM information_schema.role_column_grants "
                "WHERE grantee = :role AND table_name = 'notification_outbox' "
                "AND privilege_type = 'UPDATE'"
            ),
            {"role": auth_worker_role},
        ).fetchall()
    }
    assert column_privileges == set(CENTRAL_UPDATE_COLUMNS)
    assert (
        admin_db.execute(
            text("SELECT has_table_privilege(:role, 'public.notification_outbox', 'UPDATE')"),
            {"role": auth_worker_role},
        ).scalar_one()
        is False
    )

    policies = {
        name: (cmd, qual, with_check)
        for name, cmd, qual, with_check in admin_db.execute(
            text(
                "SELECT policyname, cmd, qual, with_check FROM pg_policies "
                "WHERE schemaname = 'public' AND tablename = 'notification_outbox'"
            )
        ).fetchall()
    }
    assert set(policies) == {
        "outbox_isolation",
        "auth_worker_outbox_select",
        "auth_worker_outbox_update",
    }
    assert policies["auth_worker_outbox_select"][0] == "SELECT"
    assert policies["auth_worker_outbox_update"][0] == "UPDATE"
    for name in ("auth_worker_outbox_select", "auth_worker_outbox_update"):
        _, qual, with_check = policies[name]
        combined = f"{qual or ''} {with_check or ''}"
        assert "clinic_id IS NULL" in combined
        assert "password_reset" in combined
        assert "email_verification" in combined
    # Tenant policy remains unchanged and non-null/fail-closed.
    tenant_qual = policies["outbox_isolation"][1] or ""
    assert "current_clinic_id" in tenant_qual
    assert "IS NOT NULL" in tenant_qual

    # No FORCE RLS was introduced.
    assert (
        admin_db.execute(
            text(
                "SELECT relforcerowsecurity FROM pg_class "
                "WHERE oid = 'public.notification_outbox'::regclass"
            )
        ).scalar_one()
        is False
    )

    # The enqueue function is definer-owned, pinned, and auth-only.
    owner, security_definer, config = admin_db.execute(
        text(
            "SELECT r.rolname, p.prosecdef, p.proconfig FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "JOIN pg_roles r ON r.oid = p.proowner "
            "WHERE n.nspname = 'app' AND p.proname = 'auth_outbox_enqueue'"
        )
    ).one()
    assert owner == "clinicflow_definer"
    assert security_definer is True
    assert config is not None and "search_path=pg_catalog, public" in config
    function = "app.auth_outbox_enqueue(text, text, text, text, text, timestamptz)"
    assert (
        admin_db.execute(
            text("SELECT has_function_privilege('clinicflow_auth', :fn, 'EXECUTE')"),
            {"fn": function},
        ).scalar_one()
        is True
    )
    for denied in (
        "clinicflow_app",
        "clinicflow_rls_runtime",
        "clinicflow_platform",
        "clinicflow_auth_worker",
        "public",
    ):
        assert (
            admin_db.execute(
                text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                {"role": denied, "fn": function},
            ).scalar_one()
            is False
        ), f"{denied} must not execute the central enqueue function"


def test_central_enqueue_function_rejects_wrong_kind_and_tenant_scope(
    auth_db: Session,
) -> None:
    with pytest.raises(DBAPIError) as exc:
        auth_db.execute(
            text(
                "SELECT app.auth_outbox_enqueue("
                ":p_kind, :p_recipient_email, :p_subject, :p_body, "
                ":p_dedupe_key, :p_scheduled_at)"
            ),
            {
                "p_kind": "appointment_confirmed",
                "p_recipient_email": "x@example.invalid",
                "p_subject": "s",
                "p_body": "body",
                "p_dedupe_key": f"bad:{uuid.uuid4().hex}",
                "p_scheduled_at": None,
            },
        )
    _assert_sqlstate(exc, "22023")
    auth_db.rollback()
