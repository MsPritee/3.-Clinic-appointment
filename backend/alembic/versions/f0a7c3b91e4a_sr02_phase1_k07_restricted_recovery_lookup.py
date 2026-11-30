"""sr02_phase1_k07_restricted_recovery_lookup

Revision ID: f0a7c3b91e4a
Revises: f0a7c3b91e49
Create Date: 2026-11-15 00:00:00.000000

K-07: restricted anonymous account resolution for password recovery.

Problem
  ``/auth/forgot-password`` is anonymous, but ``public.users`` is protected by
  ``users_read_self`` (``id = app.current_user_id() AND app.current_user_id()
  IS NOT NULL``). An unauthenticated caller therefore cannot resolve an account,
  so no reset token is issued and no central outbox row is enqueued. The public
  route historically returned the generic "if an account exists" message, which
  masked the failure while making password recovery unusable.

Design
  ``app.auth_user_for_recovery(text)`` is a narrow ``SECURITY DEFINER`` lookup
  owned by ``clinicflow_definer``:

  * it accepts an email address only and returns only the fields the existing
    recovery workflow needs: ``user_id``, ``email``, ``full_name``,
    ``is_active``. No password hash, token material, profile or account
    metadata is exposed;
  * it normalizes exactly like registration and login
    (``lower(btrim(email))``) and is ``STRICT``, so a NULL argument yields no
    rows and malformed text simply matches nothing (no exception that could
    reveal account state);
  * it is ``STABLE``, uses no dynamic SQL and pins ``search_path`` to
    ``pg_catalog, public``;
  * ``EXECUTE`` is revoked from ``PUBLIC`` and granted only to the dedicated
    ``clinicflow_auth`` credential. ``clinicflow_app`` and
    ``clinicflow_rls_runtime`` are explicitly denied, and ``clinicflow_auth``
    still holds no direct ``users`` privilege. ``users_read_self`` and
    ``users_update_self`` are untouched.

Downgrade drops the function (fail-closed: the runtime never regains anonymous
``users`` visibility).
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f0a7c3b91e4a"
down_revision: str | None = "f0a7c3b91e49"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"
AUTH_ROLE = "clinicflow_auth"
APP_ROLE = "clinicflow_app"
RUNTIME_ROLE = "clinicflow_rls_runtime"
PLATFORM_ROLE = "clinicflow_platform"
AUTH_WORKER_ROLE = "clinicflow_auth_worker"
FUNCTION = "app.auth_user_for_recovery(text)"


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(f"K-07 migration verification failed: {message}")


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_user_for_recovery(p_email text)
        RETURNS TABLE (
            user_id uuid,
            email text,
            full_name text,
            is_active boolean
        )
        LANGUAGE sql
        STABLE
        STRICT
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT u.id, u.email, u.full_name, u.is_active
            FROM public.users u
            WHERE u.email = pg_catalog.lower(pg_catalog.btrim(p_email));
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION {FUNCTION} OWNER TO {DEFINER};")
    op.execute(f"REVOKE ALL ON FUNCTION {FUNCTION} FROM PUBLIC;")
    op.execute(f"REVOKE ALL ON FUNCTION {FUNCTION} FROM {APP_ROLE};")
    op.execute(f"REVOKE ALL ON FUNCTION {FUNCTION} FROM {RUNTIME_ROLE};")
    op.execute(f"GRANT EXECUTE ON FUNCTION {FUNCTION} TO {AUTH_ROLE};")

    bind = op.get_bind()
    catalog = (
        bind.execute(
            sa.text(
                "SELECT p.prosecdef, p.proowner::regrole::text AS owner, p.proconfig, "
                "p.provolatile, p.proisstrict "
                "FROM pg_proc p WHERE p.oid = to_regprocedure(:signature)"
            ),
            {"signature": FUNCTION},
        )
        .mappings()
        .one()
    )
    _check(catalog["prosecdef"] is True, "function is not SECURITY DEFINER")
    _check(catalog["owner"] == DEFINER, "function is not owned by clinicflow_definer")
    _check(
        list(catalog["proconfig"] or []) == ["search_path=pg_catalog, public"],
        "function search_path is not pinned to pg_catalog, public",
    )
    _check(catalog["provolatile"] == "s", "function must be STABLE")
    _check(catalog["proisstrict"] is True, "function must be STRICT (NULL input -> no rows)")

    acl = (
        bind.execute(
            sa.text(
                "SELECT a.grantee::regrole::text AS grantee, a.privilege_type "
                "FROM pg_proc p, aclexplode(p.proacl) a "
                "WHERE p.oid = to_regprocedure(:signature)"
            ),
            {"signature": FUNCTION},
        )
        .mappings()
        .all()
    )
    _check(
        {row["grantee"] for row in acl} == {DEFINER, AUTH_ROLE},
        "function ACL is not limited to the owner and clinicflow_auth",
    )
    _check(
        all(row["privilege_type"] == "EXECUTE" for row in acl),
        "function ACL contains a non-EXECUTE privilege",
    )

    for role, expected in (
        (AUTH_ROLE, True),
        (APP_ROLE, False),
        (RUNTIME_ROLE, False),
        (PLATFORM_ROLE, False),
        (AUTH_WORKER_ROLE, False),
    ):
        _check(
            bind.execute(
                sa.text(
                    "SELECT has_function_privilege(:role, to_regprocedure(:signature), 'EXECUTE')"
                ),
                {"role": role, "signature": FUNCTION},
            ).scalar_one()
            is expected,
            f"unexpected EXECUTE privilege for {role}",
        )

    _check(
        not any(
            bind.execute(
                sa.text("SELECT has_table_privilege(:role, 'public.users', :privilege)"),
                {"role": AUTH_ROLE, "privilege": privilege},
            ).scalar_one()
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")
        ),
        "clinicflow_auth must not hold direct privileges on public.users",
    )
    _check(
        bind.execute(
            sa.text(
                "SELECT count(*) FROM pg_policies "
                "WHERE schemaname = 'public' AND tablename = 'users' "
                "AND policyname IN ('users_read_self', 'users_update_self')"
            )
        ).scalar_one()
        == 2,
        "the users self-access policies must remain in place",
    )


def downgrade() -> None:
    op.execute(f"DROP FUNCTION IF EXISTS {FUNCTION};")
