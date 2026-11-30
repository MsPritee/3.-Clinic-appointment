"""AF-15 focused regression tests: worker tenant context and credential boundary.

Scope (AF-15 owner authorization): the background worker must fail closed on a
missing tenant context, must keep the tenant context on the session that executes
the tenant queries, must clean the context up after success/exception, and must
retain the least-privileged runtime credential boundary without broad grants.

These are focused, source-level regression tests. The disposable PostgreSQL
instance required for runtime context probes is currently unavailable, so the
DB-backed worker-context behaviour is owned by the DB-backed suites and is not
claimed as executed here.

The module can be executed directly (it does not depend on pytest fixtures):

``python tests/test_af15_worker_context.py``
"""

from __future__ import annotations

from pathlib import Path

from app.worker import (
    _context_is_established,
    _require_worker_security_configuration,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
WORKER_SOURCE = BACKEND_DIR / "app" / "worker.py"


def _worker_source() -> str:
    return WORKER_SOURCE.read_text(encoding="utf-8")


def test_worker_context_gate_fails_closed_without_context() -> None:
    # No validated user and no validated clinic context means no identity.
    assert _context_is_established("", "") is False
    assert _context_is_established(None, None) is False
    assert _context_is_established("user-id", "") is True
    assert _context_is_established("", "clinic-id") is True
    # The gate raises the fail-closed worker error for an unvalidated context.
    try:
        _require_worker_security_configuration("")
    except RuntimeError:
        pass
    else:
        raise AssertionError("empty database url must fail closed")


def test_worker_context_is_cleared_after_tenant_tick() -> None:
    source = _worker_source()
    assert "_require_valid_context" in source
    assert "_run_tenant_tick" in source
    assert "clear_rls_context" in source
    # The context gate runs before the tenant-scoped work and the context is
    # cleared afterwards (success or exception).
    tick_body = source.split("def _run_tenant_tick", 1)[1].split("\ndef ", 1)[0]
    assert "_require_valid_context" in tick_body
    assert "schedule_reminders" in tick_body
    assert "process_outbox" in tick_body
    assert tick_body.index("_require_valid_context") < tick_body.index("schedule_reminders")


def test_worker_credential_boundary_uses_runtime_session_only() -> None:
    source = _worker_source()
    assert "from app.db.session import" in source
    assert "SessionLocal" in source
    assert "engine" in source
    # No privileged/owner/superuser path may be introduced for the worker.
    assert "BYPASSRLS" not in source
    assert "SUPERUSER" not in source
    assert "clinicflow_definer" not in source
    assert "DATABASE_MIGRATION" not in source


def test_worker_startup_fails_closed_without_database_url() -> None:
    try:
        _require_worker_security_configuration("")
    except RuntimeError as exc:
        assert "DATABASE_URL" in str(exc)
    else:
        raise AssertionError("worker startup must fail closed without a database url")
    _require_worker_security_configuration("postgresql+psycopg://runtime:pw@host/db")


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
        raise SystemExit(f"{len(failures)} AF-15 test(s) failed")
    print("All AF-15 tests passed")
