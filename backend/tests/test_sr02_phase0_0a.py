"""SR-02 Phase 0, slice 0A: runtime login role hardening (item 0.4).

These tests prove, using the real restricted runtime login, that:

* the role is not SUPERUSER and has no CREATEROLE, CREATEDB or BYPASSRLS;
* it cannot actually create a role or a database;
* its membership in ``clinicflow_app`` and its effective tenant grants are
  unchanged, including the existing login/RLS behaviour.

Review record: docs/security/SR02_PHASE0_SLICE_0A.md.
"""

import uuid

import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from tests import conftest


def _runtime_params(*, database: str | None = None) -> dict:
    url = make_url(conftest.RUNTIME_DATABASE_URL)
    params = {
        "host": url.host or "127.0.0.1",
        "port": url.port or conftest.DISPOSABLE_PORT,
        "user": url.username or "",
        "dbname": database or url.database or "",
    }
    if url.password:
        params["password"] = url.password
    return params


def _admin_autocommit():
    url = make_url(conftest.ADMIN_DATABASE_URL)
    params = {
        "host": url.host or "127.0.0.1",
        "port": url.port or conftest.DISPOSABLE_PORT,
        "user": url.username or "",
        "dbname": "postgres",
    }
    if url.password:
        params["password"] = url.password
    return psycopg.connect(**params, autocommit=True)


def test_runtime_role_attributes_are_hardened(db: Session) -> None:
    row = db.execute(
        text(
            """
            SELECT rolcanlogin, rolsuper, rolcreaterole, rolcreatedb,
                   rolbypassrls, rolinherit
            FROM pg_catalog.pg_roles
            WHERE rolname = current_user
            """
        )
    ).one()
    assert row.rolcanlogin is True, "runtime role must remain a login identity"
    assert row.rolsuper is False
    assert row.rolcreaterole is False, "runtime role must not have CREATEROLE"
    assert row.rolcreatedb is False, "runtime role must not have CREATEDB"
    assert row.rolbypassrls is False
    assert row.rolinherit is False, "rolinherit is out of scope and must be unchanged"


def test_runtime_role_membership_and_effective_grants_unchanged(db: Session) -> None:
    # Membership and inheritance option are deliberately preserved.
    assert db.execute(
        text("SELECT pg_has_role(current_user, 'clinicflow_app', 'MEMBER')")
    ).scalar_one() is True

    # Effective tenant privileges still flow through that membership.
    assert db.execute(
        text("SELECT has_table_privilege(current_user, 'public.patients', 'SELECT')")
    ).scalar_one() is True
    # SR-02 Phase 0.3 moved the password-hash oracle to clinicflow_auth. The
    # runtime credential must no longer be able to execute F1.
    assert db.execute(
        text(
            "SELECT has_function_privilege(current_user, "
            "'app.auth_credential_for_login(text)', 'EXECUTE')"
        )
    ).scalar_one() is False

    # Hardening must not have changed schema/database privileges.
    assert db.execute(
        text("SELECT has_schema_privilege(current_user, 'public', 'CREATE')")
    ).scalar_one() is False
    assert db.execute(
        text("SELECT has_schema_privilege(current_user, 'app', 'CREATE')")
    ).scalar_one() is False
    assert db.execute(
        text("SELECT has_database_privilege(current_user, current_database(), 'CONNECT')")
    ).scalar_one() is True
    assert db.execute(
        text("SELECT has_database_privilege(current_user, current_database(), 'TEMP')")
    ).scalar_one() is True
    assert db.execute(
        text(
            """
            SELECT count(*) FROM pg_class c
            JOIN pg_roles r ON r.oid = c.relowner
            WHERE r.rolname = current_user
            """
        )
    ).scalar_one() == 0


def test_runtime_cannot_create_role() -> None:
    probe = f"sr02_probe_role_{uuid.uuid4().hex[:8]}"
    try:
        with psycopg.connect(**_runtime_params(), autocommit=True) as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f'CREATE ROLE "{probe}"')
    finally:
        with _admin_autocommit() as admin:
            admin.execute(f'DROP ROLE IF EXISTS "{probe}"')


def test_runtime_cannot_create_database() -> None:
    probe = f"sr02_probe_db_{uuid.uuid4().hex[:8]}"
    try:
        with psycopg.connect(**_runtime_params(), autocommit=True) as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(f'CREATE DATABASE "{probe}"')
    finally:
        with _admin_autocommit() as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{probe}" WITH (FORCE)')


def test_normal_login_and_tenant_reads_still_work(client, owner: dict) -> None:
    me = client.get("/api/v1/auth/me", headers=owner["headers"])
    assert me.status_code == 200, me.text
    assert me.json()["user"]["email"] == "owner@sunrise.demo"

    patients = client.get(
        f"{conftest.clinic_base(owner)}/patients", headers=owner["headers"]
    )
    assert patients.status_code == 200, patients.text
    assert patients.json()["items"], "Sunrise owner must still see tenant patients"
