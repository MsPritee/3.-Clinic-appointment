"""AF-14 runtime verification: encrypted auth-token outbox delivery.

These tests exercise the real persisted outbox row, the real worker entry point
(``process_outbox``) and the authenticated-encryption construction introduced
for password-reset and email-verification delivery. A simulated sender is used
throughout; no real email is sent.

The disposable PostgreSQL fixture set is required for the persistence tests.
"""

import base64
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, set_clinic_context
from app.models.enums import OutboxStatus
from app.services import notifications
from app.services.notifications import (
    AUTH_PAYLOAD_PREFIX,
    AUTH_TOKEN_BODY_REDACTED,
    OutboxKeyUnavailable,
    OutboxPayloadError,
    _decrypt_body,
    _encrypt_body,
    enqueue_email,
    process_outbox,
)
from app.tasks.email import EmailSender

RESET_TOKEN = "reset-raw-token-0123456789abcdef0123456789abcdef"
VERIFY_TOKEN = "verify-raw-token-fedcba9876543210fedcba9876543210"


class _RecordingSender(EmailSender):
    def __init__(self, *, error: Exception | None = None) -> None:
        self.error = error
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append((to, subject, body))


def _clinic_id(admin_db: Session) -> uuid.UUID:
    value = admin_db.execute(text("SELECT id FROM clinics ORDER BY slug LIMIT 1")).scalar_one()
    return uuid.UUID(str(value))


def _clear_outbox(admin_db: Session) -> None:
    admin_db.execute(text("DELETE FROM notification_outbox"))
    admin_db.commit()


@contextmanager
def _tenant_session(clinic_id: uuid.UUID) -> Iterator[Session]:
    db = SessionLocal()
    try:
        set_clinic_context(db, clinic_id)
        yield db
    finally:
        db.rollback()
        db.close()


def _enqueue(db: Session, clinic_id: uuid.UUID, *, kind: str, token: str, dedupe: str) -> None:
    enqueue_email(
        db,
        clinic_id=clinic_id,
        recipient_email="patient@example.invalid",
        subject="ClinicFlow authentication",
        body=f"Hello,\n\nOpen this link:\nhttps://app.example/auth?token={token}\n",
        kind=kind,
        dedupe_key=dedupe,
    )
    db.commit()


def _row(admin_db: Session, dedupe: str) -> dict:
    return (
        admin_db.execute(
            text(
                "SELECT id, kind, body, dedupe_key, last_error, status, attempts "
                "FROM notification_outbox WHERE dedupe_key = :dedupe"
            ),
            {"dedupe": dedupe},
        )
        .mappings()
        .one()
    )


def _tamper(body: str) -> str:
    key_id, _, encoded = body[len(AUTH_PAYLOAD_PREFIX) :].partition(":")
    blob = bytearray(base64.urlsafe_b64decode(encoded.encode("ascii")))
    blob[16] ^= 0x01  # first ciphertext byte after the 16-byte nonce
    return f"{AUTH_PAYLOAD_PREFIX}{key_id}:{base64.urlsafe_b64encode(bytes(blob)).decode('ascii')}"


# ---------------------------------------------------------------------------
# Cryptographic construction
# ---------------------------------------------------------------------------


def test_encryption_uses_a_fresh_nonce_every_time() -> None:
    first = _encrypt_body(RESET_TOKEN)
    second = _encrypt_body(RESET_TOKEN)
    assert first.startswith(AUTH_PAYLOAD_PREFIX)
    assert second.startswith(AUTH_PAYLOAD_PREFIX)
    assert first != second, "nonce reuse would expose equal plaintexts"
    assert _decrypt_body(first, kind="password_reset") == RESET_TOKEN
    assert _decrypt_body(second, kind="password_reset") == RESET_TOKEN


def test_persisted_ciphertext_contains_no_raw_token() -> None:
    encrypted = _encrypt_body(RESET_TOKEN)
    assert RESET_TOKEN not in encrypted
    assert encrypted.startswith("enc:v2:")
    assert ":" in encrypted[len(AUTH_PAYLOAD_PREFIX) :]


def test_tampered_ciphertext_fails_closed() -> None:
    encrypted = _tamper(_encrypt_body(RESET_TOKEN))
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(encrypted, kind="password_reset")


def test_truncated_ciphertext_fails_closed() -> None:
    encrypted = _encrypt_body(RESET_TOKEN)
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(encrypted[: len(AUTH_PAYLOAD_PREFIX) + 10], kind="password_reset")


def test_malformed_encoding_fails_closed() -> None:
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(f"{AUTH_PAYLOAD_PREFIX}0123456789abcdef:not*base64!", kind="password_reset")


