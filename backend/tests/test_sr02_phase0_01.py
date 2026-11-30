"""SR-02 Phase 0, slice 0.1: audit and platform access cleanup.

These tests run against the real restricted runtime login and prove the
approved 0.1 state:

* ``audit_isolation`` is clinic-only in both ``USING`` and ``WITH CHECK``, and
  no longer reads ``platform_admins``;
* ``platform_admin_read_self`` is gone and ``clinicflow_app`` has no ``SELECT``
  on ``platform_admins``;
* legitimate clinic audit writes/reads still work;
* a null-clinic audit write fails closed, including for a platform admin;
* F11 still works because it is ``SECURITY DEFINER``; 0.2 later moves F12-F15
  to the dedicated platform credential;
* the slice 0A runtime-role hardening is intact.

Review record: docs/security/SR02_PHASE0_SLICE_0_1.md.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from tests import conftest

PLATFORM = "platform@clinicflow.dev"


def _set_context(db: Session, *, user_id=None, clinic_id=None) -> None:
    db.rollback()
    if user_id is not None:
        db.execute(
            text("SELECT set_config('app.current_user_id', :value, true)"),
            {"value": str(user_id)},
        )
    if clinic_id is not None:
        db.execute(
            text("SELECT set_config('app.current_clinic_id', :value, true)"),
            {"value": str(clinic_id)},
        )


def _insert_audit(db: Session, *, clinic_id, actor_user_id, action: str) -> uuid.UUID:
    audit_id = uuid.uuid4()
    db.execute(
        text(
            """
            INSERT INTO audit_logs (
                id, clinic_id, actor_user_id, action, resource_type,
                resource_id, meta, created_at
            )
            VALUES (
                :id, :clinic_id, :actor_user_id, :action, 'sr02_test',
                NULL, '{}'::jsonb, now()
            )
            """
        ),
        {
            "id": audit_id,
            "clinic_id": clinic_id,
            "actor_user_id": actor_user_id,
            "action": action,
        },
    )
    return audit_id


def _expect_rls_denial(exc: DBAPIError) -> None:
    message = str(exc.value).lower()
    assert (
        "row-level security" in message
        or "permission denied" in message
        or "42501" in message
    ), message


def test_policy_inventory_is_33_and_audit_is_clinic_only(db: Session) -> None:
    # Live catalog at head a23c00000001 (and after A2.2 Group 1 cutover) has 33
    # policies: the 31 counted by the earlier slice-0.1/AF-14 baseline plus
    # impact_isolation and notification_read_isolation added by
    # f0a7c3b91e4c_m4_availability_operations.py. The previous assertion of
    # 31 was stale (undercounted the two M4 availability policies). Group 1
    # cutover does not change the policy count (DROP + CREATE of the same 4
    # names). See A2.2_GROUP1_PRE_IMPLEMENTATION_GATE_REPORT.md section 3.
    count = db.execute(
        text("SELECT count(*) FROM pg_policies WHERE schemaname = 'public'")
    ).scalar_one()
    assert count == 33

    policy = db.execute(
        text(
            """
            SELECT roles::text, qual, with_check FROM pg_policies
            WHERE schemaname = 'public' AND tablename = 'audit_logs'
              AND policyname = 'audit_isolation'
            """
        )
    ).one()
    roles, qual, with_check = policy
    assert roles == "{clinicflow_app}"
    assert "platform_admins" not in qual.lower()
    assert "platform_admins" not in with_check.lower()
    for expression in (qual, with_check):
        assert "clinic_id = app.current_clinic_id()" in expression
        assert "app.current_clinic_id() IS NOT NULL" in expression


def test_platform_admin_table_access_is_removed(db: Session) -> None:
    assert db.execute(
        text(
            """
            SELECT count(*) FROM pg_policies
            WHERE schemaname = 'public' AND tablename = 'platform_admins'
            """
        )
    ).scalar_one() == 0

    assert db.execute(
        text(
            "SELECT has_table_privilege("
            "'clinicflow_app', 'public.platform_admins', 'SELECT')"
        )
    ).scalar_one() is False


def test_platform_admin_direct_read_is_denied_even_as_admin(
    db: Session, db_platform_admin: dict
) -> None:
    _set_context(db, user_id=db_platform_admin["user_id"])
    with pytest.raises(DBAPIError) as exc:
        db.execute(text("SELECT user_id FROM platform_admins")).fetchall()
    _expect_rls_denial(exc)
    db.rollback()


def test_legitimate_clinic_audit_write_and_read_work(
    db: Session, db_owner: dict
) -> None:
    clinic_id = db_owner["clinics"][0]["clinic_id"]
    _set_context(db, user_id=db_owner["user_id"], clinic_id=clinic_id)

    audit_id = _insert_audit(
        db,
        clinic_id=clinic_id,
        actor_user_id=db_owner["user_id"],
        action="sr02.phase0_1.clinic_write",
    )
    visible = db.execute(
        text("SELECT count(*) FROM audit_logs WHERE id = :id"), {"id": audit_id}
    ).scalar_one()
    assert visible == 1
    db.rollback()


def test_null_clinic_audit_write_fails_closed(db: Session, db_owner: dict) -> None:
    _set_context(db, user_id=db_owner["user_id"])
    with pytest.raises(DBAPIError) as exc:
        _insert_audit(
            db,
            clinic_id=None,
            actor_user_id=db_owner["user_id"],
            action="sr02.phase0_1.null_clinic_owner",
        )
    _expect_rls_denial(exc)
    db.rollback()


def test_platform_admin_null_clinic_audit_write_fails_closed(
    db: Session, db_platform_admin: dict
) -> None:
    # The old platform branch would have allowed this; 0.1 deliberately does not.
    _set_context(db, user_id=db_platform_admin["user_id"])
    with pytest.raises(DBAPIError) as exc:
        _insert_audit(
            db,
            clinic_id=None,
            actor_user_id=db_platform_admin["user_id"],
            action="sr02.phase0_1.null_clinic_platform",
        )
    _expect_rls_denial(exc)
    db.rollback()


def test_f11_still_works_after_grant_revocation(
    db: Session, admin_db: Session, db_owner: dict, db_platform_admin: dict
) -> None:
    # F11 remains on the runtime credential for /auth/me. F12 moved to the
    # dedicated platform credential in 0.2 and is covered there.
    _set_context(db, user_id=db_platform_admin["user_id"])
    conftest.establish_trusted_context(db, admin_db, db_platform_admin["user_id"])
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is True

    _set_context(db, user_id=db_owner["user_id"])
    conftest.establish_trusted_context(db, admin_db, db_owner["user_id"])
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False
    db.rollback()


def test_slice_0a_runtime_role_hardening_is_intact(db: Session) -> None:
    row = db.execute(
        text(
            """
            SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls
            FROM pg_catalog.pg_roles
            WHERE rolname = current_user
            """
        )
    ).one()
    assert row.rolsuper is False
    assert row.rolcreaterole is False
    assert row.rolcreatedb is False
    assert row.rolbypassrls is False

    assert db.execute(
        text(
            "SELECT pg_has_role(current_user, 'clinicflow_app', 'MEMBER')"
        )
    ).scalar_one() is True


def test_tenant_application_reads_remain_green(client, owner: dict) -> None:
    patients = client.get(
        f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"]
    )
    assert patients.status_code == 200, patients.text
    assert patients.json()["items"]
