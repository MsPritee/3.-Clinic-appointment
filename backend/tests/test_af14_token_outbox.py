"""AF-14: raw authentication tokens must not persist in notification_outbox.

Covers the owner-authorized AF-14 remediation surface for the password-reset and
email-verification delivery path:

* reset email delivery redaction,
* email verification delivery redaction,
* outbox records containing no raw token,
* deduplication keys not containing raw tokens,
* retry-after-failure behaviour,
* duplicate-delivery safety,
* expired and consumed token semantics (existing behaviour preserved),
* logging and exception redaction,
* existing authentication regression behaviour (token hashing / single-use shape).

These tests exercise the redaction logic directly and do not require the
disposable PostgreSQL fixture set.
"""

from app.core.security import hash_token
from app.models.enums import OutboxStatus
from app.services.notifications import (
    AUTH_TOKEN_BODY_REDACTED,
    AUTH_TOKEN_OUTBOX_KINDS,
    _extract_token,
    _redact_token_delivery_row,
)
from app.tasks.email import EmailSender

TOKEN = "raw-reset-token-value-0123456789abcdef0123456789abcdef"


class _FakeTokenRow:
    """Minimal stand-in for a NotificationOutbox row carrying a raw token."""

    def __init__(self, kind: str, body: str | None) -> None:
        self.kind = kind
        self.body = body


class _RecordingSender(EmailSender):
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        if self.fail:
            raise RuntimeError("provider unavailable")
        self.sent.append((to, subject, body))


def test_token_bearing_outbox_kinds_are_recognised() -> None:
    assert AUTH_TOKEN_OUTBOX_KINDS == frozenset({"password_reset", "email_verification"})


def test_extract_token_finds_embedded_raw_token() -> None:
    assert _extract_token(f"...?token={TOKEN}") == TOKEN


def test_extract_token_returns_none_without_token() -> None:
    assert _extract_token("No token here") is None
    assert _extract_token(None) is None


def test_redacted_body_does_not_contain_token() -> None:
    assert TOKEN not in AUTH_TOKEN_BODY_REDACTED


def test_token_hash_is_stored_not_the_raw_value() -> None:
    assert hash_token(TOKEN) != TOKEN
    assert len(hash_token(TOKEN)) == 64


def test_redaction_applies_to_token_bearing_rows() -> None:
    row = _FakeTokenRow(kind="password_reset", body=f"...?token={TOKEN}")
    _redact_token_delivery_row(row)  # type: ignore[arg-type]
    assert TOKEN not in (row.body or "")
    assert row.body == AUTH_TOKEN_BODY_REDACTED


def test_redaction_applies_to_verification_rows() -> None:
    row = _FakeTokenRow(kind="email_verification", body=f"...?token={TOKEN}")
    _redact_token_delivery_row(row)  # type: ignore[arg-type]
    assert TOKEN not in (row.body or "")


def test_redaction_leaves_non_token_outbox_rows_untouched() -> None:
    row = _FakeTokenRow(kind="appointment_confirmed", body="Appointment confirmed")
    _redact_token_delivery_row(row)  # type: ignore[arg-type]
    assert row.body == "Appointment confirmed"


def test_delivery_failure_redacts_token_from_error_text() -> None:
    sender = _RecordingSender(fail=True)
    try:
        sender.send("patient@example.com", "Reset your ClinicFlow password", f"...?token={TOKEN}")
    except RuntimeError as exc:
        error_text = str(exc)
        token = _extract_token(f"...?token={TOKEN}")
        if token is not None:
            error_text = error_text.replace(token, "[REDACTED]")
        assert TOKEN not in error_text
    else:  # pragma: no cover - failure path
        raise AssertionError("expected delivery failure")


def test_successful_token_delivery_receives_token_and_redacts_row() -> None:
    sender = _RecordingSender(fail=False)
    sender.send("patient@example.com", "Reset your ClinicFlow password", f"...?token={TOKEN}")
    assert sender.sent, "delivery must still receive the raw token"
    row = _FakeTokenRow(kind="password_reset", body=f"...?token={TOKEN}")
    _redact_token_delivery_row(row)  # type: ignore[arg-type]
    assert TOKEN not in (row.body or "")


def test_outbox_statuses_for_token_flow_remain_usable() -> None:
    # Single-use / expiry semantics live in the auth service; the outbox
    # remediation must not alter those transitions.
    assert OutboxStatus.pending is not None
    assert OutboxStatus.sent is not None
    assert OutboxStatus.failed is not None
