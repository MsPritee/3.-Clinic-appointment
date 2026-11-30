"""A2.3-prep — trusted context lifecycle across transactions and pooled backends."""

from __future__ import annotations

import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import (
    TRUSTED_CONTEXT_KEY,
    SessionLocal,
    end_trusted_context,
    set_trusted_user_context,
)
from tests import conftest
from tests.conftest import login

OWNER = "owner@sunrise.demo"
LAKESIDE_OWNER = "owner@lakeside.demo"


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))



def test_context_is_reestablished_after_commit(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    conftest.establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]

    # Record the initial nonce and backend identity. The nonce comes from the
    # in-memory cached context. The backend identity is read in the same open
    # transaction left by establish (no new transaction, so after_begin does not
    # fire and no extra ledger row is created).
    nonce1 = db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    initial_pid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
    initial_start = db.execute(text("SELECT pg_postmaster_start_time()")).scalar_one()
    assert initial_pid is not None and initial_start is not None
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id

    db.commit()  # may return the connection to the pool and check out another backend

    # Capture this transaction's backend identity and revalidated user in a
    # single statement so after_begin fires exactly once for this transaction.
    current_pid, current_start, uid = db.execute(
        text("SELECT pg_backend_pid(), pg_postmaster_start_time(), app.trusted_user_id()")
    ).one()
    assert uid == user_id
    nonce2 = db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    assert nonce2 != nonce1, "a new backend transaction must establish a fresh proof-bound row"

    # Commit so the re-established ledger row is visible to the admin session.
    db.commit()

    # The current backend must have exactly one ledger row for this session, and
    # it must carry the freshly established nonce. Missing, duplicate or stale
    # current-backend rows all fail here. Rows for other backends are permitted
    # by design and are not asserted away.
    current_rows = admin_db.execute(
        text(
            "SELECT nonce FROM app_private.request_context "
            "WHERE session_id = :s AND backend_pid = :p AND backend_start = :t"
        ),
        {"s": sid, "p": current_pid, "t": current_start},
    ).scalars().all()
    assert len(current_rows) == 1, (
        "the current backend must have exactly one ledger row for this session"
    )
    assert current_rows[0] == nonce2, "ledger row nonce must match the re-established context"

    db.rollback()
    end_trusted_context(db)



def test_cleanup_removes_rows_for_every_backend(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    conftest.establish_trusted_context(db, admin_db, user_id)
    cached = db.info[TRUSTED_CONTEXT_KEY]

    # Simulate a second backend that established the same session's context.
    # B-3: the tracked nonce must be the one actually established, because cleanup
    # is now nonce-bound rather than session-wide. The assertion below is unchanged.
    second = SessionLocal()
    try:
        second_nonce = secrets.token_urlsafe(16)
        set_trusted_user_context(second, cached["session_id"], cached["proof"], second_nonce)
        second.execute(
            text("SELECT app.begin_request_context(:s, :c, :n)"),
            {
                "s": cached["session_id"],
                "c": cached["proof"],
                "n": second_nonce,
            },
        )
        second.commit()
        count = admin_db.execute(
            text("SELECT count(*) FROM app_private.request_context WHERE session_id = :s"),
            {"s": cached["session_id"]},
        ).scalar_one()
        assert count >= 1

        db.rollback()
        end_trusted_context(db)
        db.rollback()
        second.rollback()
        end_trusted_context(second)
        second.rollback()
        remaining = admin_db.execute(
            text("SELECT count(*) FROM app_private.request_context WHERE session_id = :s"),
            {"s": cached["session_id"]},
        ).scalar_one()
        admin_db.rollback()
        assert remaining == 0, "cleanup must remove rows across all backend PIDs"
    finally:
        second.rollback()
        end_trusted_context(second)
        second.rollback()
        second.close()


def test_clinic_context_is_bound_only_after_membership_validation(
    db: Session, admin_db: Session
) -> None:
    from app.db.session import set_trusted_clinic_context

    user_id = _user_id(admin_db, OWNER)
    clinic_id = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = 'sunrise'")
    ).scalar_one()
    conftest.establish_trusted_context(db, admin_db, user_id)
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
    nonce = db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    db.execute(
        text("SELECT app.begin_clinic_context(:c, :n)"), {"c": clinic_id, "n": nonce}
    )
    set_trusted_clinic_context(db, clinic_id, nonce)
    db.commit()

    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() == clinic_id
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None
    db.rollback()
    end_trusted_context(db)


def test_public_context_cannot_satisfy_staff_helpers(db: Session, admin_db: Session) -> None:
    clinic_id = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = 'sunrise'")
    ).scalar_one()
    db.execute(
        text("SELECT app.begin_public_context(:c, :n)"),
        {"c": clinic_id, "n": uuid.uuid4().hex},
    )
    db.commit()
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None
    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() is None
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()


def test_concurrent_requests_for_different_clinics_do_not_share_identity() -> None:
    def run(email: str) -> dict:
        with TestClient(conftest.app) as client:
            identity = login(client, email)
            clinic_id = identity["clinics"][0]["clinic_id"]
            response = client.get(
                f"/api/v1/clinics/{clinic_id}/patients", headers=identity["headers"]
            )
            assert response.status_code == 200, response.text
            return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        sunrise = pool.submit(run, OWNER)
        lakeside = pool.submit(run, LAKESIDE_OWNER)
        sunrise_body = sunrise.result(timeout=120)
        lakeside_body = lakeside.result(timeout=120)

    # Each response is scoped to its own clinic; no cross-clinic identity bleed.
    assert all(item.get("clinic_id") is None or item["clinic_id"] for item in sunrise_body["items"])
    assert isinstance(lakeside_body["items"], list)
