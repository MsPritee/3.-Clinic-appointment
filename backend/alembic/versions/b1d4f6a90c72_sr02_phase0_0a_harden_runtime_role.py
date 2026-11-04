"""sr02_phase0_0a_harden_runtime_role

Revision ID: b1d4f6a90c72
Revises: d9c2e4b17f60
Create Date: 2026-10-31 00:00:00.000000

SR-02 Phase 0, slice 0A (decision brief item 0.4). Removes cluster-level DDL
attributes from the runtime login role. The role keeps LOGIN, CONNECT, TEMP,
its ``clinicflow_app`` membership and all existing table/function grants.

Review record: docs/security/SR02_PHASE0_SLICE_0A.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md (0.4).

Changed attributes
  * NOSUPERUSER      (already false; re-asserted)
  * NOCREATEROLE     (was true)
  * NOCREATEDB       (was true)
  * NOBYPASSRLS      (already false; re-asserted)

Deliberately not touched
  * rolinherit and role memberships (runtime inherits via the membership's
    INHERIT option; changing either would change effective privileges)
  * table/function grants, schema privileges, ownership
  * RLS policies, audit policy, platform/auth roles, auth-session grants,
    guard trigger, SECURITY DEFINER ownership

Downgrade restores only CREATEROLE and CREATEDB. NOSUPERUSER and NOBYPASSRLS
are re-asserted, never granted, because they were false before this migration.

The runtime role is taken from DATABASE_RUNTIME_ROLE (set by alembic/env.py or
the test harness), falling back to the documented disposable role name. The
migration fails loudly if that role does not exist rather than guessing.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

import os
import re
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b1d4f6a90c72"
down_revision: str | None = "d9c2e4b17f60"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULT_RUNTIME_ROLE = "clinicflow_rls_runtime"
_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]{0,62}$")


def _runtime_role() -> str:
    """Return the validated runtime login role, or raise a clear error."""
    role = os.environ.get("DATABASE_RUNTIME_ROLE") or DEFAULT_RUNTIME_ROLE
    if not _ROLE_NAME_RE.match(role):
        raise ValueError(f"Refusing unsafe runtime role name: {role!r}")
    return role


def _assert_role_exists(role: str) -> None:
    exists = op.get_bind().execute(
        sa.text("SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = :role"),
        {"role": role},
    ).scalar()
    if not exists:
        raise RuntimeError(
            f"Runtime role {role!r} does not exist; refusing to guess. "
            "Set DATABASE_RUNTIME_ROLE explicitly."
        )


def upgrade() -> None:
    role = _runtime_role()
    _assert_role_exists(role)
    op.execute(
        f"ALTER ROLE {role} NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS;"
    )

    row = op.get_bind().execute(
        sa.text(
            "SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls "
            "FROM pg_catalog.pg_roles WHERE rolname = :role"
        ),
        {"role": role},
    ).one()
    if any(row):
        raise RuntimeError(f"Runtime role {role!r} is still privileged: {tuple(row)!r}")


def downgrade() -> None:
    role = _runtime_role()
    _assert_role_exists(role)
    # Restore only the two attributes this migration changed. The role was
    # never SUPERUSER or BYPASSRLS, so those stay off.
    op.execute(f"ALTER ROLE {role} NOSUPERUSER CREATEROLE CREATEDB NOBYPASSRLS;")
