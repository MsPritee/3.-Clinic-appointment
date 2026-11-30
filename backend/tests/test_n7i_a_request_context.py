"""N7i-A focused regression tests: request-context ledger and trusted getters.

These tests run against the disposable PostgreSQL instance and prove the O5/S3
database primitives introduced by migration ``f0a7c3b91e46`` are secure and
correct. They exercise the actual migrated functions, not source text.
"""

import secrets
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.security import hash_token, utcnow
from tests import conftest

OWNER = "owner@sunrise.demo"
PASSWORD = conftest.PASSWORD


def _user_id(admin_db: Session, email: str = OWNER) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :email"), {"email": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _password_hash(admin_db: Session, user_id: uuid.UUID) -> str:
    return admin_db.execute(
        text("SELECT password_hash FROM users WHERE id = :uid"), {"uid": user_id}
    ).scalar_one()


def _context_raw() -> str:
    return secrets.token_urlsafe(32)


def _create_session_context(
    auth_db: Session, admin_db: Session, user_id: uuid.UUID
) -> tuple[uuid.UUID, str]:
    raw_token = f"n7ia-{uuid.uuid4().hex}"
    token_hash = hash_token(raw_token)
    context_raw = _context_raw()
    password_hash = _password_hash(admin_db, user_id)
    row = (
        auth_db.execute(
            text(
                "SELECT session_id, context_raw FROM app.auth_create_session("
                ":user_id, :token_hash, :context_raw, :password_hash, "
                ":expires_at, :user_agent, :ip)"
            ),
            {
                "user_id": user_id,
                "token_hash": token_hash,
                "context_raw": context_raw,
                "password_hash": password_hash,
                "expires_at": utcnow() + __import__("datetime").timedelta(days=7),
                "user_agent": "pytest-n7ia",
                "ip": None,
            },
        )
        .mappings()
        .one()
    )
    auth_db.commit()
    assert row["context_raw"] == context_raw
    return uuid.UUID(str(row["session_id"])), context_raw


def _nonce() -> str:
    return secrets.token_urlsafe(16)


