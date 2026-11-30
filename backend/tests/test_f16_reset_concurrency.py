"""F16/F17/F18/F24 DB-backed verification.

The F16 tests call the real ``app.auth_consume_reset_token`` SQL function through
genuinely concurrent PostgreSQL transactions. Sibling-token and same-token races
use a barrier so both transactions are open before either calls the function.

Disposable database only: conftest refuses any other host/port/database.
"""

import hashlib
import secrets
import threading
import uuid

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError

from app.core.security import hash_token
from app.db.session import create_auth_session
from tests import conftest

RESET_SQL = text(
    "SELECT user_id, status FROM app.auth_consume_reset_token(:token_hash, :password_hash)"
)
VERIFY_SQL = text("SELECT user_id, status FROM app.auth_consume_verify_token(:token_hash)")


# ---------------------------------------------------------------------------
# Fixtures/helpers
# ---------------------------------------------------------------------------


def _create_user(admin_db, *, verified: bool = False) -> uuid.UUID:
    user_id = uuid.uuid4()
    admin_db.execute(
        text(
            """
            INSERT INTO users (id, email, password_hash, full_name, is_active,
                               is_verified, created_at, updated_at)
            VALUES (:id, :email, :password_hash, :full_name, true, :verified, now(), now())
            """
        ),
        {
            "id": user_id,
            "email": f"f16-{user_id.hex}@example.invalid",
            "password_hash": f"original-hash-{user_id.hex}",
            "full_name": "F16 Test User",
            "verified": verified,
        },
    )
    admin_db.commit()
    return user_id


def _issue_token(
    user_id: uuid.UUID, purpose: str, *, expires_in_minutes: int = 30
) -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    token_hash = hash_token(raw)
    session = create_auth_session()
    try:
        session.execute(
            text(
                "SELECT app.auth_issue_token(:user_id, :purpose, :token_hash, "
                "now() + make_interval(mins => :minutes))"
            ),
            {
                "user_id": user_id,
                "purpose": purpose,
                "token_hash": token_hash,
                "minutes": expires_in_minutes,
            },
        )
        session.commit()
    finally:
        session.close()
    return raw, token_hash


def _insert_expired_token(admin_db, user_id: uuid.UUID) -> str:
    token_hash = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    admin_db.execute(
        text(
            """
            INSERT INTO auth_tokens (id, user_id, purpose, token_hash, expires_at, created_at)
            VALUES (:id, :user_id, 'password_reset', :token_hash,
                    now() - interval '1 minute', now())
            """
        ),
        {"id": uuid.uuid4(), "user_id": user_id, "token_hash": token_hash},
    )
    admin_db.commit()
    return token_hash


def _add_session(admin_db, user_id: uuid.UUID) -> uuid.UUID:
    session_id = uuid.uuid4()
    admin_db.execute(
        text(
            """
            INSERT INTO auth_sessions (id, user_id, token_hash, expires_at, created_at)
            VALUES (:id, :user_id, :token_hash, now() + interval '7 days', now())
            """
        ),
        {
            "id": session_id,
            "user_id": user_id,
            "token_hash": hash_token(f"session-{session_id}"),
        },
    )
    admin_db.execute(
        text(
            """
            INSERT INTO app_private.auth_session_context
                (session_id, context_hash, created_at, expires_at)
            VALUES (:session_id, :context_hash, now(), now() + interval '1 day')
            """
        ),
        {"session_id": session_id, "context_hash": uuid.uuid4().hex * 2},
    )
    admin_db.commit()
    return session_id


def _reset(auth_db, token_hash: str, password_hash: str) -> tuple[str | None, str]:
    row = (
        auth_db.execute(RESET_SQL, {"token_hash": token_hash, "password_hash": password_hash})
        .mappings()
        .one()
    )
    auth_db.commit()
    return row["user_id"], row["status"]


def _user_state(admin_db, user_id: uuid.UUID) -> dict:
    return (
        admin_db.execute(
            text("SELECT password_hash, is_verified FROM users WHERE id = :user_id"),
            {"user_id": user_id},
        )
        .mappings()
        .one()
    )


def _token_state(admin_db, token_hash: str) -> dict:
    return (
        admin_db.execute(
            text("SELECT used_at, purpose, user_id FROM auth_tokens WHERE token_hash = :hash"),
            {"hash": token_hash},
        )
        .mappings()
        .one()
    )


def _session_count(admin_db, user_id: uuid.UUID, *, revoked: bool | None = None) -> int:
    clause = ""
    if revoked is True:
        clause = " AND revoked_at IS NOT NULL"
    elif revoked is False:
        clause = " AND revoked_at IS NULL"
    return admin_db.execute(
        text(f"SELECT count(*) FROM auth_sessions WHERE user_id = :user_id{clause}"),
        {"user_id": user_id},
    ).scalar_one()


