"""sr02_phase0_02_platform_credential

Revision ID: d3a7f1c9b205
Revises: c2e8b47f1a63
Create Date: 2026-11-01 00:00:00.000000

SR-02 Phase 0, slice 0.2 (decision brief item SR-02b). Separates
platform-administration database access from the ordinary clinic runtime
credential:

  1. ``clinicflow_platform`` is a LOGIN role with no privileged attributes and
     no memberships. It receives ``USAGE`` on schema ``app`` and ``EXECUTE`` on
     exactly F12-F15. It receives no table or sequence privileges.
  2. ``EXECUTE`` on F12-F15 is revoked from ``clinicflow_app``. The runtime
     login inherits through that role, so it loses effective execution too.
  3. F11 (``app.is_platform_admin()``) is deliberately left executable by
     ``clinicflow_app``. It is read-only and feeds the ``/auth/me`` UI flag; it
     is not an authorization boundary.

The role password is never embedded in this migration. ``upgrade()`` reads
``DATABASE_PLATFORM_PASSWORD`` from the deployment environment when it has to
create the role (and re-applies it when provided). The value is passed to
PostgreSQL through a transaction-local setting and a ``format('%L', ...)``
call, so it does not appear in the migration text or in statement error
messages.

``downgrade()`` restores F12-F15 to ``clinicflow_app``, removes every grant
from the platform role, and sets the role ``NOLOGIN``. The role object is left
inert rather than dropped, which avoids invalidating live platform sessions and
leaves a clean roll-forward path. Re-running ``upgrade()`` restores LOGIN and
the intended grants.

Review record: docs/security/SR02_PHASE0_SLICE_0_2.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md 3.4.3.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

import os
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d3a7f1c9b205"
down_revision: str | None = "c2e8b47f1a63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "clinicflow_app"
PLATFORM_ROLE = "clinicflow_platform"
PASSWORD_ENV = "DATABASE_PLATFORM_PASSWORD"
PASSWORD_GUC = "app.sr02_platform_password"

# F12-F15 only. F11 stays on the runtime credential.
PLATFORM_FUNCTIONS = (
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
    """Set the platform role password without putting it in a SQL string.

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
                        'ALTER ROLE {PLATFORM_ROLE} PASSWORD %L',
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


def _verify_upgrade() -> None:
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            "SELECT rolcanlogin, rolsuper, rolinherit, rolcreaterole, "
            "rolcreatedb, rolbypassrls FROM pg_catalog.pg_roles "
            "WHERE rolname = :role"
        ),
        {"role": PLATFORM_ROLE},
    ).one()
    _check(
        tuple(row) == (True, False, False, False, False, False),
        "clinicflow_platform attributes are not the approved least-privilege set",
    )

    memberships = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_catalog.pg_auth_members "
            "WHERE member = CAST(:role AS regrole) "
            "OR roleid = CAST(:role AS regrole)"
        ),
        {"role": PLATFORM_ROLE},
    ).scalar_one()
    _check(memberships == 0, "clinicflow_platform must not have any role memberships")
    _check(
        not bind.execute(
            sa.text("SELECT pg_has_role(:role, :app, 'MEMBER')"),
            {"role": PLATFORM_ROLE, "app": APP_ROLE},
        ).scalar_one(),
        "clinicflow_platform must not be a member of clinicflow_app",
    )

    _check(
        bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": PLATFORM_ROLE},
            ).scalar_one()
        ),
        "clinicflow_platform is missing USAGE on schema app",
    )
    _check(
        not bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'CREATE')"),
                {"role": PLATFORM_ROLE},
            ).scalar_one()
        ),
        "clinicflow_platform must not have CREATE on schema app",
    )

    for signature in PLATFORM_FUNCTIONS:
        _check(
            bool(
                bind.execute(
                    sa.text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                    {"role": PLATFORM_ROLE, "fn": signature},
                ).scalar_one()
            ),
            f"clinicflow_platform cannot execute {signature}",
        )
        _check(
            not bool(
                bind.execute(
                    sa.text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                    {"role": APP_ROLE, "fn": signature},
                ).scalar_one()
            ),
            f"clinicflow_app still can execute {signature}",
        )

    _check(
        not bool(
            bind.execute(
                sa.text(
                    "SELECT has_function_privilege(:role, "
                    "'app.is_platform_admin()', 'EXECUTE')"
                ),
                {"role": PLATFORM_ROLE},
            ).scalar_one()
        ),
        "clinicflow_platform must not execute F11",
    )
    _check(
        bool(
            bind.execute(
                sa.text(
                    "SELECT has_function_privilege(:role, "
                    "'app.is_platform_admin()', 'EXECUTE')"
                ),
                {"role": APP_ROLE},
            ).scalar_one()
        ),
        "clinicflow_app must keep F11 for /auth/me",
    )

    runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE")
    if runtime_role:
        _check(
            _role_exists(runtime_role),
            f"runtime role {runtime_role!r} does not exist",
        )
        for signature in PLATFORM_FUNCTIONS:
            _check(
                not bool(
                    bind.execute(
                        sa.text(
                            "SELECT has_function_privilege(:role, :fn, 'EXECUTE')"
                        ),
                        {"role": runtime_role, "fn": signature},
                    ).scalar_one()
                ),
                f"runtime role {runtime_role!r} still can execute {signature}",
            )

    table_grants = bind.execute(
        sa.text(
            "SELECT count(*) FROM information_schema.role_table_grants "
            "WHERE grantee = :role"
        ),
        {"role": PLATFORM_ROLE},
    ).scalar_one()
    _check(table_grants == 0, "clinicflow_platform must not have table privileges")


