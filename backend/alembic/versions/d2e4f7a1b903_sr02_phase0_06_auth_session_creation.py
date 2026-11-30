"""sr02_phase0_06_auth_session_creation

Revision ID: d2e4f7a1b903
Revises: f7a1c9d2e480
Create Date: 2026-11-02 00:00:00.000000

SR-02 Phase 0, slice 0.6 (decision brief §3.4.7, blockers B4, acceptance tests
N8 / P4 / P5).

Closes the session-injection surface: refresh-token session creation moves from
the clinic runtime credential's direct ``auth_sessions`` DML into a dedicated
``SECURITY DEFINER`` function that is executable by the authentication credential
only.

The approved proposal in the decision brief (``app.auth_create_session(...)``
returning the new session id) was compared against the actual schema and the
existing ``auth_sessions`` shape before implementation. The shipped definition
therefore keeps the approved parameter list and semantics but uses a PL/pgSQL body
(for the fail-closed user/expiry validation) in line with the already-approved
``app.auth_rotate_session`` (F7) style:

* ``p_token_hash`` must be non-null and ``p_expires_at`` must be inside the
  approved bounded window ``(now(), now() + 90 days]`` (the same window F7
  enforces for replacement sessions);
* the row is inserted only for a **nonexistent-user-safe** lookup that requires
  ``users.is_active``;
* no clinic authorization input is accepted and no session ownership change is
  performed;
* the raw refresh token is never stored; only its SHA-256 hash is persisted.

Upgrade:

* create/replace ``app.auth_create_session(uuid, text, timestamptz, text, text)``
  as ``SECURITY DEFINER`` with ``SET search_path = pg_catalog, public``;
* ``OWNER TO clinicflow_definer``;
* ``REVOKE ALL ... FROM PUBLIC``; ``GRANT EXECUTE ... TO clinicflow_auth``;
  ``REVOKE EXECUTE ... FROM clinicflow_app``;
* ``REVOKE INSERT, UPDATE ON public.auth_sessions FROM clinicflow_app`` (the
  runtime credential inherits ``clinicflow_app``, so the effective runtime DML is
  removed as well).

Downgrade:

* revoke the function from ``clinicflow_auth``, drop the function, and re-grant
  ``INSERT, UPDATE ON public.auth_sessions`` to ``clinicflow_app`` so the
  pre-0.6 ORM-based login path works again.

Review record: docs/security/SR02_PHASE0_SLICE_0_6.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §3.4.7 / B4 / acceptance N8.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

import os
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d2e4f7a1b903"
down_revision: str | None = "f7a1c9d2e480"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"
APP_ROLE = "clinicflow_app"
AUTH_ROLE = "clinicflow_auth"
SESSION_FUNCTION = "app.auth_create_session(uuid, text, timestamptz, text, text)"
SESSION_TABLE = "public.auth_sessions"

CREATE_SESSION_FUNCTION = """
CREATE OR REPLACE FUNCTION app.auth_create_session(
    p_user_id uuid,
    p_token_hash text,
    p_expires_at timestamptz,
    p_user_agent text,
    p_ip text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
    v_session_id uuid;
    v_inserted integer;
BEGIN
    IF p_token_hash IS NULL
        OR p_expires_at IS NULL
        OR p_expires_at <= pg_catalog.now()
        OR p_expires_at > pg_catalog.now() + interval '90 days'
    THEN
        RAISE EXCEPTION 'invalid session creation request' USING ERRCODE = '22023';
    END IF;

    INSERT INTO public.auth_sessions (
        id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
    )
    SELECT pg_catalog.gen_random_uuid(), u.id, p_token_hash, p_expires_at,
           NULLIF(pg_catalog.left(p_user_agent, 512), ''),
           NULLIF(pg_catalog.left(p_ip, 64), ''),
           pg_catalog.now()
    FROM public.users u
    WHERE u.id = p_user_id AND u.is_active;

    SELECT count(*) INTO v_inserted
    FROM public.auth_sessions s
    WHERE s.token_hash = p_token_hash;

    IF v_inserted <> 1 THEN
        RAISE EXCEPTION 'no session could be created for the given user';
    END IF;

    SELECT s.id INTO v_session_id
    FROM public.auth_sessions s
    WHERE s.token_hash = p_token_hash;

    RETURN v_session_id;
END;
$$;
"""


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


def _has_table_privilege(bind, role: str, table: str, privilege: str) -> bool:
    return bool(
        bind.execute(
            sa.text("SELECT has_table_privilege(:role, :table, :priv)"),
            {"role": role, "table": table, "priv": privilege},
        ).scalar_one()
    )


def _verify_upgrade() -> None:
    bind = op.get_bind()

    row = bind.execute(
        sa.text(
            """
            SELECT r.rolname AS owner, p.prosecdef, p.proconfig
            FROM pg_catalog.pg_proc p
            JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
            JOIN pg_catalog.pg_roles r ON r.oid = p.proowner
            WHERE n.nspname = 'app' AND p.proname = 'auth_create_session'
            """
        )
    ).one()
    owner, security_definer, proconfig = row
    _check(owner == DEFINER, "app.auth_create_session must be owned by clinicflow_definer")
    _check(security_definer is True, "app.auth_create_session must be SECURITY DEFINER")
    _check(
        proconfig is not None and "search_path=pg_catalog, public" in proconfig,
        "app.auth_create_session must pin search_path",
    )

    _check(
        _has_function_privilege(bind, AUTH_ROLE, SESSION_FUNCTION),
        "clinicflow_auth must be able to execute app.auth_create_session",
    )
    _check(
        not _has_function_privilege(bind, APP_ROLE, SESSION_FUNCTION),
        "clinicflow_app must not execute app.auth_create_session",
    )
    _check(
        not _has_function_privilege(bind, "public", SESSION_FUNCTION),
        "PUBLIC must not execute app.auth_create_session",
    )

    runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE") or "clinicflow_rls_runtime"
    _check(
        not _has_function_privilege(bind, runtime_role, SESSION_FUNCTION),
        f"{runtime_role} must not execute {SESSION_FUNCTION}",
    )

    _check(
        not _has_table_privilege(bind, APP_ROLE, SESSION_TABLE, "INSERT"),
        "clinicflow_app still holds INSERT on auth_sessions",
    )
    _check(
        not _has_table_privilege(bind, APP_ROLE, SESSION_TABLE, "UPDATE"),
        "clinicflow_app still holds UPDATE on auth_sessions",
    )
    _check(
        _has_table_privilege(bind, DEFINER, SESSION_TABLE, "INSERT"),
        "clinicflow_definer lost INSERT on auth_sessions required by F7",
    )
    _check(
        _has_table_privilege(bind, DEFINER, SESSION_TABLE, "UPDATE"),
        "clinicflow_definer lost UPDATE on auth_sessions required by F7",
    )


def _verify_downgrade() -> None:
    bind = op.get_bind()

    remaining = bind.execute(
        sa.text(
            """
            SELECT count(*)
            FROM pg_catalog.pg_proc p
            JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'app' AND p.proname = 'auth_create_session'
            """
        )
    ).scalar_one()
    _check(remaining == 0, "app.auth_create_session must not exist after downgrade")

    _check(
        _has_table_privilege(bind, APP_ROLE, SESSION_TABLE, "INSERT"),
        "clinicflow_app must regain INSERT on auth_sessions after downgrade",
    )
    _check(
        _has_table_privilege(bind, APP_ROLE, SESSION_TABLE, "UPDATE"),
        "clinicflow_app must regain UPDATE on auth_sessions after downgrade",
    )


def upgrade() -> None:
    op.execute(CREATE_SESSION_FUNCTION)

    op.execute(f"ALTER FUNCTION {SESSION_FUNCTION} OWNER TO {DEFINER};")
    op.execute(f"REVOKE ALL ON FUNCTION {SESSION_FUNCTION} FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION {SESSION_FUNCTION} TO {AUTH_ROLE};")
    op.execute(f"REVOKE EXECUTE ON FUNCTION {SESSION_FUNCTION} FROM {APP_ROLE};")

    op.execute(f"REVOKE INSERT, UPDATE ON {SESSION_TABLE} FROM {APP_ROLE};")

    _verify_upgrade()


def downgrade() -> None:
    op.execute(
        "DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='app' AND p.proname='auth_create_session') THEN "
        "REVOKE EXECUTE ON FUNCTION app.auth_create_session(uuid, text, timestamptz, text, text) FROM clinicflow_auth; "
        "END IF; END $$;"
    )
    op.execute(f"DROP FUNCTION IF EXISTS {SESSION_FUNCTION};")
    op.execute(f"GRANT INSERT, UPDATE ON {SESSION_TABLE} TO {APP_ROLE};")

    _verify_downgrade()
