"""A2.3 B-3 — nonce-bound caller-scoped trusted-context cleanup evidence.

All security properties are exercised against the real disposable PostgreSQL
database. No mock replaces a database security assertion.
"""

from __future__ import annotations

import secrets
import uuid

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import app.db.session as db_session
from alembic import command
from app.core.security import decode_access_token
from app.db.session import (
    TRUSTED_CLEANUP_PENDING_KEY,
    TRUSTED_CONTEXT_KEY,
    TRUSTED_LEDGER_KEYS_KEY,
    SessionLocal,
    end_trusted_context,
    engine,
    set_trusted_user_context,
)
from tests import conftest
from tests.conftest import establish_trusted_context, login

OWNER = "owner@sunrise.demo"
LAKESIDE = "owner@lakeside.demo"
LEDGER = "app_private.request_context"
FN = "app.end_request_contexts(uuid, text[], integer[])"


def _cleanup(session: Session) -> None:
    """Release the Session transaction before scoped cleanup (B-6 contract)."""
    session.rollback()
    end_trusted_context(session)
    session.rollback()


@pytest.fixture(autouse=True)
def _cleanup_shared_db(db: Session):
    """Never leave a trusted ledger row on a pooled backend for the next test."""
    yield
    _cleanup(db)


@pytest.fixture()
def second_db():
    """A second independent runtime Session (distinct backend)."""
    session = SessionLocal()
    try:
        yield session
    finally:
        _cleanup(session)
        session.close()


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _count(admin_db: Session, session_id: uuid.UUID | str) -> int:
    value = admin_db.execute(
        text(f"SELECT count(*) FROM {LEDGER} WHERE session_id = :s"), {"s": str(session_id)}
    ).scalar_one()
    admin_db.rollback()
    return int(value)


def _nonce_count(admin_db: Session, session_id: uuid.UUID | str, nonce: str) -> int:
    """Count the exact ledger row via an independent session (no cached proof)."""
    value = admin_db.execute(
        text(
            f"SELECT count(*) FROM {LEDGER} "
            "WHERE session_id = :s AND nonce = :n"
        ),
        {"s": str(session_id), "n": nonce},
    ).scalar_one()
    admin_db.rollback()
    return int(value)


def _any_nonce_count(admin_db: Session, session_id: uuid.UUID | str, nonces) -> int:
    """Count all rows for the given session whose nonce is in ``nonces``."""
    values = list(nonces)
    if not values:
        return 0
    value = admin_db.execute(
        text(
            f"SELECT count(*) FROM {LEDGER} "
            "WHERE session_id = :s AND nonce = ANY (:n)"
        ),
        {"s": str(session_id), "n": values},
    ).scalar_one()
    admin_db.rollback()
    return int(value)


def _expect_sqlstate(exc: DBAPIError, sqlstate: str) -> None:
    assert getattr(getattr(exc, "orig", None), "sqlstate", None) == sqlstate


