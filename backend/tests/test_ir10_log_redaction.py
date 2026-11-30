"""IR-10 regression tests: SQL parameter hiding and log redaction.

Scope (IR-10 / O7 / D-12):

* every application engine is created with ``hide_parameters=True``;
* SQLAlchemy statement logs and exception text conceal bound values;
* application log records, structured extras and tracebacks are redacted;
* nested structures are handled;
* non-sensitive diagnostics survive redaction;
* the unhandled-exception handler returns a static error and logs only
  diagnostics (type, route, status, correlation id), never ``str(exc)``.

These tests deliberately use in-memory SQLite and local log capture. They do not
need the disposable PostgreSQL fixture, so they can run while that cluster is
unavailable (pytest still triggers the autouse session fixture in this repo).
The file can also be executed directly: ``python tests/test_ir10_log_redaction.py``.
"""

from __future__ import annotations

import ast
import json
import logging
import sys
import tempfile
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.core.logging import JsonFormatter
from app.core.redaction import (
    REDACTED,
    REDACTED_EMAIL,
    REDACTED_PHONE,
    RedactionFilter,
    add_redaction_filter,
    redact_text,
    redact_value,
)
from app.db import session as db_session

BACKEND_DIR = Path(__file__).resolve().parents[1]

SECRET = "S3cr3t-P@ssw0rd-value"
TOKEN = "raw-access-token-0123456789abcdef"
SESSION_ID = "sess-0123456789abcdef"
NONCE = "nonce-0123456789abcdef"
HASH = "a" * 64
EMAIL = "patient@example.com"
PHONE = "+15551234567"
API_KEY = "sk-live-0123456789abcdef"
BEARER = "Bearer abcdefghijklmnopqrstuvwxyz0123456789"
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJlLXZhbHVl"
DSN = "postgresql+psycopg://clinic_app:supersecret@db.internal:5432/clinicflow"
SENTRY_DSN = "https://publickey:secretkey@o123456.ingest.sentry.io/789"
BIND_SECRET = "BOUND-PARAMETER-SECRET-123"