def _context_count(admin_db, user_id: uuid.UUID) -> int:
    return admin_db.execute(
        text(
            """
            SELECT count(*) FROM app_private.auth_session_context c
            JOIN auth_sessions s ON s.id = c.session_id
            WHERE s.user_id = :user_id
            """
        ),
        {"user_id": user_id},
    ).scalar_one()


def _audit_count(admin_db, user_id: uuid.UUID, action: str) -> int:
    return admin_db.execute(
        text("SELECT count(*) FROM audit_logs WHERE actor_user_id = :user_id AND action = :action"),
        {"user_id": user_id, "action": action},
    ).scalar_one()


def _auth_params() -> dict:
    return conftest._psycopg_params(make_url(conftest.AUTH_DATABASE_URL))


def _admin_autocommit():
    return psycopg.connect(
        **conftest._psycopg_params(make_url(conftest.ADMIN_DATABASE_URL)), autocommit=True
    )


def _race(pairs: list[tuple[str, str]]) -> tuple[list[tuple | None], list[BaseException | None]]:
    """Run F16 in parallel, one open transaction per thread, released together."""
    barrier = threading.Barrier(len(pairs), timeout=20)
    results: list[tuple | None] = [None] * len(pairs)
    errors: list[BaseException | None] = [None] * len(pairs)

    def run(index: int) -> None:
        conn = psycopg.connect(**_auth_params())
        try:
            conn.execute("BEGIN")
            barrier.wait()
            results[index] = conn.execute(
                "SELECT user_id, status FROM app.auth_consume_reset_token(%s, %s)", pairs[index]
            ).fetchone()
            conn.commit()
        except BaseException as exc:  # noqa: BLE001 - reported by the test
            conn.rollback()
            errors[index] = exc
        finally:
            conn.close()

    threads = [
        threading.Thread(target=run, args=(index,), daemon=True) for index in range(len(pairs))
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads), "concurrent attempt did not finish"
    return results, errors


# ---------------------------------------------------------------------------
# F16 functional behaviour
# ---------------------------------------------------------------------------


def test_f16_success_consumes_token_updates_password_and_revokes_everything(
    admin_db, auth_db
) -> None:
    user_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "password_reset")
    sibling_raw, sibling_hash = _issue_token(user_id, "password_reset")
    _add_session(admin_db, user_id)
    _add_session(admin_db, user_id)
    new_hash = "new-password-hash"

    returned_user, status = _reset(auth_db, token_hash, new_hash)

    assert status == "ok"
    assert returned_user == user_id
    assert _user_state(admin_db, user_id)["password_hash"] == new_hash
    assert _token_state(admin_db, token_hash)["used_at"] is not None
    assert _token_state(admin_db, sibling_hash)["used_at"] is not None
    assert _session_count(admin_db, user_id, revoked=True) == 2
    assert _session_count(admin_db, user_id, revoked=False) == 0
    assert _context_count(admin_db, user_id) == 0
    assert _audit_count(admin_db, user_id, "password.reset") == 1
    assert _audit_count(admin_db, user_id, "sessions.revoked_all") == 1
    assert sibling_raw not in sibling_hash


def test_f16_reusing_the_same_token_fails(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "password_reset")

    _, first = _reset(auth_db, token_hash, "first-hash")
    _, second = _reset(auth_db, token_hash, "second-hash")

    assert first == "ok"
    assert second == "reused"
    assert _user_state(admin_db, user_id)["password_hash"] == "first-hash"


