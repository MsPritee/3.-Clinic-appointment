"""A2.2 Group 2 Batch 0 — public-context lifecycle and isolation.

Tests only ``app.begin_public_context`` validation and the exact ledger row it
writes. No tenant-table denial assertions (GUC-based policies at this head do
not respond to a public ledger row). All tests touching ``request_context``
are serialized with a session-scoped lock; cleanup is nonce-scoped via admin_db.
"""

from __future__ import annotations

import secrets
import threading
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

_context_lock = threading.Lock()


@pytest.fixture(autouse=True)
def context_serial_lock():
    """Serialize every test in this module against request_context writes."""
    with _context_lock:
        yield


def _sqlstate(exc: DBAPIError) -> str | None:
    orig = getattr(exc, "orig", None)
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def _scalar(session: Session, sql: str, params: dict | None = None):
    return session.execute(text(sql), params or {}).scalar_one()


def _backend_identity(db: Session) -> tuple[int, object]:
    return (
        int(_scalar(db, "SELECT pg_backend_pid()")),
        _scalar(db, "SELECT pg_postmaster_start_time()"),
    )


def _clinic(admin_db: Session, status: str = "active") -> uuid.UUID:
    value = _scalar(
        admin_db,
        "SELECT id FROM clinics WHERE status = :s ORDER BY slug LIMIT 1",
        {"s": status},
    )
    admin_db.rollback()
    return uuid.UUID(str(value))


def _set_status(admin_db: Session, clinic_id: uuid.UUID, status: str) -> None:
    admin_db.execute(
        text("UPDATE clinics SET status = :s WHERE id = :i"),
        {"s": status, "i": clinic_id},
    )
    admin_db.commit()


def _nonce_count(admin_db: Session, nonce: str) -> int:
    count = _scalar(
        admin_db,
        "SELECT count(*) FROM app_private.request_context WHERE nonce = :n",
        {"n": nonce},
    )
    admin_db.rollback()
    return int(count)


def _backend_count(admin_db: Session, pid: int, started: object) -> int:
    count = _scalar(
        admin_db,
        "SELECT count(*) FROM app_private.request_context "
        "WHERE backend_pid = :p AND backend_start = :s",
        {"p": pid, "s": started},
    )
    admin_db.rollback()
    return int(count)


def _cleanup(admin_db: Session, nonce: str) -> None:
    admin_db.execute(
        text("DELETE FROM app_private.request_context WHERE nonce = :n"),
        {"n": nonce},
    )
    admin_db.commit()


def test_public_context_nonce_validation(db: Session, admin_db: Session) -> None:
    clinic_id = _clinic(admin_db)
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_public_context(:c, :n)"),
            {"c": clinic_id, "n": "bad nonce!"},
        )
    assert _sqlstate(exc.value) == "22023"
    db.rollback()


def test_public_context_inactive_clinic_denied(
    db: Session, admin_db: Session
) -> None:
    clinic_id = _clinic(admin_db)
    _set_status(admin_db, clinic_id, "suspended")
    nonce = secrets.token_urlsafe(16)
    try:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_public_context(:c, :n)"),
                {"c": clinic_id, "n": nonce},
            )
        assert _sqlstate(exc.value) == "42501"
        assert _nonce_count(admin_db, nonce) == 0
        db.rollback()
    finally:
        _set_status(admin_db, clinic_id, "active")
        _cleanup(admin_db, nonce)


def test_public_context_creates_exact_ledger_row(
    db: Session, admin_db: Session
) -> None:
    clinic_id = _clinic(admin_db)
    nonce = secrets.token_urlsafe(16)
    pid, started = _backend_identity(db)
    assert _backend_count(admin_db, pid, started) == 0
    try:
        db.execute(
            text("SELECT app.begin_public_context(:c, :n)"),
            {"c": clinic_id, "n": nonce},
        )
        db.commit()
        row = admin_db.execute(
            text(
                "SELECT backend_pid, backend_start, nonce, kind, user_id, session_id, "
                "clinic_id, expires_at - created_at AS lifetime "
                "FROM app_private.request_context WHERE nonce = :n"
            ),
            {"n": nonce},
        ).mappings().one()
        admin_db.rollback()
        assert int(row["backend_pid"]) == pid
        assert str(row["backend_start"]) == str(started)
        assert row["kind"] == "public"
        assert row["user_id"] is None
        assert row["session_id"] is None
        assert str(row["clinic_id"]) == str(clinic_id)
        assert row["lifetime"] == timedelta(minutes=15)
    finally:
        db.rollback()
        _cleanup(admin_db, nonce)
        assert _nonce_count(admin_db, nonce) == 0
        assert _backend_count(admin_db, pid, started) == 0


def test_public_context_cleanup_on_exception(
    db: Session, admin_db: Session
) -> None:
    """Prove the finally cleanup runs even when an assertion raises."""
    clinic_id = _clinic(admin_db)
    nonce = secrets.token_urlsafe(16)
    try:
        db.execute(
            text("SELECT app.begin_public_context(:c, :n)"),
            {"c": clinic_id, "n": nonce},
        )
        db.commit()
        assert _nonce_count(admin_db, nonce) == 1
        raise RuntimeError("simulated assertion failure")
    except RuntimeError:
        pass
    finally:
        db.rollback()
        _cleanup(admin_db, nonce)
    assert _nonce_count(admin_db, nonce) == 0
