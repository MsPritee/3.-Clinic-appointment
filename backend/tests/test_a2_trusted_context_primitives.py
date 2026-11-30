"""A2.0 — trusted context primitives (DB-backed).

Verifies begin_clinic_context, bounded expiry, context invalidation, kind-gated
staff getter, and function ownership/grants against the disposable database.
"""

from __future__ import annotations

import secrets
import uuid
from datetime import timedelta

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
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def _clinic_id(admin_db: Session, slug: str = "sunrise") -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = :s"), {"s": slug}
    ).scalar_one()
    return uuid.UUID(str(value))


def _create_session_context(auth_db: Session, admin_db: Session, user_id: uuid.UUID):
    raw_token = f"a20-{uuid.uuid4().hex}"
    context_raw = secrets.token_urlsafe(32)
    password_hash = admin_db.execute(
        text("SELECT password_hash FROM users WHERE id = :u"), {"u": user_id}
    ).scalar_one()
    row = (
        auth_db.execute(
            text(
                "SELECT session_id FROM app.auth_create_session("
                ":u, :th, :ctx, :pw, :exp, :ua, :ip)"
            ),
            {
                "u": user_id,
                "th": hash_token(raw_token),
                "ctx": context_raw,
                "pw": password_hash,
                "exp": utcnow() + timedelta(days=2),
                "ua": "pytest-a20",
                "ip": None,
            },
        )
        .mappings()
        .one()
    )
    auth_db.commit()
    return uuid.UUID(str(row["session_id"])), context_raw, hash_token(raw_token)


def _establish_user(db: Session, sid: uuid.UUID, context_raw: str) -> str:
    from app.db.session import set_trusted_user_context

    nonce = secrets.token_urlsafe(16)
    db.execute(
        text("SELECT app.begin_request_context(:s, :c, :n)"),
        {"s": sid, "c": context_raw, "n": nonce},
    )
    set_trusted_user_context(db, sid, context_raw, nonce)
    db.commit()
    # A2.3-prep re-establishes on the current backend when a query follows commit.
    db.execute(text("SELECT app.trusted_user_id()")).scalar_one()
    return db.info["trusted_context"]["nonce"]


def test_begin_clinic_context_establishes_trusted_staff_context(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db)
    clinic_id = _clinic_id(admin_db)
    sid, context_raw, _ = _create_session_context(auth_db, admin_db, user_id)
    nonce = _establish_user(db, sid, context_raw)
    # re-establish on the current pooled connection, then establish clinic context
    nonce = _establish_user(db, sid, context_raw)
    db.execute(
        text("SELECT app.begin_clinic_context(:c, :n)"), {"c": clinic_id, "n": nonce}
    )
    from app.db.session import set_trusted_clinic_context

    set_trusted_clinic_context(db, clinic_id, nonce)
    db.commit()
    assert db.execute(text("SELECT app.trusted_context_kind()")).scalar() == "clinic"
    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar() == clinic_id
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_bounded_expiry_uses_session_and_context_expiry(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db)
    sid, context_raw, _ = _create_session_context(auth_db, admin_db, user_id)
    _establish_user(db, sid, context_raw)
    row = admin_db.execute(
        text(
            "SELECT rc.expires_at AS ledger_expiry, s.expires_at AS session_expiry, "
            "c.expires_at AS context_expiry FROM app_private.request_context rc "
            "JOIN auth_sessions s ON s.id = rc.session_id "
            "JOIN app_private.auth_session_context c ON c.session_id = s.id "
            "WHERE rc.session_id = :s AND rc.kind = 'user'"
        ),
        {"s": sid},
    ).mappings().one()
    assert row["ledger_expiry"] <= row["session_expiry"]
    assert row["ledger_expiry"] <= row["context_expiry"]
    assert row["ledger_expiry"] <= utcnow() + timedelta(minutes=5, seconds=5)
    assert row["ledger_expiry"] > utcnow()
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_begin_clinic_context_requires_user_context_and_matching_nonce(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    clinic_id = _clinic_id(admin_db)
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"),
            {"c": clinic_id, "n": secrets.token_urlsafe(16)},
        )
    assert getattr(exc.value.orig, "sqlstate", None) == "42501"
    db.rollback()

    user_id = _user_id(admin_db)
    sid, context_raw, _ = _create_session_context(auth_db, admin_db, user_id)
    _establish_user(db, sid, context_raw)
    _establish_user(db, sid, context_raw)
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"),
            {"c": clinic_id, "n": secrets.token_urlsafe(16)},
        )
    assert getattr(exc.value.orig, "sqlstate", None) == "42501"
    db.rollback()
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_begin_clinic_context_rejects_clinic_without_active_membership(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db)
    lakeside = _clinic_id(admin_db, "lakeside")
    sid, context_raw, _ = _create_session_context(auth_db, admin_db, user_id)
    nonce = _establish_user(db, sid, context_raw)
    nonce = _establish_user(db, sid, context_raw)
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"), {"c": lakeside, "n": nonce}
        )
    assert getattr(exc.value.orig, "sqlstate", None) == "42501"
    db.rollback()
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_begin_clinic_context_rejects_expired_session(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db)
    clinic_id = _clinic_id(admin_db)
    sid, context_raw, _ = _create_session_context(auth_db, admin_db, user_id)
    nonce = _establish_user(db, sid, context_raw)
    admin_db.execute(
        text("UPDATE auth_sessions SET expires_at = now() - interval '1 minute' WHERE id = :s"),
        {"s": sid},
    )
    admin_db.commit()
    # A2.3-prep would re-establish (and reject) on the next query; clear cached
    # artifacts so this test exercises the definer's own expiry check directly.
    from app.db.session import end_trusted_context

    db.rollback()
    end_trusted_context(db)
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"), {"c": clinic_id, "n": nonce}
        )
    assert getattr(exc.value.orig, "sqlstate", None) == "42501"
    db.rollback()
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_public_context_cannot_satisfy_staff_getter(db: Session, admin_db: Session) -> None:
    clinic_id = _clinic_id(admin_db)
    db.execute(
        text("SELECT app.begin_public_context(:c, :n)"),
        {"c": clinic_id, "n": secrets.token_urlsafe(16)},
    )
    db.commit()
    db.execute(
        text("SELECT app.begin_public_context(:c, :n)"),
        {"c": clinic_id, "n": secrets.token_urlsafe(16)},
    )
    db.commit()
    assert db.execute(text("SELECT app.trusted_context_kind()")).scalar() == "public"
    assert db.execute(text("SELECT app.trusted_clinic_id()")).scalar() == clinic_id
    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar() is None
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()