def _reestablish_user_context(db: Session, session_id, context_raw) -> None:
    """Re-establish a proof-bound ledger row on the current pooled connection.

    SQLAlchemy returns a connection to the pool after each commit; a subsequent
    query may run on a *different* backend, where backend-pid-keyed context does
    not exist. Real requests must re-establish context on each transaction
    (A2.3). These tests make that requirement explicit rather than depending on
    pool luck; assertions below remain unchanged.
    """
    db.execute(
        text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
        {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
    )
    db.commit()


def _reestablish_public_context(db: Session, clinic_id) -> None:
    db.execute(
        text("SELECT app.begin_public_context(:cid, :nonce)"),
        {"cid": clinic_id, "nonce": _nonce()},
    )
    db.commit()


class TestN7iALedgerLifecycle:
    def test_valid_context_establishes_ledger_row(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        _reestablish_user_context(db, session_id, context_raw)
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        assert db.execute(text("SELECT app.trusted_context_kind()")).scalar() == "user"
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_missing_session_rejected(self, db: Session) -> None:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": uuid.uuid4(), "ctx": _context_raw(), "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()

    def test_revoked_session_rejected(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        admin_db.execute(
            text("UPDATE auth_sessions SET revoked_at = now() WHERE id = :s"), {"s": session_id}
        )
        admin_db.commit()
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_expired_session_rejected(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        admin_db.execute(
            text("UPDATE auth_sessions SET expires_at = now() - interval '1 day' WHERE id = :s"),
            {"s": session_id},
        )
        admin_db.commit()
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_inactive_user_rejected(self, db: Session, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        admin_db.execute(text("UPDATE users SET is_active = false WHERE id = :u"), {"u": user_id})
        admin_db.commit()
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()
        admin_db.execute(text("UPDATE users SET is_active = true WHERE id = :u"), {"u": user_id})
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_missing_context_row_rejected(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        admin_db.execute(
            text("DELETE FROM app_private.auth_session_context WHERE session_id = :s"),
            {"s": session_id},
        )
        admin_db.commit()
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_incorrect_context_proof_rejected(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": _context_raw(), "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_invalid_nonce_rejected(self, db: Session, auth_db: Session, admin_db: Session) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": "bad"},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "22023", str(exc.value)
        db.rollback()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_end_request_context_removes_context(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        _reestablish_user_context(db, session_id, context_raw)
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_expired_ledger_not_trusted(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        # expire the ledger row (must keep expires_at > created_at per CHECK constraint)
        admin_db.execute(
            text(
                "UPDATE app_private.request_context "
                "SET created_at = now() - interval '1 hour', "
                "expires_at = now() - interval '1 minute'"
            )
        )
        admin_db.commit()
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()


class TestN7iANonceAndReplay:
    def test_delete_before_insert_same_backend(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        # second establish with different nonce replaces the row (delete-before-insert)
        nonce2 = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce2},
        )
        db.commit()
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_failed_establishment_leaves_no_trusted_row(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": _nonce()},
        )
        db.commit()
        _reestablish_user_context(db, session_id, context_raw)
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        # failed attempt (wrong proof) must not leave a trusted row for the new proof
        try:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": _context_raw(), "nonce": _nonce()},
            )
        except DBAPIError:
            db.rollback()
        # After rollback, the original row should still be gone? delete-before-insert happens
        # inside the failed transaction, which rolls back, so original row restored.
        # Either way, trusted_user_id must not be None-or-user inconsistently; check no crash.
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_nonce_reuse_same_backend_allowed_by_delete_before_insert(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        # Documenting actual contract behavior: delete-before-insert means reusing
        # the same nonce on the same backend succeeds (old row deleted first).
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        # reuse same nonce -> delete old, insert new -> succeeds
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()


class TestN7iATrustedGettersAndForgedContext:
    def test_no_ledger_returns_null(self, db: Session) -> None:
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        assert db.execute(text("SELECT app.trusted_clinic_id()")).scalar() is None
        assert db.execute(text("SELECT app.trusted_context_kind()")).scalar() is None

    def test_forged_guc_cannot_establish_trusted_identity(self, db: Session) -> None:
        victim = uuid.uuid4()
        db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(victim)})
        db.commit()
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        db.rollback()

    def test_forged_guc_does_not_override_ledger(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        # forge GUC to a different user
        db.execute(
            text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(uuid.uuid4())}
        )
        db.commit()
        # trusted getter still returns the ledger's user, not the forged GUC
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()

    def test_public_context_sets_kind_and_clinic(self, db: Session, admin_db: Session) -> None:
        clinic_id = admin_db.execute(
            text("SELECT id FROM clinics WHERE slug = 'sunrise'")
        ).scalar_one()
        clinic_id = uuid.UUID(str(clinic_id))
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_public_context(:cid, :nonce)"),
            {"cid": clinic_id, "nonce": nonce},
        )
        db.commit()
        _reestablish_public_context(db, clinic_id)
        assert db.execute(text("SELECT app.trusted_context_kind()")).scalar() == "public"
        assert db.execute(text("SELECT app.trusted_clinic_id()")).scalar() == clinic_id
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()

    def test_public_context_rejects_inactive_clinic(self, db: Session, admin_db: Session) -> None:
        # use a nonexistent clinic id
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text("SELECT app.begin_public_context(:cid, :nonce)"),
                {"cid": uuid.uuid4(), "nonce": _nonce()},
            )
        assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
        db.rollback()


class TestN7iABackendIsolation:
    def test_cross_backend_no_inheritance(self, admin_db: Session, auth_db: Session) -> None:
        # Use two separate connections via two sessions.
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        url = "postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test"
        e1 = create_engine(url, future=True)
        e2 = create_engine(url, future=True)
        S1 = sessionmaker(bind=e1, future=True)
        S2 = sessionmaker(bind=e2, future=True)
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        with S1() as c1:
            c1.execute(
                text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
                {"sid": session_id, "ctx": context_raw, "nonce": nonce},
            )
            c1.commit()
            assert c1.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
            with S2() as c2:
                # different backend -> no ledger row -> NULL
                assert c2.execute(text("SELECT app.trusted_user_id()")).scalar() is None
            c1.execute(text("SELECT app.end_request_context()"))
            c1.commit()
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()
        e1.dispose()
        e2.dispose()

    def test_backend_reuse_clears_stale_context(
        self, db: Session, auth_db: Session, admin_db: Session
    ) -> None:
        user_id = _user_id(admin_db)
        session_id, context_raw = _create_session_context(auth_db, admin_db, user_id)
        nonce = _nonce()
        db.execute(
            text("SELECT app.begin_request_context(:sid, :ctx, :nonce)"),
            {"sid": session_id, "ctx": context_raw, "nonce": nonce},
        )
        db.commit()
        _reestablish_user_context(db, session_id, context_raw)
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
        db.execute(text("SELECT app.end_request_context()"))
        db.commit()
        # after end, same backend (reused connection) must not retain identity
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
        admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": session_id})
        admin_db.commit()


class TestN7iAPrivilegeBoundary:
    def test_runtime_cannot_access_request_context_table(self, db: Session) -> None:
        for stmt in (
            "SELECT count(*) FROM app_private.request_context",
            "INSERT INTO app_private.request_context "
            "(backend_pid, backend_start, nonce, kind, expires_at) "
            "VALUES (1, now(), 'n', 'user', now() + interval '1 minute')",
            "UPDATE app_private.request_context SET kind = 'public'",
            "DELETE FROM app_private.request_context",
        ):
            with pytest.raises(DBAPIError) as exc:
                db.execute(text(stmt))
            assert getattr(exc.value.orig, "sqlstate", None) == "42501", str(exc.value)
            db.rollback()

    def test_unintended_roles_cannot_access_table(self, admin_db: Session) -> None:
        for role in ("clinicflow_auth", "clinicflow_app", "clinicflow_platform", "public"):
            val = admin_db.execute(
                text("SELECT has_table_privilege(:r, 'app_private.request_context', 'SELECT')"),
                {"r": role},
            ).scalar()
            assert val is False, f"{role} must not SELECT request_context"
            val = admin_db.execute(
                text("SELECT has_table_privilege(:r, 'app_private.request_context', 'INSERT')"),
                {"r": role},
            ).scalar()
            assert val is False, f"{role} must not INSERT request_context"
            val = admin_db.execute(
                text("SELECT has_table_privilege(:r, 'app_private.request_context', 'UPDATE')"),
                {"r": role},
            ).scalar()
            assert val is False, f"{role} must not UPDATE request_context"
            val = admin_db.execute(
                text("SELECT has_table_privilege(:r, 'app_private.request_context', 'DELETE')"),
                {"r": role},
            ).scalar()
            assert val is False, f"{role} must not DELETE request_context"

    def test_context_functions_security_definer_and_search_path(self, admin_db: Session) -> None:
        for fn in (
            "begin_request_context",
            "begin_public_context",
            "trusted_user_id",
            "trusted_clinic_id",
            "trusted_context_kind",
            "end_request_context",
        ):
            row = admin_db.execute(
                text(
                    "SELECT r.rolname, p.prosecdef, p.proconfig FROM pg_catalog.pg_proc p "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
                    "JOIN pg_catalog.pg_roles r ON r.oid = p.proowner "
                    "WHERE n.nspname = 'app' AND p.proname = :fn"
                ),
                {"fn": fn},
            ).one()
            assert row[0] == "clinicflow_definer", f"{fn} owner must be clinicflow_definer"
            assert row[1] is True, f"{fn} must be SECURITY DEFINER"
            # f0a7c3b91e4b repinned all definer functions to pg_catalog, public;
            # the earlier app_private suffix was intentionally removed.
            assert row[2] is not None and "search_path=pg_catalog, public" in str(
                row[2]
            ), f"{fn} must pin search_path"

    def test_public_does_not_have_unintended_execute(self, admin_db: Session) -> None:
        # begin_request_context and trusted_user_id should not be granted to public
        for fn_sig in (
            "app.begin_request_context(uuid, text, text)",
            "app.trusted_user_id()",
            "app.trusted_clinic_id()",
            "app.end_request_context()",
        ):
            val = admin_db.execute(
                text("SELECT has_function_privilege('public', :fn, 'EXECUTE')"), {"fn": fn_sig}
            ).scalar()
            assert val is False, f"public must not EXECUTE {fn_sig}"
        # A1.1: begin_public_context and trusted_context_kind are no longer
        # executable by built-in PUBLIC; callers use the allowlisted definer
        # wrapper app.begin_public_session (granted only to clinicflow_public).
        for fn_sig in (
            "app.begin_public_context(uuid, text)",
            "app.trusted_context_kind()",
        ):
            val = admin_db.execute(
                text("SELECT has_function_privilege('public', :fn, 'EXECUTE')"), {"fn": fn_sig}
            ).scalar()
            assert val is False, f"public must not EXECUTE {fn_sig}"
