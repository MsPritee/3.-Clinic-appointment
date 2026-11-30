"""A2.2 Group 1 — trusted user identity policy cutover security tests.

These tests exercise actual PostgreSQL RLS behaviour for the four Group 1
policies (users_read_self, users_update_self, session_isolation,
token_isolation) after their cutover to app.trusted_user_id().

They run against the disposable test database as the restricted runtime role
(clinicflow_rls_runtime, a member of clinicflow_app) so RLS is enforced.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.conftest import establish_trusted_context


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))


@pytest.fixture()
def two_users(admin_db: Session):
    a = _user_id(admin_db, "owner@sunrise.demo")
    b = _user_id(admin_db, "owner@lakeside.demo")
    if a == b:
        pytest.skip("need two distinct users")
    return a, b


def _purge_context(db: Session, admin_db: Session) -> None:
    """Remove any ledger rows left on this backend by prior tests."""
    db.rollback()
    pid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
    start = db.execute(text("SELECT pg_postmaster_start_time()")).scalar_one()
    admin_db.execute(
        text(
            "DELETE FROM app_private.request_context "
            "WHERE backend_pid = :p AND backend_start = :s"
        ),
        {"p": pid, "s": start},
    )
    admin_db.commit()
    db.rollback()
    try:
        from app.db.session import end_trusted_context

        end_trusted_context(db)
    except Exception:
        db.rollback()
    db.rollback()


def _clear_context(db: Session, admin_db: Session) -> None:
    _purge_context(db, admin_db)


# ---------------------------------------------------------------------------
# users_read_self
# ---------------------------------------------------------------------------


def test_group1_no_context_denies_user_read(db: Session, admin_db: Session, two_users) -> None:
    a, _ = two_users
    _clear_context(db, admin_db)
    rows = db.execute(
        text("SELECT count(*) FROM users WHERE id = :u"), {"u": str(a)}
    ).scalar_one()
    assert rows == 0, "no trusted context must deny read"


def test_group1_forged_guc_denies_user_read(db: Session, admin_db: Session, two_users) -> None:
    a, b = two_users
    _clear_context(db, admin_db)
    db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(b)})
    rows = db.execute(
        text("SELECT count(*) FROM users WHERE id = :u"), {"u": str(b)}
    ).scalar_one()
    assert rows == 0, "forged GUC must not authorize read"


def test_group1_valid_context_reads_own_row(db: Session, admin_db: Session, two_users) -> None:
    a, _ = two_users
    _purge_context(db, admin_db)
    establish_trusted_context(db, admin_db, a)
    rows = db.execute(
        text("SELECT count(*) FROM users WHERE id = :u"), {"u": str(a)}
    ).scalar_one()
    assert rows == 1, "valid trusted context must allow reading own row"


def test_group1_valid_context_cannot_read_other_row(
    db: Session, admin_db: Session, two_users
) -> None:
    a, b = two_users
    _purge_context(db, admin_db)
    establish_trusted_context(db, admin_db, a)
    rows = db.execute(
        text("SELECT count(*) FROM users WHERE id = :u"), {"u": str(b)}
    ).scalar_one()
    assert rows == 0, "user A context must not read user B's row"


# (cleared-context denial is covered by test_group1_no_context_denies_user_read)


# ---------------------------------------------------------------------------
# users_update_self
# ---------------------------------------------------------------------------


def test_group1_update_cannot_target_other_user(db: Session, admin_db: Session, two_users) -> None:
    a, b = two_users
    _purge_context(db, admin_db)
    establish_trusted_context(db, admin_db, a)
    result = db.execute(
        text("UPDATE users SET full_name = full_name WHERE id = :u"), {"u": str(b)}
    )
    assert result.rowcount == 0, "UPDATE must not affect another user's row"
    db.rollback()


def test_group1_update_own_row_allowed(db: Session, admin_db: Session, two_users) -> None:
    a, _ = two_users
    _purge_context(db, admin_db)
    establish_trusted_context(db, admin_db, a)
    result = db.execute(
        text("UPDATE users SET full_name = full_name WHERE id = :u"), {"u": str(a)}
    )
    assert result.rowcount == 1, "UPDATE own row must be allowed"
    db.rollback()


def test_group1_update_no_context_denies(db: Session, admin_db: Session, two_users) -> None:
    a, _ = two_users
    _clear_context(db, admin_db)
    result = db.execute(
        text("UPDATE users SET full_name = full_name WHERE id = :u"), {"u": str(a)}
    )
    assert result.rowcount == 0, "UPDATE without context must be denied"
    db.rollback()


# ---------------------------------------------------------------------------
# session_isolation (auth_sessions)
# ---------------------------------------------------------------------------


def test_group1_session_isolation_policy_is_trusted(
    db: Session, admin_db: Session, two_users
) -> None:
    # Runtime role has no direct SELECT grant on auth_sessions (by design: access
    # goes through SECURITY DEFINER helpers). Verify the policy itself was
    # cutover to the trusted getter via the catalog.
    row = admin_db.execute(
        text(
            "SELECT qual, with_check FROM pg_policies "
            "WHERE schemaname='public' AND tablename='auth_sessions' "
            "AND policyname='session_isolation'"
        )
    ).one()
    qual, with_check = row
    assert "app.trusted_user_id()" in qual
    assert "app.trusted_user_id() IS NOT NULL" in qual
    assert "app.trusted_user_id()" in with_check
    assert "app.trusted_user_id() IS NOT NULL" in with_check


def test_group1_session_isolation_no_context(db: Session, admin_db: Session, two_users) -> None:
    # No direct runtime access to auth_sessions (no grant) — assert the catalog
    # policy remains fail-closed under trusted identity. Behavioural isolation
    # for sessions is enforced inside the SECURITY DEFINER auth helpers.
    row = admin_db.execute(
        text(
            "SELECT qual FROM pg_policies "
            "WHERE schemaname='public' AND tablename='auth_sessions' "
            "AND policyname='session_isolation'"
        )
    ).scalar_one()
    assert "app.trusted_user_id() IS NOT NULL" in row


# ---------------------------------------------------------------------------
# token_isolation (auth_tokens)
# ---------------------------------------------------------------------------


def test_group1_token_isolation_no_context(db: Session, admin_db: Session, two_users) -> None:
    _clear_context(db, admin_db)
    visible = db.execute(text("SELECT count(*) FROM auth_tokens")).scalar_one()
    assert visible == 0, "no context must deny all tokens"


def test_group1_token_isolation_hides_other_users(
    db: Session, admin_db: Session, two_users
) -> None:
    a, _ = two_users
    _purge_context(db, admin_db)
    establish_trusted_context(db, admin_db, a)
    foreign = db.execute(
        text("SELECT count(*) FROM auth_tokens WHERE user_id <> :u"), {"u": str(a)}
    ).scalar_one()
    assert foreign == 0, "token_isolation must hide other users' tokens"


# ---------------------------------------------------------------------------
# Context kind gating (clinic/public cannot authorize user-self access)
# ---------------------------------------------------------------------------


def test_group1_trusted_user_id_null_without_user_context(
    db: Session, admin_db: Session, two_users
) -> None:
    _clear_context(db, admin_db)
    a, _ = two_users
    db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(a)})
    val = db.execute(text("SELECT app.trusted_user_id()")).scalar()
    assert val is None, "trusted_user_id must be NULL without a user-kind ledger row"