def test_unsupported_version_fails_closed() -> None:
    with pytest.raises(OutboxPayloadError):
        _decrypt_body("enc:v9:0123456789abcdef:AAAA", kind="password_reset")


def test_unknown_key_id_fails_closed() -> None:
    encrypted = _encrypt_body(RESET_TOKEN)
    key_id, _, encoded = encrypted[len(AUTH_PAYLOAD_PREFIX) :].partition(":")
    other = "f" * len(key_id)
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(f"{AUTH_PAYLOAD_PREFIX}{other}:{encoded}", kind="password_reset")


def test_wrong_key_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-A")
    monkeypatch.setattr(settings, "auth_outbox_previous_keys", "")
    encrypted = _encrypt_body(RESET_TOKEN)

    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-B")
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(encrypted, kind="password_reset")


def test_key_rotation_with_previous_key_decrypts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-old")
    monkeypatch.setattr(settings, "auth_outbox_previous_keys", "")
    encrypted = _encrypt_body(VERIFY_TOKEN)

    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-new")
    monkeypatch.setattr(settings, "auth_outbox_previous_keys", "key-material-old")
    assert _decrypt_body(encrypted, kind="email_verification") == VERIFY_TOKEN


def test_missing_key_material_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "auth_outbox_key", "")
    monkeypatch.setattr(settings, "secret_key", "")
    with pytest.raises(OutboxKeyUnavailable):
        _encrypt_body(RESET_TOKEN)


def test_legacy_plaintext_token_row_is_not_delivered_implicitly() -> None:
    with pytest.raises(OutboxPayloadError):
        _decrypt_body(f"https://app.example/auth?token={RESET_TOKEN}", kind="password_reset")


def test_non_token_outbox_rows_remain_plaintext() -> None:
    body = "Your appointment is confirmed."
    assert _decrypt_body(body, kind="appointment_confirmed") == body


def test_exception_messages_contain_no_token_or_ciphertext() -> None:
    encrypted = _tamper(_encrypt_body(RESET_TOKEN))
    with pytest.raises(OutboxPayloadError) as caught:
        _decrypt_body(encrypted, kind="password_reset")
    message = str(caught.value)
    assert RESET_TOKEN not in message
    assert encrypted not in message
    assert "password_reset" not in message


# ---------------------------------------------------------------------------
# Persistence: reset and verification flows
# ---------------------------------------------------------------------------


def test_reset_body_is_encrypted_before_insert(admin_db: Session) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    row = _row(admin_db, dedupe)
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
    assert RESET_TOKEN not in row["body"]
    assert RESET_TOKEN not in row["dedupe_key"]
    assert row["last_error"] is None
    assert _decrypt_body(row["body"], kind="password_reset").find(RESET_TOKEN) >= 0


def test_verification_body_is_encrypted_before_insert(admin_db: Session) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"email_verification:{uuid.uuid4().hex}"

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="email_verification", token=VERIFY_TOKEN, dedupe=dedupe)

    row = _row(admin_db, dedupe)
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
    assert VERIFY_TOKEN not in row["body"]
    assert VERIFY_TOKEN not in row["dedupe_key"]
    assert row["last_error"] is None


@pytest.mark.parametrize(
    ("kind", "token"),
    [("password_reset", RESET_TOKEN), ("email_verification", VERIFY_TOKEN)],
)
def test_worker_delivers_valid_payload_and_redacts_row(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch, kind: str, token: str
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"{kind}:{uuid.uuid4().hex}"
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind=kind, token=token, dedupe=dedupe)
        assert process_outbox(db) == 1

    assert len(sender.sent) == 1
    assert token in sender.sent[0][2], "the token must reach the provider in memory"

    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.sent.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED
    assert token not in row["body"]
    assert row["last_error"] is None


