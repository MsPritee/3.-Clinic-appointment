"""B-5 — trusted clinic-staff identity (approved Option A).

All tests use the real disposable PostgreSQL database and real RLS enforcement.
No mock or SQL-string inspection substitutes for a database assertion.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import (
    TRUSTED_CONTEXT_KEY,
    end_trusted_context,
    engine,
    set_clinic_context,
    set_trusted_clinic_context,
)
from tests.conftest import establish_trusted_context

OWNER = "owner@sunrise.demo"
OTHER = "owner@lakeside.demo"
SUNRISE = "sunrise"
LAKESIDE = "lakeside"
FN_USER = "app.trusted_clinic_user_id()"
FN_ADMIN = "app.is_active_clinic_admin_for_clinic_context(uuid)"


@pytest.fixture(autouse=True)
def _cleanup_shared_db(db: Session):
    """Never leave a trusted ledger row on a pooled backend for the next test."""
    yield
    db.rollback()
    end_trusted_context(db)
    db.rollback()


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    admin_db.rollback()
    return uuid.UUID(str(value))


def _clinic_id(admin_db: Session, slug: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = :s"), {"s": slug}
    ).scalar_one()
    admin_db.rollback()
    return uuid.UUID(str(value))


def _clinic_context(db: Session, admin_db: Session, email: str, slug: str):
    """Establish a real proof-bound clinic context for ``email`` at ``slug``."""
    user_id = _user_id(admin_db, email)
    clinic_id = _clinic_id(admin_db, slug)
    establish_trusted_context(db, admin_db, user_id)
    nonce = db.info[TRUSTED_CONTEXT_KEY]["nonce"]
    db.execute(text("SELECT app.begin_clinic_context(:c, :n)"), {"c": clinic_id, "n": nonce})
    set_trusted_clinic_context(db, clinic_id, nonce)
    set_clinic_context(db, clinic_id)
    db.commit()
    return user_id, clinic_id


def _helper(db: Session, clinic_id: uuid.UUID) -> bool:
    return bool(
        db.execute(
            text("SELECT app.is_active_clinic_admin_for_clinic_context(:c)"),
            {"c": clinic_id},
        ).scalar_one()
    )


def _drop_cached_context(db: Session) -> None:
    """Prevent after_begin re-establishment while leaving the ledger row intact."""
    db.info.pop(TRUSTED_CONTEXT_KEY, None)


def _set_membership(admin_db: Session, user_id, clinic_id, status: str) -> None:
    admin_db.execute(
        text(
            "UPDATE clinic_memberships SET status = :s "
            "WHERE user_id = :u AND clinic_id = :c"
        ),
        {"s": status, "u": str(user_id), "c": str(clinic_id)},
    )
    admin_db.commit()


def _set_clinic_status(admin_db: Session, clinic_id, status: str) -> None:
    admin_db.execute(
        text("UPDATE clinics SET status = :s WHERE id = :c"),
        {"s": status, "c": str(clinic_id)},
    )
    admin_db.commit()


# 1 — cross-clinic denial -----------------------------------------------------
def test_cross_clinic_denial(db: Session, admin_db: Session) -> None:
    owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    lakeside_id = _clinic_id(admin_db, LAKESIDE)
    assert _helper(db, sunrise_id) is True
    assert _helper(db, lakeside_id) is False
    assert db.execute(text("SELECT app.trusted_clinic_user_id()")).scalar_one() == owner_id
    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() == sunrise_id
    blocked = db.execute(
        text("SELECT count(*) FROM patients WHERE clinic_id = :c"), {"c": lakeside_id}
    ).scalar_one()
    assert int(blocked) == 0


# 2 — revoked membership ------------------------------------------------------
def test_revoked_membership_denied(db: Session, admin_db: Session) -> None:
    owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"] if TRUSTED_CONTEXT_KEY in db.info else None
    _drop_cached_context(db)
    assert _helper(db, sunrise_id) is True
    try:
        _set_membership(admin_db, owner_id, sunrise_id, "inactive")
        db.rollback()  # new statement snapshot under READ COMMITTED
        assert _helper(db, sunrise_id) is False
        # The ledger row itself is unchanged: only the live membership check denies.
        assert db.execute(text("SELECT app.trusted_clinic_user_id()")).scalar_one() == owner_id
    finally:
        _set_membership(admin_db, owner_id, sunrise_id, "active")
        if sid is not None:
            admin_db.execute(
                text("DELETE FROM app_private.request_context WHERE session_id = :s"),
                {"s": str(sid)},
            )
            admin_db.commit()


# 3 — clinic deactivation -----------------------------------------------------
def test_clinic_deactivation_denied(db: Session, admin_db: Session) -> None:
    _owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"] if TRUSTED_CONTEXT_KEY in db.info else None
    _drop_cached_context(db)
    assert _helper(db, sunrise_id) is True
    try:
        _set_clinic_status(admin_db, sunrise_id, "suspended")
        db.rollback()
        assert _helper(db, sunrise_id) is False
        assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() == sunrise_id
    finally:
        _set_clinic_status(admin_db, sunrise_id, "active")
        if sid is not None:
            admin_db.execute(
                text("DELETE FROM app_private.request_context WHERE session_id = :s"),
                {"s": str(sid)},
            )
            admin_db.commit()


# 4 — expired proof -----------------------------------------------------------
def test_expired_clinic_context_denied(db: Session, admin_db: Session) -> None:
    _owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    _drop_cached_context(db)
    admin_db.execute(
        text(
            "UPDATE app_private.request_context "
            "SET created_at = now() - interval '10 min', "
            "    expires_at = now() - interval '1 min' "
            "WHERE session_id = :s"
        ),
        {"s": str(sid)},
    )
    admin_db.commit()
    db.rollback()
    assert db.execute(text("SELECT app.trusted_clinic_user_id()")).scalar_one() is None
    assert db.execute(text("SELECT app.trusted_staff_clinic_id()")).scalar_one() is None
    assert _helper(db, sunrise_id) is False


# 5 — forged GUCs -------------------------------------------------------------
def test_forged_guc_cannot_change_clinic_identity(db: Session, admin_db: Session) -> None:
    owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    other_id = _user_id(admin_db, OTHER)
    lakeside_id = _clinic_id(admin_db, LAKESIDE)
    db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(other_id)})
    db.execute(
        text("SELECT set_config('app.current_clinic_id', :v, true)"),
        {"v": str(lakeside_id)},
    )
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None
    assert db.execute(text("SELECT app.trusted_clinic_user_id()")).scalar_one() == owner_id
    assert _helper(db, sunrise_id) is True
    assert _helper(db, lakeside_id) is False


# 6 — backend switching -------------------------------------------------------
def test_backend_switch_reestablishes_clinic_identity(db: Session, admin_db: Session) -> None:
    owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    sid = db.info[TRUSTED_CONTEXT_KEY]["session_id"]
    pid_before = int(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
    db.rollback()
    engine.dispose()
    assert _helper(db, sunrise_id) is True
    pid_after = int(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
    assert pid_after != pid_before
    assert db.execute(text("SELECT app.trusted_clinic_user_id()")).scalar_one() == owner_id
    db.commit()  # make the re-established ledger row visible to admin_db
    rows = admin_db.execute(
        text(
            "SELECT count(*) FROM app_private.request_context "
            "WHERE session_id = :s AND kind = 'clinic' AND backend_pid = :p"
        ),
        {"s": str(sid), "p": pid_after},
    ).scalar_one()
    admin_db.rollback()
    assert int(rows) == 1


# 7 — transaction boundaries / READ COMMITTED ---------------------------------
def test_read_committed_sees_concurrent_revocation_next_statement(
    db: Session, admin_db: Session
) -> None:
    owner_id, sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    _drop_cached_context(db)
    assert _helper(db, sunrise_id) is True  # starts db's transaction
    try:
        _set_membership(admin_db, owner_id, sunrise_id, "inactive")
        # Same db transaction, next statement: READ COMMITTED takes a fresh snapshot.
        assert _helper(db, sunrise_id) is False
    finally:
        _set_membership(admin_db, owner_id, sunrise_id, "active")


# 8 — platform escalation denial ----------------------------------------------
def test_clinic_context_cannot_escalate_platform(db: Session, admin_db: Session) -> None:
    _owner_id, _sunrise_id = _clinic_context(db, admin_db, OWNER, SUNRISE)
    assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() is None
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False


# 9 — catalog security properties ---------------------------------------------
def test_function_security_properties(admin_db: Session) -> None:
    for fn in (FN_USER, FN_ADMIN):
        row = admin_db.execute(
            text(
                "SELECT pg_get_userbyid(p.proowner) AS owner, p.prosecdef, "
                "p.proconfig::text AS cfg, p.provolatile AS vol "
                "FROM pg_proc p WHERE p.oid = CAST(:f AS regprocedure)"
            ),
            {"f": fn},
        ).mappings().one()
        assert row["owner"] == "clinicflow_definer"
        assert row["prosecdef"] is True
        assert row["cfg"] == '{"search_path=pg_catalog, public"}'
        assert row["vol"] == "s"

        grants = admin_db.execute(
            text(
                "SELECT coalesce(pg_get_userbyid(a.grantee),'PUBLIC') AS grantee "
                "FROM pg_proc p LEFT JOIN aclexplode(p.proacl) a ON true "
                "WHERE p.oid = CAST(:f AS regprocedure)"
            ),
            {"f": fn},
        ).scalars().all()
        assert set(grants) == {
            "clinicflow_definer",
            "clinicflow_app",
            "clinicflow_rls_runtime",
        }

    for role in (
        "clinicflow_auth",
        "clinicflow_platform",
        "clinicflow_public",
        "clinicflow_auth_worker",
    ):
        for fn in (FN_USER, FN_ADMIN):
            allowed = admin_db.execute(
                text("SELECT has_function_privilege(:r, :f, 'EXECUTE')"),
                {"r": role, "f": fn},
            ).scalar_one()
            assert bool(allowed) is False, f"{role} must not execute {fn}"

    # Existing boundaries unchanged.
    old_owner = admin_db.execute(
        text(
            "SELECT pg_get_userbyid(proowner) FROM pg_proc "
            "WHERE oid = 'app.is_active_clinic_admin(uuid)'::regprocedure"
        )
    ).scalar_one()
    assert str(old_owner) == "clinicflow_test_admin"
    admin_db.rollback()
