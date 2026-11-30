"""B-6 — focused verification of the test-helper rollback correction.

These tests exercise the shared ``establish_trusted_context`` helper against the
real disposable database. They do not mock the cleanup path and do not alter any
production teardown code or security assertion.
"""

from __future__ import annotations

import psycopg
import pytest
from sqlalchemy import text

from app.db.session import TRUSTED_CONTEXT_KEY, end_trusted_context
from tests import conftest
from tests.conftest import establish_trusted_context

OWNER = "owner@sunrise.demo"
LEDGER = "app_private.request_context"


def _connect() -> psycopg.Connection:
    url = conftest._admin_url
    return psycopg.connect(
        host=url.host,
        port=url.port,
        user=url.username,
        password=url.password,
        dbname=url.database,
    )


def test_helper_can_reestablish_on_same_session_without_self_block(db, admin_db) -> None:
    """The helper must roll back before cleanup, so a second call cannot block."""
    user_id = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": OWNER}
    ).scalar_one()
    try:
        establish_trusted_context(db, admin_db, user_id)
        first_sid = str(db.info[TRUSTED_CONTEXT_KEY]["session_id"])

        # Before the correction this call self-blocked: the helper's independent
        # autocommit DELETE waited on the xmax held by the previous call's open
        # transaction on this very Session.
        establish_trusted_context(db, admin_db, user_id)
        second_sid = str(db.info[TRUSTED_CONTEXT_KEY]["session_id"])

        assert first_sid != second_sid
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id

        remaining = admin_db.execute(
            text(f"SELECT count(*) FROM {LEDGER} WHERE session_id = :s"), {"s": first_sid}
        ).scalar_one()
        admin_db.rollback()
        assert remaining == 0, "cleanup must still remove the earlier session's rows"
    finally:
        db.rollback()
        end_trusted_context(db)
        db.rollback()


def test_session_cleanup_still_blocks_on_foreign_uncommitted_xmax(admin_db) -> None:
    """Control: the helper fix must not conceal genuine database lock behavior."""
    row = admin_db.execute(
        text("SELECT id, user_id FROM auth_sessions LIMIT 1")
    ).mappings().first()
    assert row is not None
    sid, uid = str(row["id"]), row["user_id"]

    insert = (
        f"INSERT INTO {LEDGER} "
        "(backend_pid, backend_start, nonce, kind, user_id, session_id, "
        "clinic_id, created_at, expires_at) "
        "VALUES (%s, pg_postmaster_start_time(), %s, 'user', %s, %s, "
        "NULL, now(), now()+interval '5 min')"
    )
    holder = _connect()
    cleaner = _connect()
    try:
        holder.autocommit = True
        holder.execute(f"DELETE FROM {LEDGER} WHERE session_id = %s", (sid,))
        pid = holder.execute("SELECT pg_backend_pid()").fetchone()[0]
        holder.execute(insert, (pid, "b6ctl_nonce_00000001", uid, sid))

        # Model begin_request_context's delete-before-insert inside an open txn.
        holder.autocommit = False
        holder.execute(
            f"DELETE FROM {LEDGER} WHERE session_id = %s AND backend_pid = %s", (sid, pid)
        )
        holder.execute(insert, (pid, "b6ctl_nonce_00000002", uid, sid))

        cleaner.autocommit = True
        cleaner.execute("SET statement_timeout = '3s'")
        # Caller-bound cleanup (A2.3 B-3 Phase A): target the exact committed control
        # row by session id, its nonce and its backend PID. The holder's open
        # transaction still owns that row's xmax, so this DELETE must block — the
        # control property is unchanged, only the function under test is updated.
        with pytest.raises(psycopg.Error) as exc:
            cleaner.execute(
                "SELECT app.end_request_contexts(%s, %s, %s)",
                (sid, ["b6ctl_nonce_00000001"], [pid]),
            )
        assert "canceling statement" in str(exc.value).lower()
        assert "end_request_contexts" in str(exc.value)
    finally:
        holder.rollback()
        holder.autocommit = True
        holder.execute(
            f"DELETE FROM {LEDGER} WHERE nonce IN ('b6ctl_nonce_00000001','b6ctl_nonce_00000002')"
        )
        holder.close()
        cleaner.close()