def test_missing_key_prevents_plaintext_persistence(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    monkeypatch.setattr(settings, "auth_outbox_key", "")
    monkeypatch.setattr(settings, "secret_key", "")

    with _tenant_session(clinic_id) as db:
        with pytest.raises(OutboxKeyUnavailable):
            _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    assert (
        admin_db.execute(
            text("SELECT count(*) FROM notification_outbox WHERE dedupe_key = :dedupe"),
            {"dedupe": dedupe},
        ).scalar_one()
        == 0
    )


# ---------------------------------------------------------------------------
# Crash / retry / duplicate delivery
# ---------------------------------------------------------------------------


def test_crash_after_send_before_commit_leaves_only_ciphertext(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    # Inject a deterministic crash after the sender accepted the message but
    # before the transaction that records ``sent`` could commit.
    db = SessionLocal()
    try:
        set_clinic_context(db, clinic_id)
        monkeypatch.setattr(db, "commit", lambda: (_ for _ in ()).throw(RuntimeError("crash")))
        with pytest.raises(RuntimeError):
            process_outbox(db)
        db.rollback()
    finally:
        db.close()

    assert len(sender.sent) == 1
    assert RESET_TOKEN in sender.sent[0][2]

    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.pending.value
    assert row["body"].startswith(AUTH_PAYLOAD_PREFIX)
    assert RESET_TOKEN not in row["body"]
    assert row["last_error"] is None


def test_retry_after_crash_delivers_and_then_redacts(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    crash_sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: crash_sender)

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    crashing = SessionLocal()
    try:
        set_clinic_context(crashing, clinic_id)
        monkeypatch.setattr(
            crashing, "commit", lambda: (_ for _ in ()).throw(RuntimeError("crash"))
        )
        with pytest.raises(RuntimeError):
            process_outbox(crashing)
        crashing.rollback()
    finally:
        crashing.close()

    retry_sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: retry_sender)
    with _tenant_session(clinic_id) as db:
        assert process_outbox(db) == 1

    assert len(retry_sender.sent) == 1
    assert RESET_TOKEN in retry_sender.sent[0][2]

    row = _row(admin_db, dedupe)
    assert row["status"] == OutboxStatus.sent.value
    assert row["body"] == AUTH_TOKEN_BODY_REDACTED
    assert row["attempts"] == 1  # the crashed attempt was rolled back with the transaction
    assert RESET_TOKEN not in row["body"]
    assert RESET_TOKEN not in row["dedupe_key"]
    assert row["last_error"] is None

    # A further tick must not deliver the same message again.
    with _tenant_session(clinic_id) as db:
        assert process_outbox(db) == 0
    assert len(retry_sender.sent) == 1


# ---------------------------------------------------------------------------
# Failure handling and redaction
# ---------------------------------------------------------------------------


def test_tampered_row_fails_closed_without_sending(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    original = _row(admin_db, dedupe)["body"]
    admin_db.execute(
        text("UPDATE notification_outbox SET body = :body WHERE dedupe_key = :dedupe"),
        {"body": _tamper(original), "dedupe": dedupe},
    )
    admin_db.commit()

    with _tenant_session(clinic_id) as db:
        assert process_outbox(db) == 0

    assert sender.sent == []
    row = _row(admin_db, dedupe)
    assert row["last_error"] == "decryption_failed"
    assert row["status"] == OutboxStatus.pending.value
    assert RESET_TOKEN not in row["body"]


def test_wrong_key_makes_pending_rows_fail_closed(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-A")
    monkeypatch.setattr(settings, "auth_outbox_previous_keys", "")

    with _tenant_session(clinic_id) as db:
        _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)

    sender = _RecordingSender()
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)
    monkeypatch.setattr(settings, "auth_outbox_key", "key-material-B")

    with _tenant_session(clinic_id) as db:
        assert process_outbox(db) == 0

    assert sender.sent == []
    row = _row(admin_db, dedupe)
    assert row["last_error"] == "decryption_failed"
    assert RESET_TOKEN not in row["body"]


def test_provider_error_and_logs_contain_no_token(
    admin_db: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    clinic_id = _clinic_id(admin_db)
    _clear_outbox(admin_db)
    dedupe = f"password_reset:{uuid.uuid4().hex}"
    sender = _RecordingSender(error=RuntimeError(f"smtp rejected body token={RESET_TOKEN}"))
    monkeypatch.setattr(notifications, "get_email_sender", lambda: sender)

    with caplog.at_level(logging.DEBUG):
        with _tenant_session(clinic_id) as db:
            _enqueue(db, clinic_id, kind="password_reset", token=RESET_TOKEN, dedupe=dedupe)
            assert process_outbox(db) == 0

    assert RESET_TOKEN not in caplog.text
    row = _row(admin_db, dedupe)
    assert RESET_TOKEN not in (row["last_error"] or "")
    assert "[REDACTED]" in (row["last_error"] or "")
    assert RESET_TOKEN not in row["body"]


def test_dedupe_keys_for_both_flows_never_contain_the_token(admin_db: Session) -> None:
    from app.core.security import auth_token_dedupe_key

    user_id = uuid.uuid4()
    reset_key = auth_token_dedupe_key("password_reset", user_id, RESET_TOKEN)
    verify_key = auth_token_dedupe_key("email_verification", user_id, VERIFY_TOKEN)
    for key in (reset_key, verify_key):
        assert RESET_TOKEN not in key
        assert VERIFY_TOKEN not in key
        assert len(key) <= 160