def test_invalidate_request_contexts_by_token_hash(
    db: Session, auth_db: Session, admin_db: Session
) -> None:
    user_id = _user_id(admin_db)
    sid, context_raw, token_hash = _create_session_context(auth_db, admin_db, user_id)
    _establish_user(db, sid, context_raw)
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar() == user_id
    # A2.3-prep caches proof artifacts; clear them so the invalidation's effect is
    # observed instead of being silently re-established on the next query.
    from app.db.session import end_trusted_context

    db.rollback()
    end_trusted_context(db)
    auth_db.execute(
        text("SELECT app.invalidate_request_contexts(:h)"), {"h": token_hash}
    )
    auth_db.commit()
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar() is None
    admin_db.execute(text("DELETE FROM auth_sessions WHERE id = :s"), {"s": sid})
    admin_db.commit()


def test_function_metadata_and_execute_grants(admin_db: Session) -> None:
    for fn, expected_roles, denied_roles in (
        (
            "app.begin_clinic_context(uuid, text)",
            ("clinicflow_app", "clinicflow_rls_runtime"),
            ("public", "clinicflow_public", "clinicflow_platform"),
        ),
        (
            "app.invalidate_request_contexts(text)",
            ("clinicflow_app", "clinicflow_rls_runtime", "clinicflow_auth"),
            ("public", "clinicflow_public", "clinicflow_platform"),
        ),
        (
            "app.trusted_staff_clinic_id()",
            ("clinicflow_app", "clinicflow_rls_runtime"),
            ("public", "clinicflow_public", "clinicflow_platform"),
        ),
    ):
        for role in expected_roles:
            assert admin_db.execute(
                text("SELECT has_function_privilege(:r, :f, 'EXECUTE')"),
                {"r": role, "f": fn},
            ).scalar_one() is True, f"{role} must EXECUTE {fn}"
        for role in denied_roles:
            assert admin_db.execute(
                text("SELECT has_function_privilege(:r, :f, 'EXECUTE')"),
                {"r": role, "f": fn},
            ).scalar_one() is False, f"{role} must not EXECUTE {fn}"
        name = fn.split("(")[0].split(".")[1]
        row = admin_db.execute(
            text(
                "SELECT r.rolname, p.prosecdef, p.proconfig FROM pg_proc p "
                "JOIN pg_namespace n ON n.oid = p.pronamespace "
                "JOIN pg_roles r ON r.oid = p.proowner "
                "WHERE n.nspname = 'app' AND p.proname = :fn"
            ),
            {"fn": name},
        ).one()
        assert row[0] == "clinicflow_definer"
        assert row[1] is True
        assert "search_path=pg_catalog, public" in str(row[2])