def _verify_downgrade() -> None:
    bind = op.get_bind()
    for signature in PLATFORM_FUNCTIONS:
        _check(
            bool(
                bind.execute(
                    sa.text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                    {"role": APP_ROLE, "fn": signature},
                ).scalar_one()
            ),
            f"clinicflow_app did not regain {signature} on downgrade",
        )
        _check(
            not bool(
                bind.execute(
                    sa.text("SELECT has_function_privilege(:role, :fn, 'EXECUTE')"),
                    {"role": PLATFORM_ROLE, "fn": signature},
                ).scalar_one()
            ),
            f"clinicflow_platform retained {signature} on downgrade",
        )
    _check(
        not bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": PLATFORM_ROLE},
            ).scalar_one()
        ),
        "clinicflow_platform retained USAGE on schema app on downgrade",
    )
    can_login = bind.execute(
        sa.text("SELECT rolcanlogin FROM pg_catalog.pg_roles WHERE rolname = :role"),
        {"role": PLATFORM_ROLE},
    ).scalar_one()
    _check(can_login is False, "clinicflow_platform must be NOLOGIN after downgrade")


def upgrade() -> None:
    password = (os.environ.get(PASSWORD_ENV) or "").strip()

    if _role_exists(PLATFORM_ROLE):
        op.execute(
            f"ALTER ROLE {PLATFORM_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )
    else:
        if not password:
            raise RuntimeError(
                f"{PLATFORM_ROLE} does not exist and {PASSWORD_ENV} is not set. "
                "Supply the deployment secret before upgrading."
            )
        op.execute(
            f"CREATE ROLE {PLATFORM_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )

    if password:
        _set_password(password)

    op.execute(f"GRANT USAGE ON SCHEMA app TO {PLATFORM_ROLE};")

    for signature in PLATFORM_FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC;")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {PLATFORM_ROLE};")
        op.execute(f"REVOKE EXECUTE ON FUNCTION {signature} FROM {APP_ROLE};")

    _verify_upgrade()


def downgrade() -> None:
    for signature in PLATFORM_FUNCTIONS:
        op.execute(f"REVOKE EXECUTE ON FUNCTION {signature} FROM {PLATFORM_ROLE};")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {APP_ROLE};")

    op.execute(f"REVOKE USAGE ON SCHEMA app FROM {PLATFORM_ROLE};")
    op.execute(
        f"ALTER ROLE {PLATFORM_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB "
        "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
    )

    _verify_downgrade()
