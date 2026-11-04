"""sr02_phase0_03_auth_credential

Revision ID: e4b7c1d9a206
Revises: d3a7f1c9b205
Create Date: 2026-11-02 00:00:00.000000

SR-02 Phase 0, slice 0.3 (decision brief item SR-02b/B1/B2, §3.4.4). Separates
the password-hash oracle (F1) from the ordinary clinic runtime credential:

  1. ``clinicflow_auth`` is a LOGIN role with no privileged attributes and no
     memberships. It receives ``USAGE`` on schema ``app`` and ``EXECUTE`` on
     exactly ``app.auth_credential_for_login(text)`` (F1). It receives no table
     or sequence privileges.
  2. ``EXECUTE`` on F1 is revoked from ``clinicflow_app``. The runtime login
     inherits through that role, so it loses effective execution too.
  3. F2 (``auth_record_login``), F7 (``auth_rotate_session``) and F8
     (``auth_revoke_session``) deliberately stay on the runtime credential:
     they contain no password hashes and the rest of the login lifecycle
     (session creation, membership/clinic loading, response construction)
     requires the tenant policies. Moving them would require broad table
     grants or policy changes outside this slice.

This is the "F1-only auth split" recommended by the decision brief. It closes
the hash oracle without widening the authentication role's data access.

The role password is never embedded in this migration. ``upgrade()`` reads
``DATABASE_AUTH_PASSWORD`` from the deployment environment when it has to
create the role (and re-applies it when provided). The value is passed to
PostgreSQL through a transaction-local setting and a ``format('%L', ...)``
call, so it does not appear in the migration text or in statement error
messages.

``downgrade()`` restores F1 to ``clinicflow_app``, removes the schema grant
from the auth role, and sets the role ``NOLOGIN``. The role object is left
inert rather than dropped, which avoids invalidating live auth sessions and
leaves a clean roll-forward path.

Review record: docs/security/SR02_PHASE0_SLICE_0_3.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §3.4.4.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

import os
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e4b7c1d9a206"
down_revision: str | None = "d3a7f1c9b205"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "clinicflow_app"
AUTH_ROLE = "clinicflow_auth"
PASSWORD_ENV = "DATABASE_AUTH_PASSWORD"
PASSWORD_GUC = "app.sr02_auth_password"

CREDENTIAL_FUNCTION = "app.auth_credential_for_login(text)"

# Privileged Stage 4a functions that must NOT be executable by clinicflow_auth.
# F1 is the only one moved to the auth credential.
OTHER_PRIVILEGED_FUNCTIONS = (
    "app.auth_record_login(uuid)",
    "app.auth_rotate_session(text, text, timestamptz, text, text)",
    "app.auth_revoke_session(text)",
    "app.public_active_clinic_by_slug(text)",
    "app.public_clinic_directory()",
    "app.public_clinic_profile(text)",
    "app.is_platform_admin()",
    "app.assert_platform_admin()",
    "app.platform_clinic_overview(timestamptz)",
    "app.platform_stats(timestamptz)",
    "app.platform_set_clinic_status(uuid, text, text)",
)


def _role_exists(role: str) -> bool:
    return bool(
        op.get_bind()
        .execute(
            sa.text("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = :role"),
            {"role": role},
        )
        .scalar()
    )


def _set_password(password: str) -> None:
    """Set the auth role password without putting it in a SQL string.

    ``ALTER ROLE ... PASSWORD`` is a utility statement and does not accept bind
    parameters. The value is therefore placed in a transaction-local custom
    setting via a normal bind parameter, then quoted server-side by
    ``format('%L', ...)``. Neither the migration text nor a failing statement
    contains the secret.
    """
    bind = op.get_bind()
    bind.execute(
        sa.text("SELECT set_config(:name, :value, true)"),
        {"name": PASSWORD_GUC, "value": password},
    )
    try:
        op.execute(
            f"""
            DO $$
            DECLARE
                v_password text := current_setting('{PASSWORD_GUC}');
            BEGIN
                IF v_password IS NOT NULL AND v_password <> '' THEN
                    EXECUTE format(
                        'ALTER ROLE {AUTH_ROLE} PASSWORD %L',
                        v_password
                    );
                END IF;
            END
            $$;
            """
        )
    finally:
        bind.execute(
            sa.text("SELECT set_config(:name, '', true)"),
            {"name": PASSWORD_GUC},
        )


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _has_function_privilege(bind, role: str, signature: str) -> bool:
    return bool(
        bind.execute(
            sa.text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
            {"role": role, "fn": signature},
        ).scalar_one()
    )


def _verify_upgrade() -> None:
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            "SELECT rolcanlogin, rolsuper, rolinherit, rolcreaterole, "
            "rolcreatedb, rolbypassrls FROM pg_catalog.pg_roles "
            "WHERE rolname = :role"
        ),
        {"role": AUTH_ROLE},
    ).one()
    _check(
        tuple(row) == (True, False, False, False, False, False),
        "clinicflow_auth attributes are not the approved least-privilege set",
    )

    memberships = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_catalog.pg_auth_members "
            "WHERE member = CAST(:role AS regrole) "
            "OR roleid = CAST(:role AS regrole)"
        ),
        {"role": AUTH_ROLE},
    ).scalar_one()
    _check(memberships == 0, "clinicflow_auth must not have any role memberships")
    _check(
        not bind.execute(
            sa.text("SELECT pg_has_role(:role, :app, 'MEMBER')"),
            {"role": AUTH_ROLE, "app": APP_ROLE},
        ).scalar_one(),
        "clinicflow_auth must not be a member of clinicflow_app",
    )

    _check(
        bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": AUTH_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth is missing USAGE on schema app",
    )
    _check(
        not bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'CREATE')"),
                {"role": AUTH_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth must not have CREATE on schema app",
    )

    _check(
        _has_function_privilege(bind, AUTH_ROLE, CREDENTIAL_FUNCTION),
        f"clinicflow_auth cannot execute {CREDENTIAL_FUNCTION}",
    )
    _check(
        not _has_function_privilege(bind, APP_ROLE, CREDENTIAL_FUNCTION),
        f"clinicflow_app still can execute {CREDENTIAL_FUNCTION}",
    )
    _check(
        not bool(
            bind.execute(
                sa.text(
                    "SELECT has_function_privilege('public', :fn, 'EXECUTE')"
                ),
                {"fn": CREDENTIAL_FUNCTION},
            ).scalar_one()
        ),
        f"PUBLIC must not execute {CREDENTIAL_FUNCTION}",
    )

    for signature in OTHER_PRIVILEGED_FUNCTIONS:
        _check(
            not _has_function_privilege(bind, AUTH_ROLE, signature),
            f"clinicflow_auth must not execute {signature}",
        )

    # The rest of the login lifecycle stays on the runtime credential. F2, F7
    # and F8 must remain executable there.
    for signature in (
        "app.auth_record_login(uuid)",
        "app.auth_rotate_session(text, text, timestamptz, text, text)",
        "app.auth_revoke_session(text)",
    ):
        _check(
            _has_function_privilege(bind, APP_ROLE, signature),
            f"clinicflow_app lost {signature}",
        )

    runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE")
    if runtime_role:
        _check(
            _role_exists(runtime_role),
            f"runtime role {runtime_role!r} does not exist",
        )
        _check(
            not _has_function_privilege(bind, runtime_role, CREDENTIAL_FUNCTION),
            f"runtime role {runtime_role!r} still can execute {CREDENTIAL_FUNCTION}",
        )

    table_grants = bind.execute(
        sa.text(
            "SELECT count(*) FROM information_schema.role_table_grants "
            "WHERE grantee = :role"
        ),
        {"role": AUTH_ROLE},
    ).scalar_one()
    _check(table_grants == 0, "clinicflow_auth must not have table privileges")

    column_grants = bind.execute(
        sa.text(
            "SELECT count(*) FROM information_schema.role_column_grants "
            "WHERE grantee = :role"
        ),
        {"role": AUTH_ROLE},
    ).scalar_one()
    _check(column_grants == 0, "clinicflow_auth must not have column privileges")


def _verify_downgrade() -> None:
    bind = op.get_bind()
    _check(
        _has_function_privilege(bind, APP_ROLE, CREDENTIAL_FUNCTION),
        f"clinicflow_app did not regain {CREDENTIAL_FUNCTION} on downgrade",
    )
    _check(
        not _has_function_privilege(bind, AUTH_ROLE, CREDENTIAL_FUNCTION),
        f"clinicflow_auth retained {CREDENTIAL_FUNCTION} on downgrade",
    )
    _check(
        not bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": AUTH_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth retained USAGE on schema app on downgrade",
    )
    can_login = bind.execute(
        sa.text("SELECT rolcanlogin FROM pg_catalog.pg_roles WHERE rolname = :role"),
        {"role": AUTH_ROLE},
    ).scalar_one()
    _check(can_login is False, "clinicflow_auth must be NOLOGIN after downgrade")


def upgrade() -> None:
    password = (os.environ.get(PASSWORD_ENV) or "").strip()

    if _role_exists(AUTH_ROLE):
        op.execute(
            f"ALTER ROLE {AUTH_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )
    else:
        if not password:
            raise RuntimeError(
                f"{AUTH_ROLE} does not exist and {PASSWORD_ENV} is not set. "
                "Supply the deployment secret before upgrading."
            )
        op.execute(
            f"CREATE ROLE {AUTH_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )

    if password:
        _set_password(password)

    op.execute(f"GRANT USAGE ON SCHEMA app TO {AUTH_ROLE};")
    op.execute(f"REVOKE ALL ON FUNCTION {CREDENTIAL_FUNCTION} FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION {CREDENTIAL_FUNCTION} TO {AUTH_ROLE};")
    op.execute(f"REVOKE EXECUTE ON FUNCTION {CREDENTIAL_FUNCTION} FROM {APP_ROLE};")

    _verify_upgrade()


def downgrade() -> None:
    op.execute(f"REVOKE EXECUTE ON FUNCTION {CREDENTIAL_FUNCTION} FROM {AUTH_ROLE};")
    op.execute(f"GRANT EXECUTE ON FUNCTION {CREDENTIAL_FUNCTION} TO {APP_ROLE};")
    op.execute(f"REVOKE USAGE ON SCHEMA app FROM {AUTH_ROLE};")
    op.execute(
        f"ALTER ROLE {AUTH_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB "
        "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
    )

    _verify_downgrade()