# --- 1. valid cleanup of one context -----------------------------------------
def test_valid_cleanup_removes_only_owned_context(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    assert db.info.get(TRUSTED_LEDGER_KEYS_KEY)
    _cleanup(db)
    assert _count(admin_db, sid) == 0
    assert TRUSTED_LEDGER_KEYS_KEY not in db.info
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None


# --- 2. two concurrent requests sharing a session ----------------------------
def test_concurrent_same_session_cleanup_isolated(
    db: Session, second_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    proof = db.info[TRUSTED_CONTEXT_KEY]["proof"]
    nonce_b = secrets.token_urlsafe(16)
    second_db.execute(
        text("SELECT app.begin_request_context(:s, :c, :n)"),
        {"s": sid, "c": proof, "n": nonce_b},
    )
    set_trusted_user_context(second_db, sid, proof, nonce_b)
    second_db.commit()

    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
    assert second_db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id

    # Commit both Sessions so the exact re-established rows are visible to the
    # independent admin_db session. Capture nonces only after the getter queries
    # above (which may trigger after_begin re-establishment). No application Session
    # is queried after cleanup, so cached proof cannot mask a wrong deletion.
    db.commit()
    second_db.commit()
    survivor_nonce = second_db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    own_nonces = {n for _, n in db.info[TRUSTED_LEDGER_KEYS_KEY]}
    assert _nonce_count(admin_db, sid, survivor_nonce) == 1

    _cleanup(db)  # request A tears down

    assert _nonce_count(admin_db, sid, survivor_nonce) == 1, (
        "request A's cleanup must leave request B's exact ledger row intact"
    )
    assert _any_nonce_count(admin_db, sid, own_nonces) == 0, (
        "request A's cleanup must remove only its own tracked rows"
    )


# --- 3. different sessions cannot delete each other's rows ------------------
def test_different_sessions_cleanup_isolated(
    db: Session, second_db: Session, admin_db: Session
) -> None:
    owner_id = _user_id(admin_db, OWNER)
    other_id = _user_id(admin_db, LAKESIDE)
    establish_trusted_context(db, admin_db, owner_id)
    establish_trusted_context(second_db, admin_db, other_id)
    sid_a = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    sid_b = second_db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    assert sid_a != sid_b

    # Persist both exact rows, then assert through admin_db only. No getter is
    # called on second_db after cleanup, so after_begin cannot mask a wrong deletion.
    db.commit()
    second_db.commit()
    survivor_nonce = second_db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    own_nonces = {n for _, n in db.info[TRUSTED_LEDGER_KEYS_KEY]}
    assert _nonce_count(admin_db, sid_b, survivor_nonce) == 1

    _cleanup(db)
    assert _any_nonce_count(admin_db, sid_a, own_nonces) == 0
    assert _count(admin_db, sid_a) == 0
    assert _nonce_count(admin_db, sid_b, survivor_nonce) == 1, (
        "cleanup of session A must not remove session B's exact ledger row"
    )


# --- 4. no nonce -> no cleanup ----------------------------------------------
def test_grantee_cannot_cleanup_without_its_nonce(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    before = _count(admin_db, sid)
    deleted = db.execute(
        text("SELECT app.end_request_contexts(:s, :n)"),
        {"s": sid, "n": [secrets.token_urlsafe(16)]},
    ).scalar_one()
    assert deleted == 0
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
    assert _count(admin_db, sid) == before


# --- 5-7. input validation ---------------------------------------------------
def test_invalid_nonce_format_rejected(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.end_request_contexts(:s, :n)"), {"s": sid, "n": ["bad nonce!"]}
        )
    _expect_sqlstate(exc.value, "22023")
    db.rollback()
    assert _count(admin_db, sid) >= 1


def test_null_session_id_rejected(db: Session) -> None:
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.end_request_contexts(NULL, ARRAY['abcdefghijklmnop']::text[])")
        )
    _expect_sqlstate(exc.value, "22023")
    db.rollback()


def test_more_than_64_nonces_rejected(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    nonces = [secrets.token_urlsafe(16) for _ in range(65)]
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.end_request_contexts(:s, :n)"), {"s": sid, "n": nonces}
        )
    _expect_sqlstate(exc.value, "22023")
    db.rollback()
    assert _count(admin_db, sid) >= 1


# --- 8. optional PID filtering ----------------------------------------------
def test_optional_pid_filter(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    keys = sorted(db.info[TRUSTED_LEDGER_KEYS_KEY])
    nonces = [nonce for _, nonce in keys]
    pids = [pid for pid, _ in keys]

    wrong = db.execute(
        text("SELECT app.end_request_contexts(:s, :n, :p)"),
        {"s": sid, "n": nonces, "p": [999999] * len(nonces)},
    ).scalar_one()
    assert wrong == 0
    assert _count(admin_db, sid) >= 1
    right = db.execute(
        text("SELECT app.end_request_contexts(:s, :n, :p)"),
        {"s": sid, "n": nonces, "p": pids},
    ).scalar_one()
    assert right >= 1
    db.commit()  # the definer's DELETE is in this Session's transaction
    assert _count(admin_db, sid) == 0


# --- 9. nonce tracking across commit / new transaction ---------------------
def test_nonce_tracked_across_commit_and_new_transaction(
    db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    before = set(db.info[TRUSTED_LEDGER_KEYS_KEY])
    db.commit()
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
    after = set(db.info[TRUSTED_LEDGER_KEYS_KEY])
    assert len(after) > len(before)
    assert {nonce for _, nonce in after} != {nonce for _, nonce in before}


# --- 10. connection replacement preserves tracking -------------------------
def test_connection_replacement_preserves_tracking(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    before_pids = {pid for pid, _ in db.info[TRUSTED_LEDGER_KEYS_KEY]}
    db.rollback()
    engine.dispose()
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == user_id
    after_pids = {pid for pid, _ in db.info[TRUSTED_LEDGER_KEYS_KEY]}
    assert after_pids - before_pids, "a new backend must add a tracked key"
    _cleanup(db)
    assert _count(admin_db, sid) == 0


# --- 11. cleanup after rollback --------------------------------------------
def test_cleanup_after_rollback(db: Session, admin_db: Session) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    db.rollback()
    _cleanup(db)
    assert _count(admin_db, sid) == 0


# --- 12. retry after transient failure --------------------------------------
def test_cleanup_retry_after_transient_failure(db: Session, admin_db: Session, monkeypatch) -> None:
    user_id = _user_id(admin_db, OWNER)
    establish_trusted_context(db, admin_db, user_id)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    original_text = db_session.text
    attempts = {"n": 0}

    def flaky(statement):
        if "end_request_contexts" in str(statement):
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise RuntimeError("simulated transient failure")
        return original_text(statement)

    monkeypatch.setattr(db_session, "text", flaky)
    _cleanup(db)  # first attempt fails, tracking must be retained
    assert TRUSTED_CLEANUP_PENDING_KEY in db.info
    assert _count(admin_db, sid) >= 1
    monkeypatch.setattr(db_session, "text", original_text)
    _cleanup(db)  # retry with the retained server-side identifiers
    assert _count(admin_db, sid) == 0
    assert TRUSTED_CLEANUP_PENDING_KEY not in db.info


# --- 13. HTTP auth flows ----------------------------------------------------
def test_login_refresh_logout_cleanup(admin_db: Session) -> None:
    with TestClient(conftest.app) as client:
        identity = login(client, OWNER)
        sid_login = uuid.UUID(str(decode_access_token(identity["access_token"])["sid"]))
        assert _count(admin_db, sid_login) == 0

        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        sid_refresh = uuid.UUID(str(decode_access_token(refreshed.json()["access_token"])["sid"]))
        assert sid_refresh != sid_login
        assert _count(admin_db, sid_refresh) == 0

        out = client.post("/api/v1/auth/logout")
        assert out.status_code == 200, out.text
        assert _count(admin_db, sid_refresh) == 0


def test_registration_cleanup(admin_db: Session) -> None:
    email = f"b3-{uuid.uuid4().hex[:10]}@example.com"
    with TestClient(conftest.app) as client:
        response = client.post(
            "/api/v1/auth/register",
            json={"full_name": "B3 Tester", "email": email, "password": "DemoPass123!"},
        )
        assert response.status_code == 201, response.text
        sid = uuid.UUID(str(decode_access_token(response.json()["access_token"])["sid"]))
    assert _count(admin_db, sid) == 0


# --- 14. platform request cleanup ------------------------------------------
def test_platform_request_cleanup(
    admin_db: Session, client: TestClient, platform_admin: dict
) -> None:
    sid = uuid.UUID(str(decode_access_token(platform_admin["access_token"])["sid"]))
    response = client.get("/api/v1/platform/clinics", headers=platform_admin["headers"])
    assert response.status_code == 200, response.text
    assert _count(admin_db, sid) == 0


# --- 16-19. catalog properties ---------------------------------------------
def test_exact_grant_matrix(admin_db: Session) -> None:
    checks = {
        "clinicflow_rls_runtime": True,
        "clinicflow_platform": True,
        "clinicflow_app": False,
        "clinicflow_auth": False,
        "clinicflow_auth_worker": False,
        "clinicflow_public": False,
    }
    for role, expected in checks.items():
        actual = admin_db.execute(
            text("SELECT has_function_privilege(:r, :f, 'EXECUTE')"),
            {"r": role, "f": FN},
        ).scalar_one()
        assert bool(actual) is expected, f"{role}: expected {expected}, got {actual}"
    public = admin_db.execute(
        text(
            "SELECT count(*) FROM pg_proc p LEFT JOIN aclexplode(p.proacl) a ON true "
            "WHERE p.oid = CAST(:f AS regprocedure) AND a.grantee = 0"
        ),
        {"f": FN},
    ).scalar_one()
    assert int(public) == 0, "PUBLIC must not have EXECUTE"
    admin_db.rollback()


def test_function_security_properties(admin_db: Session) -> None:
    row = admin_db.execute(
        text(
            "SELECT pg_get_userbyid(proowner) AS owner, prosecdef, proconfig::text "
            "FROM pg_proc WHERE oid = CAST(:f AS regprocedure)"
        ),
        {"f": FN},
    ).mappings().one()
    assert row["owner"] == "clinicflow_definer"
    assert row["prosecdef"] is True
    assert "search_path=pg_catalog, public" in row["proconfig"].replace("'", "")
    admin_db.rollback()


def _current_revision(admin_db: Session) -> str:
    value = admin_db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    admin_db.rollback()
    return str(value)


def _function_properties(admin_db: Session, function_name: str) -> dict:
    row = admin_db.execute(
        text(
            "SELECT pg_get_userbyid(p.proowner) AS owner, p.prosecdef, "
            "p.proconfig::text AS proconfig, p.provolatile, p.proisstrict, "
            "p.prorettype::regtype::text AS rettype, pg_get_functiondef(p.oid) AS definition "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'app' AND p.proname = :name AND p.pronargs = :args"
        ),
        {"name": function_name, "args": 1 if function_name == "end_session_contexts" else 3},
    ).mappings().one()
    admin_db.rollback()
    return dict(row)


def _function_grants(admin_db: Session, function_name: str) -> set:
    args = 1 if function_name == "end_session_contexts" else 3
    rows = admin_db.execute(
        text(
            "SELECT coalesce(pg_get_userbyid(a.grantee), 'PUBLIC') AS grantee, "
            "a.privilege_type FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "LEFT JOIN aclexplode(p.proacl) a ON true "
            "WHERE n.nspname = 'app' AND p.proname = :name AND p.pronargs = :args"
        ),
        {"name": function_name, "args": args},
    ).all()
    admin_db.rollback()
    return {(str(r[0]), str(r[1])) for r in rows if r[1] is not None}


def _assert_caller_bound_function(admin_db: Session) -> None:
    """The Phase A function must be identical in both migration states."""
    props = _function_properties(admin_db, "end_request_contexts")
    assert props["owner"] == "clinicflow_definer"
    assert props["prosecdef"] is True
    assert "search_path=pg_catalog, public" in props["proconfig"].replace("'", "")
    assert props["provolatile"] == "v"
    assert props["proisstrict"] is False
    assert props["rettype"] == "integer"
    assert "backend_start" not in props["definition"].split("DELETE FROM", 1)[-1]
    assert _function_grants(admin_db, "end_request_contexts") == {
        ("clinicflow_definer", "EXECUTE"),
        ("clinicflow_platform", "EXECUTE"),
        ("clinicflow_rls_runtime", "EXECUTE"),
    }


def test_legacy_function_state_across_phase_a_and_b(admin_db: Session, db: Session) -> None:
    """Verify both migration states explicitly and restore the original revision.

    Phase A (a23b) retains the legacy session-wide function; Phase B (a23c) retires
    it. The original Phase A assertion (legacy exists) is preserved and strengthened
    with full catalog checks at the a23b revision.
    """
    # Derive the actual head; do not assume a specific migration head exists.
    original = _current_revision(admin_db)
    assert original, "the disposable database must report an Alembic revision"
    config = Config(str(conftest.BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(conftest.BACKEND_DIR / "alembic"))

    def assert_phase_b() -> None:
        assert _current_revision(admin_db) == "a23c00000001"
        # No legacy function and no overload of that name in the app schema.
        overloads = admin_db.execute(
            text(
                "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
                "WHERE n.nspname = 'app' AND p.proname = 'end_session_contexts'"
            )
        ).scalar_one()
        admin_db.rollback()
        assert int(overloads) == 0
        _assert_caller_bound_function(admin_db)

    def assert_phase_a() -> None:
        assert _current_revision(admin_db) == "a23b00000001"
        props = _function_properties(admin_db, "end_session_contexts")
        assert props["owner"] == "clinicflow_definer"
        assert props["prosecdef"] is True
        assert "search_path=pg_catalog, public" in props["proconfig"].replace("'", "")
        assert props["provolatile"] == "v"
        assert props["proisstrict"] is False
        assert props["rettype"] == "void"
        assert "DELETE FROM app_private.request_context" in props["definition"]
        assert _function_grants(admin_db, "end_session_contexts") == {
            ("clinicflow_app", "EXECUTE"),
            ("clinicflow_auth", "EXECUTE"),
            ("clinicflow_definer", "EXECUTE"),
            ("clinicflow_platform", "EXECUTE"),
            ("clinicflow_rls_runtime", "EXECUTE"),
        }
        _assert_caller_bound_function(admin_db)

    try:
        admin_db.rollback()
        db.rollback()
        # Move to the Phase A state from whatever head the suite started at.
        if original != "a23b00000001":
            command.downgrade(config, "a23b00000001")
        assert_phase_a()

        command.upgrade(config, "a23c00000001")
        assert_phase_b()
    finally:
        current = _current_revision(admin_db)
        if current != original:
            admin_db.rollback()
            if original == "a23b00000001" and current != original:
                command.downgrade(config, original)
            else:
                command.upgrade(config, original)
        admin_db.rollback()
        assert _current_revision(admin_db) == original


def test_backend_start_is_not_a_cleanup_boundary(admin_db: Session) -> None:
    definition = admin_db.execute(
        text("SELECT pg_get_functiondef(CAST(:f AS regprocedure))"), {"f": FN}
    ).scalar_one()
    # The word appears only in an explanatory comment; it must not be part of
    # the deletion predicate or the function signature.
    assert "rc.backend_start" not in definition
    assert "p_backend_start" not in definition
    admin_db.rollback()
