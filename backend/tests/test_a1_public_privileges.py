"""A1.1 — dedicated zero-grant public database principal.

These tests verify the *database* privilege boundary only. Public HTTP routes are
still on the runtime credential until A1.2 is separately authorised; no claim is
made here about route integration. All checks run against the disposable DB.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DatabaseError

from tests.conftest import PUBLIC_DATABASE_URL

_TENANT_TABLES = (
    "public.appointments",
    "public.patients",
    "public.invoices",
    "public.payments",
    "public.refunds",
    "public.audit_logs",
    "public.notification_outbox",
    "public.notifications",
    "public.clinics",
    "public.clinic_settings",
    "public.doctors",
    "public.services",
    "public.clinic_memberships",
    "public.users",
    "public.auth_sessions",
    "public.auth_tokens",
    "public.idempotency_keys",
    "public.queue_entries",
    "app_private.request_context",
)

_DENIED_FUNCTIONS = (
    "app.begin_public_context(uuid, text)",
    "app.trusted_context_kind()",
    "app.begin_request_context(uuid, text, text)",
    "app.auth_credential_for_login(text)",
    "app.assert_platform_admin()",
    "app.auth_issue_token(uuid, text, text, timestamptz)",
    "app.auth_outbox_enqueue(text, text, text, text, text, timestamptz)",
)

_ALLOWED_FUNCTIONS = (
    "app.public_clinic_profile(text)",
    "app.public_clinic_directory()",
    "app.begin_public_session(text, text)",
)


@pytest.fixture(scope="module")
def public_engine():
    engine = create_engine(
        PUBLIC_DATABASE_URL, pool_pre_ping=True, future=True, hide_parameters=True
    )
    yield engine
    engine.dispose()


@pytest.fixture()
def public_conn(public_engine):
    with public_engine.connect() as connection:
        yield connection


def test_public_role_is_least_privilege(admin_db) -> None:
    row = admin_db.execute(
        text(
            "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, "
            "rolinherit, rolbypassrls FROM pg_catalog.pg_roles WHERE rolname = 'clinicflow_public'"
        )
    ).one()
    assert row[0] is True  # dedicated login identity for the public DSN
    assert row[1:3] == (False, False)
    assert row[3] is False  # NOCREATEROLE
    assert row[4] is False  # NOINHERIT
    assert row[5] is False  # NOBYPASSRLS
    memberships = admin_db.execute(
        text(
            "SELECT count(*) FROM pg_catalog.pg_auth_members "
            "WHERE member = (SELECT oid FROM pg_catalog.pg_roles "
            "WHERE rolname = 'clinicflow_public')"
        )
    ).scalar_one()
    assert memberships == 0, "public role must have no membership in any other role"


def test_public_role_has_no_direct_table_privileges(admin_db) -> None:
    for table in _TENANT_TABLES:
        for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
            value = admin_db.execute(
                text("SELECT has_table_privilege('clinicflow_public', :t, :p)"),
                {"t": table, "p": privilege},
            ).scalar_one()
            assert value is False, f"public role must not have {privilege} on {table}"


def test_public_cannot_read_tenant_tables(public_conn) -> None:
    with pytest.raises(DatabaseError) as exc:
        public_conn.execute(text("SELECT count(*) FROM public.appointments"))
    assert "permission denied" in str(exc.value).lower()


def test_public_cannot_set_role_into_privileged_roles(public_engine) -> None:
    for role in ("clinicflow_app", "clinicflow_definer", "clinicflow_rls_runtime"):
        with public_engine.connect() as connection:
            with pytest.raises(DatabaseError) as exc:
                connection.execute(text(f"SET ROLE {role}"))
            assert "permission denied" in str(exc.value).lower()


def test_public_function_execute_allowlist(admin_db) -> None:
    for signature in _ALLOWED_FUNCTIONS:
        value = admin_db.execute(
            text("SELECT has_function_privilege('clinicflow_public', :fn, 'EXECUTE')"),
            {"fn": signature},
        ).scalar_one()
        assert value is True, f"public role must EXECUTE {signature}"
    for signature in _DENIED_FUNCTIONS:
        value = admin_db.execute(
            text("SELECT has_function_privilege('clinicflow_public', :fn, 'EXECUTE')"),
            {"fn": signature},
        ).scalar_one()
        assert value is False, f"public role must not EXECUTE {signature}"


def test_legacy_public_grants_removed_from_builtin_public(admin_db) -> None:
    for signature in (
        "app.begin_public_context(uuid, text)",
        "app.trusted_context_kind()",
    ):
        value = admin_db.execute(
            text("SELECT has_function_privilege('public', :fn, 'EXECUTE')"), {"fn": signature}
        ).scalar_one()
        assert value is False, f"built-in PUBLIC must not EXECUTE {signature}"


def test_public_profile_functions_are_callable(public_conn) -> None:
    row = public_conn.execute(
        text("SELECT name, slug FROM app.public_clinic_profile('sunrise')")
    ).mappings().first()
    assert row is not None and row["slug"] == "sunrise"
    rows = public_conn.execute(text("SELECT * FROM app.public_clinic_directory()")).mappings().all()
    assert any(item["slug"] == "sunrise" for item in rows)


def test_public_session_wrapper_resolves_clinic_and_writes_ledger(admin_db, public_conn) -> None:
    nonce = uuid.uuid4().hex
    clinic_id = public_conn.execute(
        text("SELECT app.begin_public_session('sunrise', :nonce)"), {"nonce": nonce}
    ).scalar_one()
    public_conn.commit()  # the ledger write must be committed before admin reads it
    expected = admin_db.execute(
        text("SELECT id FROM public.clinics WHERE slug = 'sunrise'")
    ).scalar_one()
    assert clinic_id == expected

    ledger = admin_db.execute(
        text(
            "SELECT kind, clinic_id FROM app_private.request_context "
            "WHERE nonce = :nonce"
        ),
        {"nonce": nonce},
    ).mappings().one()
    assert ledger["kind"] == "public"
    assert ledger["clinic_id"] == expected


def test_public_session_wrapper_rejects_invalid_inputs(public_engine) -> None:
    with public_engine.connect() as connection:
        with pytest.raises(DatabaseError) as exc:
            connection.execute(
                text("SELECT app.begin_public_session('does-not-exist', :nonce)"),
                {"nonce": uuid.uuid4().hex},
            )
        assert "invalid clinic" in str(exc.value).lower()

    with public_engine.connect() as connection:
        with pytest.raises(DatabaseError) as exc:
            connection.execute(text("SELECT app.begin_public_session('sunrise', 'short')"))
        assert "malformed nonce" in str(exc.value).lower()


def test_public_context_wrapper_is_secure_definer_with_pinned_path(admin_db) -> None:
    row = admin_db.execute(
        text(
            "SELECT r.rolname, p.prosecdef, p.proconfig FROM pg_catalog.pg_proc p "
            "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
            "JOIN pg_catalog.pg_roles r ON r.oid = p.proowner "
            "WHERE n.nspname = 'app' AND p.proname = 'begin_public_session'"
        )
    ).one()
    assert row[0] == "clinicflow_definer"
    assert row[1] is True
    assert row[2] is not None and "search_path=pg_catalog, public" in str(row[2])