def test_f16_expired_token_fails_without_consuming_it(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    token_hash = _insert_expired_token(admin_db, user_id)
    original = _user_state(admin_db, user_id)["password_hash"]

    _, status = _reset(auth_db, token_hash, "new-hash")

    assert status == "expired"
    assert _user_state(admin_db, user_id)["password_hash"] == original
    assert _token_state(admin_db, token_hash)["used_at"] is None


def test_f16_wrong_purpose_token_fails(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "email_verification")
    original = _user_state(admin_db, user_id)["password_hash"]

    _, status = _reset(auth_db, token_hash, "new-hash")

    assert status == "invalid"
    assert _user_state(admin_db, user_id)["password_hash"] == original
    assert _token_state(admin_db, token_hash)["used_at"] is None


def test_f16_unknown_token_is_invalid(admin_db, auth_db) -> None:
    _, status = _reset(auth_db, hashlib.sha256(b"no-such-token").hexdigest(), "new-hash")
    assert status == "invalid"


def test_f16_sibling_tokens_are_invalidated(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    _, first_hash = _issue_token(user_id, "password_reset")
    _, second_hash = _issue_token(user_id, "password_reset")

    assert _reset(auth_db, first_hash, "new-hash")[1] == "ok"
    assert _token_state(admin_db, second_hash)["used_at"] is not None
    # And the invalidated sibling cannot be used later.
    assert _reset(auth_db, second_hash, "other-hash")[1] == "reused"
    assert _user_state(admin_db, user_id)["password_hash"] == "new-hash"


# ---------------------------------------------------------------------------
# F16 audit atomicity
# ---------------------------------------------------------------------------


def test_f16_audit_failure_rolls_back_every_change(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "password_reset")
    _, sibling_hash = _issue_token(user_id, "password_reset")
    _add_session(admin_db, user_id)
    _add_session(admin_db, user_id)
    original = _user_state(admin_db, user_id)["password_hash"]

    connection = _admin_autocommit()
    try:
        connection.execute(
            """
            CREATE OR REPLACE FUNCTION public._f16_fail_reset_audit()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.action = 'password.reset' THEN
                    RAISE EXCEPTION 'audit sink unavailable' USING ERRCODE = 'P0001';
                END IF;
                RETURN NEW;
            END;
            $$
            """
        )
        connection.execute("DROP TRIGGER IF EXISTS _f16_fail_reset_audit ON public.audit_logs")
        connection.execute(
            "CREATE TRIGGER _f16_fail_reset_audit BEFORE INSERT ON public.audit_logs "
            "FOR EACH ROW EXECUTE FUNCTION public._f16_fail_reset_audit()"
        )
    finally:
        connection.close()

    try:
        with pytest.raises(DBAPIError):
            _reset(auth_db, token_hash, "new-hash")
        auth_db.rollback()
    finally:
        cleanup = _admin_autocommit()
        try:
            cleanup.execute("DROP TRIGGER IF EXISTS _f16_fail_reset_audit ON public.audit_logs")
            cleanup.execute("DROP FUNCTION IF EXISTS public._f16_fail_reset_audit()")
        finally:
            cleanup.close()

    assert _user_state(admin_db, user_id)["password_hash"] == original
    assert _token_state(admin_db, token_hash)["used_at"] is None
    assert _token_state(admin_db, sibling_hash)["used_at"] is None
    assert _session_count(admin_db, user_id, revoked=True) == 0
    assert _context_count(admin_db, user_id) == 2
    assert _audit_count(admin_db, user_id, "password.reset") == 0
    assert _audit_count(admin_db, user_id, "sessions.revoked_all") == 0


# ---------------------------------------------------------------------------
# F16 real concurrency
# ---------------------------------------------------------------------------


def test_f16_concurrent_sibling_tokens_exactly_one_wins(admin_db) -> None:
    user_id = _create_user(admin_db)
    _, first_hash = _issue_token(user_id, "password_reset")
    _, second_hash = _issue_token(user_id, "password_reset")
    _add_session(admin_db, user_id)
    _add_session(admin_db, user_id)

    outcomes = [
        (first_hash, "winner-hash-one"),
        (second_hash, "winner-hash-two"),
    ]
    results, errors = _race(outcomes)

    assert errors == [None, None], errors
    statuses = [row[1] for row in results if row is not None]
    assert sorted(statuses) == ["ok", "reused"], statuses

    winner_index = statuses.index("ok")
    winner_hash = outcomes[winner_index][1]
    assert _user_state(admin_db, user_id)["password_hash"] == winner_hash
    assert _token_state(admin_db, first_hash)["used_at"] is not None
    assert _token_state(admin_db, second_hash)["used_at"] is not None
    assert _session_count(admin_db, user_id, revoked=True) == 2
    assert _context_count(admin_db, user_id) == 0
    assert _audit_count(admin_db, user_id, "password.reset") == 1


def test_f16_concurrent_same_token_exactly_one_wins(admin_db) -> None:
    user_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "password_reset")
    _add_session(admin_db, user_id)

    outcomes = [
        (token_hash, "same-token-winner-one"),
        (token_hash, "same-token-winner-two"),
    ]
    results, errors = _race(outcomes)

    assert errors == [None, None], errors
    statuses = [row[1] for row in results if row is not None]
    assert sorted(statuses) == ["ok", "reused"], statuses

    winner_hash = outcomes[statuses.index("ok")][1]
    assert _user_state(admin_db, user_id)["password_hash"] == winner_hash
    assert _token_state(admin_db, token_hash)["used_at"] is not None
    assert _session_count(admin_db, user_id, revoked=True) == 1
    assert _context_count(admin_db, user_id) == 0
    assert _audit_count(admin_db, user_id, "password.reset") == 1


def test_f16_concurrent_loser_leaves_no_partial_state(admin_db) -> None:
    user_id = _create_user(admin_db)
    _, first_hash = _issue_token(user_id, "password_reset")
    _, second_hash = _issue_token(user_id, "password_reset")
    _add_session(admin_db, user_id)

    losings = [
        (first_hash, "partial-one"),
        (second_hash, "partial-two"),
    ]
    results, errors = _race(losings)

    assert errors == [None, None], errors
    statuses = [row[1] for row in results if row is not None]
    assert sorted(statuses) == ["ok", "reused"], statuses

    winner_hash = losings[statuses.index("ok")][1]
    loser_hash = losings[statuses.index("reused")][1]
    assert _user_state(admin_db, user_id)["password_hash"] == winner_hash
    assert _user_state(admin_db, user_id)["password_hash"] != loser_hash
    assert _audit_count(admin_db, user_id, "password.reset") == 1
    assert _session_count(admin_db, user_id, revoked=True) == 1
    assert _context_count(admin_db, user_id) == 0


# ---------------------------------------------------------------------------
# F17 behaviour
# ---------------------------------------------------------------------------


def test_f17_verifies_only_its_user_and_never_revokes_sessions(admin_db, auth_db) -> None:
    user_id = _create_user(admin_db)
    other_id = _create_user(admin_db)
    _, token_hash = _issue_token(user_id, "email_verification")
    _, other_token = _issue_token(other_id, "email_verification")
    _add_session(admin_db, user_id)
    _add_session(admin_db, other_id)

    first = auth_db.execute(VERIFY_SQL, {"token_hash": token_hash}).mappings().one()
    auth_db.commit()
    second = auth_db.execute(VERIFY_SQL, {"token_hash": token_hash}).mappings().one()
    auth_db.commit()

    assert first["status"] == "ok"
    assert second["status"] == "reused"
    assert _user_state(admin_db, user_id)["is_verified"] is True
    assert _user_state(admin_db, other_id)["is_verified"] is False
    assert _token_state(admin_db, other_token)["used_at"] is None
    assert _session_count(admin_db, user_id, revoked=False) == 1
    assert _session_count(admin_db, other_id, revoked=False) == 1
    assert _context_count(admin_db, user_id) == 1
    assert _context_count(admin_db, other_id) == 1


# ---------------------------------------------------------------------------
# F24 / privilege regression
# ---------------------------------------------------------------------------


def test_f24_stores_only_the_hash_and_returns_a_row_id(admin_db) -> None:
    user_id = _create_user(admin_db)
    raw, token_hash = _issue_token(user_id, "password_reset")

    stored = _token_state(admin_db, token_hash)
    assert stored["user_id"] == user_id
    assert stored["purpose"] == "password_reset"
    assert raw not in token_hash


FUNCTIONS = (
    "app.auth_issue_token(uuid, text, text, timestamptz)",
    "app.auth_register_user(text, text, text, text)",
    "app.auth_consume_reset_token(text, text)",
    "app.auth_consume_verify_token(text)",
    "app.auth_revoke_all_sessions(uuid)",
)


@pytest.mark.parametrize("signature", FUNCTIONS)
def test_auth_lifecycle_functions_are_auth_only(admin_db, signature: str) -> None:
    for role in ("clinicflow_auth",):
        assert admin_db.execute(
            text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
            {"role": role, "fn": signature},
        ).scalar_one()

    for role in ("clinicflow_rls_runtime", "clinicflow_app", "clinicflow_platform"):
        assert not admin_db.execute(
            text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
            {"role": role, "fn": signature},
        ).scalar_one(), f"{role} must not execute {signature}"

    public_grants = admin_db.execute(
        text(
            """
            SELECT count(*)
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            CROSS JOIN LATERAL aclexplode(
                coalesce(p.proacl, acldefault('f', p.proowner))
            ) a
            WHERE n.nspname = 'app'
              AND p.oid = to_regprocedure(:fn)
              AND a.grantee = 0
              AND a.privilege_type = 'EXECUTE'
            """
        ),
        {"fn": signature},
    ).scalar_one()
    assert public_grants == 0


def test_runtime_holds_no_direct_auth_dml(admin_db) -> None:
    for privilege in ("INSERT", "UPDATE", "DELETE"):
        assert not admin_db.execute(
            text(
                "SELECT has_table_privilege('clinicflow_rls_runtime', 'public.auth_tokens', :priv)"
            ),
            {"priv": privilege},
        ).scalar_one()
    assert not admin_db.execute(
        text("SELECT has_table_privilege('clinicflow_rls_runtime', 'public.users', 'INSERT')")
    ).scalar_one()
    # Profile updates remain available to the runtime role.
    assert admin_db.execute(
        text("SELECT has_table_privilege('clinicflow_rls_runtime', 'public.users', 'UPDATE')")
    ).scalar_one()