class _CaptureHandler(logging.Handler):
    """Collect records and formatted output for assertions."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []
        self.output: list[str] = []
        self.setFormatter(logging.Formatter("%(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)
        self.output.append(self.format(record))


def _capture_sqlalchemy_logs(engine) -> str:
    logger = logging.getLogger("sqlalchemy.engine.Engine")
    handler = _CaptureHandler()
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT :secret AS value"), {"secret": BIND_SECRET})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
    return "\n".join(handler.output)


def _ast_has_boolean_keyword(path: Path, function_name: str, keyword: str) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if name != function_name:
            continue
        for item in node.keywords:
            if (
                item.arg == keyword
                and isinstance(item.value, ast.Constant)
                and item.value.value is True
            ):
                return True
    return False


def _calls_missing_boolean_keyword(path: Path, function_names: set[str], keyword: str) -> list[int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    missing: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        if name not in function_names:
            continue
        has_keyword = any(
            item.arg == keyword
            and isinstance(item.value, ast.Constant)
            and item.value.value is True
            for item in node.keywords
        )
        if not has_keyword:
            missing.append(node.lineno)
    return missing


# ---------------------------------------------------------------------------
# Engine configuration
# ---------------------------------------------------------------------------


def test_every_repository_engine_hides_parameters() -> None:
    paths = sorted((BACKEND_DIR / "app").rglob("*.py"))
    paths.extend(sorted((BACKEND_DIR / "tests").rglob("*.py")))
    paths.append(BACKEND_DIR / "alembic" / "env.py")
    missing = {
        str(path.relative_to(BACKEND_DIR)): lines
        for path in paths
        if (
            lines := _calls_missing_boolean_keyword(
                path,
                {"create_engine", "create_async_engine", "engine_from_config"},
                "hide_parameters",
            )
        )
    }
    assert not missing


def test_runtime_engine_hides_parameters() -> None:
    assert db_session.engine.hide_parameters is True


def test_platform_and_auth_engines_hide_parameters() -> None:
    platform_url = (
        "postgresql+psycopg://clinicflow_platform:platform-secret@127.0.0.1:55432/"
        "clinicflow_rls_test"
    )
    auth_url = (
        "postgresql+psycopg://clinicflow_auth:auth-secret@127.0.0.1:55432/clinicflow_rls_test"
    )
    original_platform = db_session.settings.database_platform_url
    original_auth = db_session.settings.database_auth_url
    db_session.reset_platform_engine()
    db_session.reset_auth_engine()
    try:
        db_session.settings.database_platform_url = platform_url
        db_session.settings.database_auth_url = auth_url
        platform_engine = db_session.get_platform_engine()
        auth_engine = db_session.get_auth_engine()
        assert platform_engine.hide_parameters is True
        assert auth_engine.hide_parameters is True
    finally:
        db_session.settings.database_platform_url = original_platform
        db_session.settings.database_auth_url = original_auth
        db_session.reset_platform_engine()
        db_session.reset_auth_engine()


def test_migration_and_test_admin_engines_hide_parameters() -> None:
    # Alembic's engine is built by ``engine_from_config`` and never imported at
    # runtime, and conftest executes its engine at import time, so verify the
    # literal configuration with an AST check instead of a live connection.
    assert _ast_has_boolean_keyword(
        BACKEND_DIR / "alembic" / "env.py", "engine_from_config", "hide_parameters"
    )
    assert _ast_has_boolean_keyword(
        BACKEND_DIR / "tests" / "conftest.py", "create_engine", "hide_parameters"
    )


# ---------------------------------------------------------------------------
# SQL statement logs and exception text
# ---------------------------------------------------------------------------


def test_sql_statement_log_conceals_bound_parameters() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", hide_parameters=True, future=True)
    output = _capture_sqlalchemy_logs(engine)
    engine.dispose()
    assert BIND_SECRET not in output
    assert "parameters hidden due to hide_parameters=True" in output


def test_sqlalchemy_exception_text_conceals_bound_parameters() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", hide_parameters=True, future=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE ir10_unique (value TEXT UNIQUE)"))
            connection.execute(
                text("INSERT INTO ir10_unique (value) VALUES (:value)"),
                {"value": BIND_SECRET},
            )
            try:
                connection.execute(
                    text("INSERT INTO ir10_unique (value) VALUES (:value)"),
                    {"value": BIND_SECRET},
                )
            except IntegrityError as exc:
                message = str(exc)
                assert BIND_SECRET not in message
                assert "parameters hidden due to hide_parameters=True" in message
                # Diagnostics stay useful: the error class and SQL remain.
                assert "IntegrityError" in message
                assert "INSERT INTO ir10_unique" in message
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# Application log redaction
# ---------------------------------------------------------------------------


def test_redact_text_removes_owner_classified_secrets() -> None:
    line = (
        f"login failed password={SECRET} token={TOKEN} session_id={SESSION_ID} "
        f"nonce={NONCE} password_hash={HASH} phone={PHONE} email={EMAIL} "
        f"authorization: {BEARER} jwt={JWT} dsn={DSN} api-key={API_KEY} "
        f"sentry={SENTRY_DSN}"
    )
    redacted = redact_text(line)
    for value in (
        SECRET,
        TOKEN,
        SESSION_ID,
        NONCE,
        HASH,
        PHONE,
        EMAIL,
        BEARER,
        JWT,
        DSN,
        API_KEY,
        SENTRY_DSN,
    ):
        assert value not in redacted
    assert redacted.startswith("login failed")
    assert "password=" in redacted


def test_filter_redacts_formatted_arguments_without_breaking_printf() -> None:
    record = logging.LogRecord(
        "clinicflow.test",
        logging.WARNING,
        __file__,
        1,
        "auth failed password=%s token=%s",
        (SECRET, TOKEN),
        None,
    )
    assert RedactionFilter().filter(record) is True
    message = record.getMessage()
    assert SECRET not in message
    assert TOKEN not in message
    assert message.startswith("auth failed")
    assert "auth failed" in message


def test_filter_redacts_nested_structures_and_plural_keys() -> None:
    payload = {
        "user": {"email": EMAIL, "password": SECRET, "note": f"call {PHONE}"},
        "tokens": [TOKEN],
        "hashes": [HASH],
        "meta": {"session_id": SESSION_ID, "nonce": NONCE, "path": "/api/v1/login"},
        "blob": f"token={TOKEN}".encode(),
    }
    redacted = redact_value(payload)
    assert redacted["user"]["password"] == REDACTED
    assert redacted["user"]["email"] == REDACTED_EMAIL
    assert PHONE not in redacted["user"]["note"]
    assert REDACTED_PHONE in redacted["user"]["note"]
    assert redacted["tokens"] == REDACTED
    assert redacted["hashes"] == REDACTED
    assert redacted["meta"]["session_id"] == REDACTED
    assert redacted["meta"]["nonce"] == REDACTED
    assert redacted["meta"]["path"] == "/api/v1/login"
    assert TOKEN not in redacted["blob"]


def test_filter_redacts_exception_traceback_text() -> None:
    try:
        raise RuntimeError(f"token={TOKEN} password={SECRET} dsn={DSN}")
    except RuntimeError:
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        "clinicflow.test", logging.ERROR, __file__, 1, "request failed", (), exc_info
    )
    assert RedactionFilter().filter(record) is True
    rendered = logging.Formatter("%(message)s").format(record)
    assert record.exc_text
    for value in (TOKEN, SECRET, DSN):
        assert value not in record.exc_text
        assert value not in rendered
    assert "RuntimeError" in rendered


def test_filter_preserves_non_sensitive_diagnostics() -> None:
    record = logging.LogRecord("clinicflow.test", logging.INFO, __file__, 1, "request", (), None)
    record.method = "GET"
    record.path = "/api/v1/health"
    record.status_code = 200
    record.duration_ms = 12.5
    record.user_id = "user-123"
    record.clinic_id = "clinic-456"
    record.correlation_id = "corr-ir10"
    assert RedactionFilter().filter(record) is True
    assert record.method == "GET"
    assert record.path == "/api/v1/health"
    assert record.status_code == 200
    assert record.duration_ms == 12.5
    assert record.user_id == "user-123"
    assert record.clinic_id == "clinic-456"
    assert record.correlation_id == "corr-ir10"
    assert record.getMessage() == "request"


def test_email_sender_logs_do_not_expose_recipient_or_body_token() -> None:
    from app.tasks.email import FileEmailSender

    handler = _CaptureHandler()
    add_redaction_filter(handler)
    logger = logging.getLogger("app.tasks.email")
    previous_level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        with tempfile.TemporaryDirectory() as directory:
            sender = FileEmailSender(directory=Path(directory))
            sender.send(EMAIL, "Reset your ClinicFlow password", f"token={TOKEN}")
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous_level)

    output = "\n".join(handler.output)
    assert EMAIL not in output
    assert TOKEN not in output
    assert REDACTED_EMAIL in output
    assert "Reset your ClinicFlow password" in output


def test_json_formatter_redacts_without_the_filter_and_keeps_diagnostics() -> None:
    record = logging.LogRecord(
        "clinicflow.test",
        logging.ERROR,
        __file__,
        1,
        f"failure password={SECRET} email={EMAIL}",
        (),
        None,
    )
    record.method = "POST"
    record.path = "/api/v1/auth/login"
    record.status_code = 500
    record.duration_ms = 3.2
    record.correlation_id = "corr-ir10"
    record.error_type = "RuntimeError"
    record.code = "INTERNAL_ERROR"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["method"] == "POST"
    assert payload["path"] == "/api/v1/auth/login"
    assert payload["status_code"] == 500
    assert payload["duration_ms"] == 3.2
    assert payload["correlation_id"] == "corr-ir10"
    assert payload["error_type"] == "RuntimeError"
    assert payload["code"] == "INTERNAL_ERROR"
    assert SECRET not in payload["message"]
    assert EMAIL not in payload["message"]


def test_configure_logging_attaches_one_redaction_filter_per_handler() -> None:
    from app.core.logging import configure_logging

    root = logging.getLogger()
    previous_handlers = root.handlers[:]
    previous_level = root.level
    previous_access = logging.getLogger("uvicorn.access").disabled
    try:
        for environment in ("development", "production"):
            configure_logging(environment)
            for handler in root.handlers:
                filters = [item for item in handler.filters if isinstance(item, RedactionFilter)]
                assert len(filters) == 1
    finally:
        root.handlers = previous_handlers
        root.setLevel(previous_level)
        logging.getLogger("uvicorn.access").disabled = previous_access


# ---------------------------------------------------------------------------
# Exception path through the real FastAPI handler
# ---------------------------------------------------------------------------


def test_unhandled_handler_returns_static_error_and_logs_diagnostics_only() -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    application = create_app()

    @application.get("/__ir10_boom")
    async def boom() -> dict[str, str]:  # pragma: no cover - always raises
        raise RuntimeError(f"token={TOKEN} password={SECRET} dsn={DSN}")

    handler = _CaptureHandler()
    add_redaction_filter(handler)
    root = logging.getLogger()
    previous_handlers = root.handlers[:]
    previous_level = root.level
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    try:
        with TestClient(application, raise_server_exceptions=False) as client:
            response = client.get("/__ir10_boom", headers={"X-Correlation-ID": "corr-ir10"})
    finally:
        root.handlers = previous_handlers
        root.setLevel(previous_level)

    assert response.status_code == 500
    body = response.text
    assert "INTERNAL_ERROR" in body
    assert "Something went wrong" in body
    for value in (TOKEN, SECRET, DSN, EMAIL):
        assert value not in body

    output = "\n".join(handler.output)
    for value in (TOKEN, SECRET, DSN, EMAIL):
        assert value not in output
    assert "type=RuntimeError" in output
    assert "status=500" in output
    assert "INTERNAL_ERROR" in output
    assert "correlation_id=corr-ir10" in output

    error_records = [item for item in handler.records if item.msg.startswith("unhandled error")]
    assert error_records, "the unhandled handler must still log a sanitized event"
    record = error_records[-1]
    assert record.error_type == "RuntimeError"
    assert record.method == "GET"
    assert record.path == "/__ir10_boom"
    assert record.status_code == 500
    assert record.code == "INTERNAL_ERROR"
    assert record.correlation_id == "corr-ir10"
    assert not hasattr(record, "exc_info") or record.exc_info is None


if __name__ == "__main__":  # pragma: no cover - direct, DB-free execution
    failures: list[str] = []
    for name, candidate in sorted(globals().items()):
        if name.startswith("test_") and callable(candidate):
            try:
                candidate()
            except Exception as exc:  # noqa: BLE001 - report every failure
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    if failures:
        raise SystemExit(f"{len(failures)} IR-10 test(s) failed")
    print("All IR-10 tests passed")
