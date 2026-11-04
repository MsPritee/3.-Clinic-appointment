"""sr02_phase0_05_guard_principal_gate

Revision ID: f7a1c9d2e480
Revises: e4b7c1d9a206
Create Date: 2026-11-02 00:00:00.000000

SR-02 Phase 0, slice 0.5 (decision brief §3.4.6). Removes the caller-settable
custom GUC ``app.allow_user_security_update`` as an independent authorization
proof for the protected columns on ``public.users``.

Before this revision the guard trigger accepted a bare
``app.allow_user_security_update='on'`` from any caller with table UPDATE
privilege. A runtime connection can set custom GUCs, so that value was never an
authorization boundary. The interim gate in the decision brief keeps the flag
but requires the database login identity to be the dedicated authentication
role as well::

    current_setting('app.allow_user_security_update', true) = 'on'
    AND session_user = 'clinicflow_auth'

``session_user`` is the login role and does not change inside a SECURITY DEFINER
function, so a runtime caller cannot satisfy the gate by setting the GUC. The
gate is still authenticated by the connection credential, not by caller input.

The two other branches are deliberately unchanged:

* ``current_user = 'clinicflow_definer'`` keeps the reviewed definer surface
  (F2 ``auth_record_login`` writes only ``last_login_at``; ``password_hash`` and
  ``is_verified`` are the other allowed definer columns) while still rejecting
  identity/activation changes.
* superuser/BYPASSRLS keeps migration, seed and administrative maintenance
  working.

This is the approved interim state. Phase 1 replaces the flag with a
database-verified context proof. The auth login role currently has no UPDATE
privilege on ``public.users``, so the gated branch is additionally unreachable
without a future, reviewed grant.

``downgrade()`` restores the exact pre-0.5 function body from
``d9c2e4b17f60``; it intentionally re-opens the caller-flag bypass and is a
security event.

Review record: docs/security/SR02_PHASE0_SLICE_0_5.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §3.4.6 / test N9.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f7a1c9d2e480"
down_revision: str | None = "e4b7c1d9a206"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AUTH_ROLE = "clinicflow_auth"
GUARD_FUNCTION = "app.guard_user_security_columns()"

# The pre-0.5 body from d9c2e4b17f60. Used by downgrade only.
OLD_BODY = """
        BEGIN
            IF current_user = 'clinicflow_definer' THEN
                IF NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.email IS DISTINCT FROM OLD.email
                    OR NEW.is_active IS DISTINCT FROM OLD.is_active
                THEN
                    RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                        USING ERRCODE = '42501',
                              HINT = 'Use a reviewed authentication/administration flow.';
                END IF;
                RETURN NEW;
            END IF;

            IF (
                SELECT r.rolsuper OR r.rolbypassrls
                FROM pg_catalog.pg_roles r
                WHERE r.rolname = current_user
            ) THEN
                RETURN NEW;
            END IF;

            IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on' THEN
                RETURN NEW;
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.email IS DISTINCT FROM OLD.email
                OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
                OR NEW.is_active IS DISTINCT FROM OLD.is_active
                OR NEW.is_verified IS DISTINCT FROM OLD.is_verified
                OR NEW.last_login_at IS DISTINCT FROM OLD.last_login_at
            THEN
                RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                    USING ERRCODE = '42501',
                          HINT = 'Use a reviewed authentication/administration flow.';
            END IF;

            RETURN NEW;
        END;
"""

# The 0.5 interim body: the flag is only honoured for the auth login role.
NEW_BODY = f"""
        BEGIN
            IF current_user = 'clinicflow_definer' THEN
                IF NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.email IS DISTINCT FROM OLD.email
                    OR NEW.is_active IS DISTINCT FROM OLD.is_active
                THEN
                    RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                        USING ERRCODE = '42501',
                              HINT = 'Use a reviewed authentication/administration flow.';
                END IF;
                RETURN NEW;
            END IF;

            IF (
                SELECT r.rolsuper OR r.rolbypassrls
                FROM pg_catalog.pg_roles r
                WHERE r.rolname = current_user
            ) THEN
                RETURN NEW;
            END IF;

            IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on'
               AND session_user = '{AUTH_ROLE}' THEN
                RETURN NEW;
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.email IS DISTINCT FROM OLD.email
                OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
                OR NEW.is_active IS DISTINCT FROM OLD.is_active
                OR NEW.is_verified IS DISTINCT FROM OLD.is_verified
                OR NEW.last_login_at IS DISTINCT FROM OLD.last_login_at
            THEN
                RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                    USING ERRCODE = '42501',
                          HINT = 'Use a reviewed authentication/administration flow.';
            END IF;

            RETURN NEW;
        END;
"""


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _replace_guard(body: str) -> None:
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION {GUARD_FUNCTION}
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        {body}
        $$;
        """
    )


def _verify(principal_gate: bool) -> None:
    bind = op.get_bind()
    row = bind.execute(
        sa.text(
            """
            SELECT p.prosrc, p.prosecdef, p.proconfig
            FROM pg_catalog.pg_proc p
            WHERE p.pronamespace = 'app'::regnamespace
              AND p.proname = 'guard_user_security_columns'
            """
        )
    ).one()
    source, security_definer, proconfig = row

    _check(security_definer is False, "the users guard must remain SECURITY INVOKER")
    _check(
        proconfig is not None
        and "search_path=pg_catalog, public" in proconfig,
        "the users guard lost its pinned search_path",
    )
    has_gate = f"session_user = '{AUTH_ROLE}'" in source
    _check(
        has_gate == principal_gate,
        "the users guard principal gate is not in the expected state",
    )

    enabled = bind.execute(
        sa.text(
            """
            SELECT tgenabled FROM pg_catalog.pg_trigger
            WHERE tgname = 'users_guard_security_columns'
              AND tgrelid = 'public.users'::regclass
            """
        )
    ).scalar_one_or_none()
    _check(enabled in {"O", "A"}, "users_guard_security_columns is missing or disabled")

    if principal_gate:
        # The gated flag must not have become a usable auth-role bypass: the
        # auth login remains a function-only credential with no table access.
        _check(
            not bind.execute(
                sa.text("SELECT has_table_privilege(:role, 'public.users', 'UPDATE')"),
                {"role": AUTH_ROLE},
            ).scalar_one(),
            f"{AUTH_ROLE} unexpectedly gained UPDATE on public.users",
        )
        column_updates = bind.execute(
            sa.text(
                "SELECT count(*) FROM information_schema.role_column_grants "
                "WHERE grantee = :role AND table_name = 'users' "
                "AND privilege_type = 'UPDATE'"
            ),
            {"role": AUTH_ROLE},
        ).scalar_one()
        _check(
            column_updates == 0,
            f"{AUTH_ROLE} unexpectedly gained column UPDATE on public.users",
        )


def upgrade() -> None:
    _replace_guard(NEW_BODY)
    _verify(principal_gate=True)


def downgrade() -> None:
    _replace_guard(OLD_BODY)
    _verify(principal_gate=False)
