"""Central redaction for log records and diagnostic text (IR-10 / O7 / D-12).

Owner decision O7 (2026-11-08) approved ``hide_parameters=True`` on every
relevant engine, sanitized exception logging and a ban on secrets in logs,
traces, SQL parameters and error responses. This module supplies the
application-side redaction filter that backs that decision:

* known sensitive keys are replaced wholesale (including nested values);
* free-text secrets (bearer tokens, JWTs, DSNs, ``key=value`` pairs, e-mail
  addresses, SQL parameter blocks) are replaced in place;
* exception tracebacks are redacted before a formatter can emit them;
* non-sensitive diagnostics (method, path, status, correlation id, error type,
  durations) are preserved.

The filter is deliberately conservative: it never raises, and redaction
failures fall back to the original value only for values that cannot be
coerced to text.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"
REDACTED_EMAIL = "[REDACTED_EMAIL]"
REDACTED_PHONE = "[REDACTED_PHONE]"

# Owner-approved sensitive values (0.9 §14.8). Keys are normalised to
# lower-case with ``-`` folded to ``_`` before comparison.
SENSITIVE_KEYS = frozenset(
    {
        "access_token",
        "api_key",
        "api_keys",
        "apikey",
        "authorization",
        "authorization_header",
        "client_secret",
        "connection_string",
        "context",
        "context_hash",
        "context_id",
        "context_raw",
        "cookie",
        "cookies",
        "ctx",
        "database_url",
        "dsn",
        "hash",
        "hashes",
        "invite_token",
        "msisdn",
        "nonce",
        "nonces",
        "passwd",
        "password",
        "password_hash",
        "passwords",
        "phone",
        "phone_number",
        "private_key",
        "proof",
        "proof_hash",
        "proofs",
        "pwd",
        "recipient_phone",
        "refresh_hash",
        "refresh_token",
        "reset_token",
        "secret",
        "secret_key",
        "secrets",
        "session",
        "session_id",
        "session_ids",
        "set_cookie",
        "sid",
        "token",
        "token_hash",
        "tokens",
        "verification_token",
    }
)

_KEY_ALTERNATION = "|".join(
    sorted(
        (re.escape(key).replace("_", "[_-]") for key in SENSITIVE_KEYS),
        key=len,
        reverse=True,
    )
)

# ``token=...``, ``"password": "..."``, ``authorization: ...`` etc.
_KEY_VALUE_RE = re.compile(
    r"(?i)\b(" + _KEY_ALTERNATION + r")\b([\"']?\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&)\]}]+)"
)
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\b")
_DSN_RE = re.compile(r"(?i)\b(postgres(?:ql)?(?:\+[A-Za-z0-9_]+)?://)[^\s\"'<>]+")
_URI_CREDENTIALS_RE = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^\s:/@]+:[^\s/@]+@")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
# Only international/E.164-shaped numbers (leading ``+``) are matched, so
# ordinary integers such as timestamps and durations are not destroyed.
_PHONE_RE = re.compile(r"\+[1-9]\d{7,14}\b")
_SQL_BLOCK_RE = re.compile(r"(?is)\[SQL:\s.*?\]")
_PARAMETERS_BLOCK_RE = re.compile(r"(?is)\[parameters:\s.*?\]")

# LogRecord internals are not user data and must not be mutated by the filter.
_RECORD_INTERNALS = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "message",
        "module",
        "msecs",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


def _normalise_key(key: object) -> str:
    return str(key).strip().lower().replace("-", "_")


def is_sensitive_key(key: object) -> bool:
    """Return ``True`` when ``key`` names an owner-classified secret field."""
    return _normalise_key(key) in SENSITIVE_KEYS


def redact_text(value: str) -> str:
    """Redact free-text secrets from ``value`` while keeping diagnostics."""
    if not value:
        return value

    redacted = _BEARER_RE.sub(f"Bearer {REDACTED}", value)
    redacted = _JWT_RE.sub(REDACTED, redacted)
    redacted = _DSN_RE.sub(r"\1" + REDACTED, redacted)
    redacted = _URI_CREDENTIALS_RE.sub(r"\1" + REDACTED + "@", redacted)
    redacted = _SQL_BLOCK_RE.sub(f"[SQL: {REDACTED}]", redacted)
    redacted = _PARAMETERS_BLOCK_RE.sub(f"[parameters: {REDACTED}]", redacted)
    redacted = _KEY_VALUE_RE.sub(
        lambda match: match.group(1) + match.group(2) + REDACTED,
        redacted,
    )
    redacted = _EMAIL_RE.sub(REDACTED_EMAIL, redacted)
    redacted = _PHONE_RE.sub(REDACTED_PHONE, redacted)
    return redacted


def redact_value(value: Any) -> Any:
    """Recursively redact mappings, sequences and strings."""
    if isinstance(value, Mapping):
        return {key: _redact_field(key, item) for key, item in value.items()}
    if isinstance(value, bytes):
        return redact_text(value.decode("utf-8", errors="replace"))
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, tuple):
        return tuple(redact_value(item) for item in value)
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, set):
        return {redact_value(item) for item in value}
    if isinstance(value, frozenset):
        return frozenset(redact_value(item) for item in value)
    return value


def _redact_field(key: object, value: Any) -> Any:
    if is_sensitive_key(key):
        return REDACTED
    return redact_value(value)


class RedactionFilter(logging.Filter):
    """Sanitize a :class:`logging.LogRecord` before it reaches a formatter.

    The filter handles the formatted message, its arguments, structured
    ``extra`` fields and exception tracebacks. It never filters the record out,
    so security-relevant events are still emitted with sanitized diagnostics.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        # Format first, then redact. Redacting the template before ``%``-style
        # substitution could consume the placeholders and break formatting
        # (``TypeError: not all arguments converted``). ``getMessage`` is the
        # same value every formatter would emit, so redacting it is exact.
        try:
            message = record.getMessage()
        except Exception:  # pragma: no cover - defensive; never break logging
            message = str(record.msg)
        record.msg = redact_text(message)
        if record.args:
            record.args = ()

        for key, value in list(record.__dict__.items()):
            if key in _RECORD_INTERNALS:
                continue
            if isinstance(value, str | bytes | Mapping | list | tuple | set | frozenset):
                record.__dict__[key] = _redact_field(key, value)

        if record.exc_text:
            record.exc_text = redact_text(str(record.exc_text))
        elif record.exc_info:
            record.exc_text = redact_text(logging.Formatter().formatException(record.exc_info))
        return True


def add_redaction_filter(handler: logging.Handler) -> None:
    """Attach exactly one :class:`RedactionFilter` to ``handler``."""
    if not any(isinstance(existing, RedactionFilter) for existing in handler.filters):
        handler.addFilter(RedactionFilter())
