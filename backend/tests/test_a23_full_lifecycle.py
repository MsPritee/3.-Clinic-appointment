"""A2.3 — full trusted-context lifecycle security evidence.

All tests in this module use the real disposable PostgreSQL database and the
real SQLAlchemy pool. No mocks are used as substitutes for database evidence.
"""

from __future__ import annotations

import logging
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.redaction import RedactionFilter
from app.core.security import decode_access_token
from app.db.session import (
    TRUSTED_CONTEXT_KEY,
    SessionLocal,
    end_trusted_context,
    engine,
)
from tests import conftest

OWNER = "owner@sunrise.demo"
LAKESIDE_OWNER = "owner@lakeside.demo"
LEDGER = "app_private.request_context"


@pytest.fixture()
def second_db() -> Session:
    """A second independent request-scoped runtime Session (distinct backend)."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        end_trusted_context(session)
        session.rollback()
        session.close()


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(text("SELECT id FROM users WHERE email = :e"), {"e": email}).scalar_one()
    return uuid.UUID(str(value))


def _ledger_count(admin_db: Session, session_id: uuid.UUID | str) -> int:
    count = admin_db.execute(
        text(f"SELECT count(*) FROM {LEDGER} WHERE session_id = :s"), {"s": str(session_id)}
    ).scalar_one()
    admin_db.rollback()
    return int(count)


def _session_id(identity: dict) -> uuid.UUID:
    return uuid.UUID(str(decode_access_token(identity["access_token"])["sid"]))


def test_login_context_is_cleaned_up_after_response(admin_db: Session) -> None:
    """A2.3-B: a completed login (anonymous session) must leave no ledger rows.

    This proves the create_request_session() cleanup path for the session-first
    authentication bootstrap; without it the proof-bound row survives until TTL.
    """
    with TestClient(conftest.app) as client:
        identity = conftest.login(client, OWNER)
    sid = _session_id(identity)
    assert _ledger_count(admin_db, sid) == 0


def test_exception_path_cleans_up_ledger_context(admin_db: Session) -> None:
    """A2.3-B: a request dependency exception must still clean up every row."""
    with TestClient(conftest.app) as client:
        identity = conftest.login(client, OWNER)
        sid = _session_id(identity)
        # Force a failure AFTER get_request_db established trusted context.
        response = client.get(
            f"/api/v1/clinics/{uuid.uuid4()}/patients",
            headers=identity["headers"],
        )
        assert response.status_code == 404
    assert _ledger_count(admin_db, sid) == 0


def test_user_context_cannot_satisfy_clinic_only_authorization(
    db: Session, admin_db: Session
) -> None:
    """A2.3 required test 7: user context alone cannot satisfy a clinic-only getter."""
    user_id = _user_id(admin_db, OWNER)
    conftest.establish_trusted_context(db, admin_db, user_id)
    try:
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
        # trusted_staff_clinic_id() is the clinic-only getter: it requires a
        # validated clinic_id in the ledger row, which user context lacks.
        assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() is None
    finally:
        db.rollback()
        end_trusted_context(db)
        db.rollback()


def test_actual_backend_pid_change_reestablishes_context(
    db: Session, admin_db: Session
) -> None:
    """A2.3 required test 11: a real backend change revalidates and rebinds.

    engine.dispose() closes the idle pooled connection; the next statement in
    the same Session checks out a different physical backend. The after_begin
    hook must establish a fresh proof-bound row on that new backend.
    """
    user_id = _user_id(admin_db, OWNER)
    conftest.establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    try:
        # Commit the helper's re-establishment, then pin the current backend and
        # persist a fresh row there so the admin session can observe its nonce.
        # (After a commit the pool may hand back a different physical backend.)
        db.commit()
        pid1 = int(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
        db.commit()
        nonce1 = admin_db.execute(
            text(f"SELECT nonce FROM {LEDGER} WHERE session_id = :s AND backend_pid = :p"),
            {"s": str(sid), "p": pid1},
        ).scalar_one()
        admin_db.rollback()

        engine.dispose()  # real pool change; no mock
        pid2 = int(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
        assert pid2 != pid1, "the test must observe a genuinely different backend PID"
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
        db.commit()  # persist the new backend's row so the admin session can read it

        nonce2 = admin_db.execute(
            text(f"SELECT nonce FROM {LEDGER} WHERE session_id = :s AND backend_pid = :p"),
            {"s": str(sid), "p": pid2},
        ).scalar_one()
        assert nonce2 is not None and nonce2 != nonce1, "a new backend must use a fresh nonce"
        admin_db.rollback()
    finally:
        db.rollback()
        end_trusted_context(db)
        db.rollback()


def test_cleanup_cannot_invalidate_another_sessions_context(
    db: Session, second_db: Session, admin_db: Session
) -> None:
    """A2.3 required test 16: cleanup is bound to one validated session id.

    Two independent requests (different sessions) hold live ledger contexts.
    Cleaning up one must leave the other's context intact.
    """
    owner_id = _user_id(admin_db, OWNER)
    other_id = _user_id(admin_db, LAKESIDE_OWNER)
    conftest.establish_trusted_context(db, admin_db, owner_id)
    conftest.establish_trusted_context(second_db, admin_db, other_id)
    try:
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == owner_id
        assert second_db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == other_id
        sid_a = str(db.info[TRUSTED_CONTEXT_KEY]["session_id"])
        sid_b = str(second_db.info[TRUSTED_CONTEXT_KEY]["session_id"])
        assert sid_a != sid_b

        db.rollback()
        end_trusted_context(db)  # removes only session A's rows
        db.rollback()

        assert _ledger_count(admin_db, sid_a) == 0
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None
        assert (
            second_db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == other_id
        ), "another session's live context must not be invalidated"
    finally:
        for session in (db, second_db):
            session.rollback()
            end_trusted_context(session)
            session.rollback()


def test_real_proof_and_nonce_never_appear_in_logs(caplog) -> None:
    """A2.3 required test 20: real-shaped proof/nonce values are redacted."""
    proof = secrets.token_urlsafe(32)  # same shape as the cf_ctx proof
    nonce = secrets.token_urlsafe(16)  # same shape as the context nonce
    caplog.handler.addFilter(RedactionFilter())
    logger = logging.getLogger("a23.full.lifecycle")
    with caplog.at_level(logging.WARNING, logger=logger.name):
        logger.warning(
            "context establishment proof=%s nonce=%s ctx=%s", proof, nonce, proof
        )
    assert proof not in caplog.text
    assert nonce not in caplog.text
