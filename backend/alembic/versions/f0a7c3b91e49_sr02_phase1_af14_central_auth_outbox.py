"""sr02_phase1_af14_central_auth_outbox

Revision ID: f0a7c3b91e49
Revises: f0a7c3b91e48
Create Date: 2026-11-15 00:00:00.000000

AF-14 follow-up: make the central authentication outbox deliverable without
weakening tenant isolation.

Problem
  Password-reset and email-verification messages are account-scoped, so the
  enqueue path persists them with ``clinic_id = NULL``. The tenant policy
  ``outbox_isolation`` requires a non-null clinic context that equals the row's
  ``clinic_id``, so neither the tenant role nor the tenant worker can see those
  rows. The API insert previously masked the RLS rejection in a savepoint, so
  the request succeeded while no deliverable row existed.

Design
  1. ``app.auth_outbox_enqueue(...)`` is a narrowly scoped ``SECURITY DEFINER``
     function owned by ``clinicflow_definer``. It accepts only the two central
     authentication kinds, always writes ``clinic_id = NULL``, and is callable
     only by ``clinicflow_auth``. The caller still encrypts the body before the
     insert (AF-14), so no plaintext token ever reaches the function or the
     table. ``clinicflow_auth`` gains no table or column privileges, preserving
     its existing least-privilege contract.
  2. ``clinicflow_auth_worker`` is a dedicated LOGIN role with no memberships
     and NOBYPASSRLS. It has ``USAGE`` on schema ``public`` only, ``SELECT`` on
     ``notification_outbox`` and column-scoped ``UPDATE`` on exactly the
     delivery-bookkeeping columns. It receives no ``INSERT``/``DELETE`` and no
     ``app`` schema or function access.
  3. Two role-scoped policies let the central worker see and update only the
     central authentication rows:
       ``clinic_id IS NULL AND kind IN ('password_reset','email_verification')``.
     The tenant ``outbox_isolation`` policy is unchanged, so the tenant worker
     cannot see central rows and the central worker cannot see tenant rows.

The role password is never embedded in this migration. ``upgrade()`` reads
``DATABASE_AUTH_WORKER_PASSWORD`` from the deployment environment when it has to
create the role (and re-applies it when provided). The value is passed through a
transaction-local setting and ``format('%L', ...)`` so it never appears in the
migration text or a statement error.

Downgrade removes the function, policies and grants, and sets the role
``NOLOGIN``; the role object is left inert, mirroring the SR-02 credential
migrations.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

import os
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f0a7c3b91e49"
down_revision: str | None = "f0a7c3b91e48"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "clinicflow_app"
DEFINER = "clinicflow_definer"
AUTH_ROLE = "clinicflow_auth"
WORKER_ROLE = "clinicflow_auth_worker"
PLATFORM_ROLE = "clinicflow_platform"
PASSWORD_ENV = "DATABASE_AUTH_WORKER_PASSWORD"
PASSWORD_GUC = "app.sr02_auth_worker_password"

ENQUEUE_FUNCTION = "app.auth_outbox_enqueue(text, text, text, text, text, timestamptz)"
WORKER_UPDATE_COLUMNS = (
    "status",
    "attempts",
    "last_error",
    "scheduled_at",
    "sent_at",
    "body",
)
CENTRAL_PREDICATE = "clinic_id IS NULL AND kind IN ('password_reset', 'email_verification')"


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
    """Set the worker role password without putting it in a SQL string."""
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
                        'ALTER ROLE {WORKER_ROLE} PASSWORD %L',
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
        {"role": WORKER_ROLE},
    ).one()
    _check(
        tuple(row) == (True, False, False, False, False, False),
        "clinicflow_auth_worker attributes are not the approved least-privilege set",
    )

    memberships = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_catalog.pg_auth_members "
            "WHERE member = CAST(:role AS regrole) "
            "OR roleid = CAST(:role AS regrole)"
        ),
        {"role": WORKER_ROLE},
    ).scalar_one()
    _check(memberships == 0, "clinicflow_auth_worker must not have any role memberships")

    _check(
        bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'public', 'USAGE')"),
                {"role": WORKER_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth_worker is missing USAGE on schema public",
    )
    _check(
        not bool(
            bind.execute(
                sa.text("SELECT has_schema_privilege(:role, 'app', 'USAGE')"),
                {"role": WORKER_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth_worker must not have USAGE on schema app",
    )

    # Table-level grants: exactly SELECT. No INSERT/DELETE/TRUNCATE/REFERENCES.
    table_privileges = {
        privilege
        for (privilege,) in bind.execute(
            sa.text(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = :role AND table_name = 'notification_outbox'"
            ),
            {"role": WORKER_ROLE},
        ).fetchall()
    }
    _check(
        table_privileges == {"SELECT"},
        "clinicflow_auth_worker must hold exactly SELECT on notification_outbox",
    )

    # Column-level grants: exactly the delivery bookkeeping columns, UPDATE only.
    # ``role_column_grants`` expands table-level grants to every column, so the
    # UPDATE filter is what distinguishes the narrow column grant from a broad
    # table-level UPDATE.
    column_privileges = {
        column
        for (column,) in bind.execute(
            sa.text(
                "SELECT column_name FROM information_schema.role_column_grants "
                "WHERE grantee = :role AND table_name = 'notification_outbox' "
                "AND privilege_type = 'UPDATE'"
            ),
            {"role": WORKER_ROLE},
        ).fetchall()
    }
    _check(
        column_privileges == set(WORKER_UPDATE_COLUMNS),
        "clinicflow_auth_worker column grants are not the approved UPDATE set",
    )
    _check(
        not bool(
            bind.execute(
                sa.text(
                    "SELECT has_table_privilege(:role, 'public.notification_outbox', 'UPDATE')"
                ),
                {"role": WORKER_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth_worker must not hold table-level UPDATE",
    )

    policies = {
        name: (cmd, qual, with_check)
        for name, cmd, qual, with_check in bind.execute(
            sa.text(
                "SELECT policyname, cmd, qual, with_check FROM pg_policies "
                "WHERE schemaname = 'public' AND tablename = 'notification_outbox'"
            )
        ).fetchall()
    }
    _check(
        set(policies)
        == {
            "outbox_isolation",
            "auth_worker_outbox_select",
            "auth_worker_outbox_update",
        },
        "notification_outbox policy inventory is not the approved set",
    )
    select_cmd, select_qual, _ = policies["auth_worker_outbox_select"]
    update_cmd, update_qual, update_check = policies["auth_worker_outbox_update"]
    _check(select_cmd == "SELECT", "auth_worker_outbox_select must be SELECT-only")
    _check(update_cmd == "UPDATE", "auth_worker_outbox_update must be UPDATE-only")
    for expression in (select_qual, update_qual, update_check):
        _check(
            "clinic_id IS NULL" in (expression or "")
            and "password_reset" in (expression or "")
            and "email_verification" in (expression or ""),
            "central outbox policy predicate is not the approved least-privilege predicate",
        )

    # The tenant policy must remain unchanged.
    tenant_qual = policies["outbox_isolation"][1] or ""
    _check(
        "current_clinic_id" in tenant_qual and "IS NOT NULL" in tenant_qual,
        "tenant outbox_isolation policy was weakened",
    )

    fn = bind.execute(
        sa.text(
            "SELECT r.rolname, p.prosecdef, p.proconfig "
            "FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "JOIN pg_roles r ON r.oid = p.proowner "
            "WHERE n.nspname = 'app' AND p.proname = 'auth_outbox_enqueue'"
        )
    ).one_or_none()
    _check(fn is not None, "app.auth_outbox_enqueue was not created")
    owner, security_definer, config = fn
    _check(owner == DEFINER, "app.auth_outbox_enqueue must be owned by clinicflow_definer")
    _check(security_definer is True, "app.auth_outbox_enqueue must be SECURITY DEFINER")
    _check(
        config is not None and "search_path=pg_catalog, public" in config,
        "app.auth_outbox_enqueue must pin search_path",
    )
    _check(
        _has_function_privilege(bind, AUTH_ROLE, ENQUEUE_FUNCTION),
        "clinicflow_auth cannot enqueue central authentication messages",
    )
    for denied in (APP_ROLE, PLATFORM_ROLE, WORKER_ROLE, "public"):
        _check(
            not _has_function_privilege(bind, denied, ENQUEUE_FUNCTION),
            f"{denied} must not execute {ENQUEUE_FUNCTION}",
        )


def _verify_downgrade() -> None:
    bind = op.get_bind()
    _check(
        not _role_exists(WORKER_ROLE)
        or not bool(
            bind.execute(
                sa.text("SELECT rolcanlogin FROM pg_catalog.pg_roles WHERE rolname = :role"),
                {"role": WORKER_ROLE},
            ).scalar_one()
        ),
        "clinicflow_auth_worker must be NOLOGIN after downgrade",
    )
    policies = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_policies WHERE schemaname = 'public' "
            "AND tablename = 'notification_outbox'"
        )
    ).scalar_one()
    _check(policies == 1, "central outbox policies were not removed on downgrade")
    function_exists = bind.execute(
        sa.text(
            "SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'app' AND p.proname = 'auth_outbox_enqueue'"
        )
    ).scalar_one()
    _check(function_exists == 0, "app.auth_outbox_enqueue was not dropped on downgrade")


def upgrade() -> None:
    password = (os.environ.get(PASSWORD_ENV) or "").strip()

    if _role_exists(WORKER_ROLE):
        op.execute(
            f"ALTER ROLE {WORKER_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )
    else:
        if not password:
            raise RuntimeError(
                f"{WORKER_ROLE} does not exist and {PASSWORD_ENV} is not set. "
                "Supply the deployment secret before upgrading."
            )
        op.execute(
            f"CREATE ROLE {WORKER_ROLE} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
        )

    if password:
        _set_password(password)

    # ------------------------------------------------------------------
    # Central enqueue surface: encryption stays in the application, this
    # function only validates the kind and the always-null clinic scope.
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_outbox_enqueue(
            p_kind text,
            p_recipient_email text,
            p_subject text,
            p_body text,
            p_dedupe_key text,
            p_scheduled_at timestamptz
        )
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_rows integer;
        BEGIN
            IF p_kind IS NULL
                OR p_kind NOT IN ('password_reset', 'email_verification')
            THEN
                RAISE EXCEPTION 'invalid authentication outbox kind'
                    USING ERRCODE = '22023';
            END IF;

            IF p_recipient_email IS NULL
                OR pg_catalog.btrim(p_recipient_email) = ''
                OR p_subject IS NULL
                OR pg_catalog.btrim(p_subject) = ''
                OR p_body IS NULL
                OR p_body = ''
                OR p_dedupe_key IS NULL
                OR pg_catalog.btrim(p_dedupe_key) = ''
            THEN
                RAISE EXCEPTION 'invalid authentication outbox message'
                    USING ERRCODE = '22023';
            END IF;

            IF p_scheduled_at IS NOT NULL
                AND (
                    p_scheduled_at > pg_catalog.now() + interval '30 days'
                    OR p_scheduled_at < pg_catalog.now() - interval '30 days'
                )
            THEN
                RAISE EXCEPTION 'invalid authentication outbox schedule'
                    USING ERRCODE = '22023';
            END IF;

            INSERT INTO public.notification_outbox (
                id, clinic_id, kind, recipient_email, subject, body,
                scheduled_at, status, attempts, last_error, dedupe_key,
                sent_at, created_at
            )
            VALUES (
                pg_catalog.gen_random_uuid(), NULL, p_kind,
                pg_catalog.btrim(p_recipient_email),
                pg_catalog.btrim(p_subject),
                p_body,
                COALESCE(p_scheduled_at, pg_catalog.now()),
                'pending', 0, NULL,
                p_dedupe_key, NULL, pg_catalog.now()
            )
            ON CONFLICT DO NOTHING;

            GET DIAGNOSTICS v_rows = ROW_COUNT;
            RETURN v_rows > 0;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION {ENQUEUE_FUNCTION} OWNER TO {DEFINER};")
    op.execute(f"REVOKE ALL ON FUNCTION {ENQUEUE_FUNCTION} FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION {ENQUEUE_FUNCTION} TO {AUTH_ROLE};")

    # ------------------------------------------------------------------
    # Dedicated central delivery worker: no INSERT/DELETE, no app access.
    # ------------------------------------------------------------------
    op.execute(f"GRANT USAGE ON SCHEMA public TO {WORKER_ROLE};")
    op.execute(f"GRANT SELECT ON public.notification_outbox TO {WORKER_ROLE};")
    op.execute(
        f"GRANT UPDATE ({', '.join(WORKER_UPDATE_COLUMNS)}) "
        f"ON public.notification_outbox TO {WORKER_ROLE};"
    )

    op.execute("DROP POLICY IF EXISTS auth_worker_outbox_select ON public.notification_outbox;")
    op.execute("DROP POLICY IF EXISTS auth_worker_outbox_update ON public.notification_outbox;")
    op.execute(
        f"""
        CREATE POLICY auth_worker_outbox_select ON public.notification_outbox
            FOR SELECT
            TO {WORKER_ROLE}
            USING ({CENTRAL_PREDICATE});
        """
    )
    op.execute(
        f"""
        CREATE POLICY auth_worker_outbox_update ON public.notification_outbox
            FOR UPDATE
            TO {WORKER_ROLE}
            USING ({CENTRAL_PREDICATE})
            WITH CHECK ({CENTRAL_PREDICATE});
        """
    )

    _verify_upgrade()


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS auth_worker_outbox_update ON public.notification_outbox;")
    op.execute("DROP POLICY IF EXISTS auth_worker_outbox_select ON public.notification_outbox;")
    op.execute(f"REVOKE UPDATE ON public.notification_outbox FROM {WORKER_ROLE};")
    op.execute(f"REVOKE SELECT ON public.notification_outbox FROM {WORKER_ROLE};")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {WORKER_ROLE};")
    op.execute(f"REVOKE ALL ON FUNCTION {ENQUEUE_FUNCTION} FROM PUBLIC;")
    op.execute(f"REVOKE ALL ON FUNCTION {ENQUEUE_FUNCTION} FROM {AUTH_ROLE};")
    op.execute(f"DROP FUNCTION IF EXISTS {ENQUEUE_FUNCTION};")
    op.execute(
        f"ALTER ROLE {WORKER_ROLE} NOLOGIN NOSUPERUSER NOCREATEDB "
        "NOCREATEROLE NOINHERIT NOBYPASSRLS;"
    )

    _verify_downgrade()
