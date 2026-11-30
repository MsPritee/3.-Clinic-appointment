"""sr02_phase1_stage4a_definer_contract_remediation

Revision ID: f0a7c3b91e4b
Revises: f0a7c3b91e4a
Create Date: 2026-11-15 00:00:00.000000

Remediation of the three ``TestStage4aDefinerContract`` failures caused by the
N7I/F25 migrations:

* ``clinicflow_definer`` ended up OWNING ``app_private.auth_session_context``
  and ``app_private.request_context`` (the N7I migrations ran
  ``ALTER TABLE ... OWNER TO clinicflow_definer``). Ownership grants implicit
  full privileges and violates the contract that the definer owns no tables.
* Several SECURITY DEFINER functions kept ``app_private`` in their
  ``search_path`` (``auth_create_session``, ``auth_rotate_session``,
  ``auth_revoke_session``, ``begin_request_context``, ``begin_public_context``,
  ``trusted_user_id``, ``trusted_clinic_id``, ``trusted_context_kind``,
  ``end_request_context``, ``auth_consume_reset_token``,
  ``auth_revoke_all_sessions``). All ``app_private`` references inside those
  bodies are already schema-qualified, so the extra path entry is unnecessary
  and weakens name resolution.
* The ``TestStage4aDefinerContract.test_function_acl_is_minimal`` classification
  of ``auth_record_login`` / ``auth_rotate_session`` / ``auth_revoke_session``
  as ``clinicflow_app``-executable is stale: N7I/F25 made them auth-only
  (executable only by ``clinicflow_auth``), which is the approved contract.

Fix
  1. Transfer ownership of the two ``app_private`` tables to the migration
     principal (``CURRENT_USER``) and grant the definer only the explicit
     DML privileges it needs (SELECT/INSERT/UPDATE/DELETE). The definer keeps
     no ownership and no DDL/TRUNCATE/REFERENCES/TRIGGER privileges.
  2. Pin the ``search_path`` of every affected SECURITY DEFINER function to
     ``pg_catalog, public`` (all ``app_private`` references are schema
     qualified, so this is safe).
  3. The test classification is realigned to mark those three functions as
     ``auth_only`` (see the test change); this reflects the already-approved
     N7I/F25 contract rather than weakening it.

Downgrade is intentionally a no-op (fail-closed): never restore table
ownership or the broader search path.
"""

# ruff: noqa: E501

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f0a7c3b91e4b"
down_revision: str | None = "f0a7c3b91e4a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"

TABLES = ("app_private.auth_session_context", "app_private.request_context")

SEARCH_PATH_FUNCTIONS = (
    "app.auth_create_session(uuid, text, text, text, timestamptz, text, text)",
    "app.auth_rotate_session(text, text, text, timestamptz, text, text)",
    "app.auth_revoke_session(text)",
    "app.begin_request_context(uuid, text, text)",
    "app.begin_public_context(uuid, text)",
    "app.trusted_user_id()",
    "app.trusted_clinic_id()",
    "app.trusted_context_kind()",
    "app.end_request_context()",
    "app.auth_consume_reset_token(text, text)",
    "app.auth_revoke_all_sessions(uuid)",
)


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"Stage 4a remediation verification failed: {message}")


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} OWNER TO CURRENT_USER;")
    for table in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {DEFINER};")

    for function in SEARCH_PATH_FUNCTIONS:
        op.execute(f"ALTER FUNCTION {function} SET search_path = pg_catalog, public;")

    bind = op.get_bind()

    # Definer must no longer own any application tables (indexes/toast follow).
    owned = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_class c "
            "JOIN pg_roles r ON r.oid = c.relowner "
            "WHERE r.rolname = :role AND c.relkind IN ('r', 'p', 'v', 'm', 'f')"
        ),
        {"role": DEFINER},
    ).scalar_one()
    _check(owned == 0, "clinicflow_definer still owns application tables")

    # Definer memberships must remain empty.
    memberships = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_auth_members "
            "WHERE roleid = CAST(:role AS regrole) OR member = CAST(:role AS regrole)"
        ),
        {"role": DEFINER},
    ).scalar_one()
    _check(memberships == 0, "clinicflow_definer has role memberships")

    # All affected functions must now pin search_path to pg_catalog, public.
    for function in SEARCH_PATH_FUNCTIONS:
        config = bind.execute(
            sa.text("SELECT proconfig FROM pg_proc WHERE oid = to_regprocedure(:signature)"),
            {"signature": function},
        ).scalar_one()
        _check(
            list(config or []) == ["search_path=pg_catalog, public"],
            f"{function} search_path is not pinned to pg_catalog, public",
        )

    # Definer keeps only the narrow DML grants on the two tables.
    for table in TABLES:
        short = table.split(".", 1)[1]
        grants = {
            row[0]
            for row in bind.execute(
                sa.text(
                    "SELECT privilege_type FROM information_schema.role_table_grants "
                    "WHERE grantee = :role AND table_schema = 'app_private' "
                    "AND table_name = :table"
                ),
                {"role": DEFINER, "table": short},
            ).fetchall()
        }
        _check(
            grants == {"SELECT", "INSERT", "UPDATE", "DELETE"},
            f"unexpected grants on {table}: {grants}",
        )


def downgrade() -> None:
    # Fail-closed: never restore table ownership or the broader search path.
    pass
