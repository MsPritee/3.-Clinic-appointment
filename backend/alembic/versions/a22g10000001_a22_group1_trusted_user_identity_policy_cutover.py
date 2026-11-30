"""a22_group1_trusted_user_identity_policy_cutover

Revision ID: a22g10000001
Revises: a23c00000001
Create Date: 2026-11-22

A2.2 Group 1 — cutover of the four authentication-scoped RLS policies from the
caller-settable ``app.current_user_id()`` GUC to the ledger-backed trusted
getter ``app.trusted_user_id()``.

Policies changed (tables, commands and target role preserved):
* users_read_self   (users, SELECT, clinicflow_app)
* users_update_self (users, UPDATE, clinicflow_app)
* session_isolation (auth_sessions, ALL, clinicflow_app)
* token_isolation   (auth_tokens, ALL, clinicflow_app)

Both USING and WITH CHECK now carry an explicit fail-closed IS NOT NULL guard.
No other policy, role, grant, function, table or migration is modified.
FORCE RLS is untouched (Stage 5 deferred).

The downgrade restores the exact pre-cutover expressions byte-for-byte.
"""

from __future__ import annotations

from alembic import op

revision: str = "a22g10000001"
down_revision: str | None = "a23c00000001"
branch_labels = None
depends_on = None

APP_ROLE = "clinicflow_app"


def upgrade() -> None:
    # Fail closed if the trusted getter is absent (A2.0 prerequisite).
    op.execute(
        """
        DO $$
        BEGIN
            IF to_regprocedure('app.trusted_user_id()') IS NULL THEN
                RAISE EXCEPTION 'required function app.trusted_user_id() is absent';
            END IF;
        END $$;
        """
    )

    # users_read_self
    op.execute("DROP POLICY IF EXISTS users_read_self ON public.users;")
    op.execute(
        f"""
        CREATE POLICY users_read_self ON public.users
            FOR SELECT
            TO {APP_ROLE}
            USING (id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL);
        """
    )

    # users_update_self
    op.execute("DROP POLICY IF EXISTS users_update_self ON public.users;")
    op.execute(
        f"""
        CREATE POLICY users_update_self ON public.users
            FOR UPDATE
            TO {APP_ROLE}
            USING (id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL)
            WITH CHECK (id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL);
        """
    )

    # session_isolation
    op.execute("DROP POLICY IF EXISTS session_isolation ON public.auth_sessions;")
    op.execute(
        f"""
        CREATE POLICY session_isolation ON public.auth_sessions
            FOR ALL
            TO {APP_ROLE}
            USING (user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL);
        """
    )

    # token_isolation
    op.execute("DROP POLICY IF EXISTS token_isolation ON public.auth_tokens;")
    op.execute(
        f"""
        CREATE POLICY token_isolation ON public.auth_tokens
            FOR ALL
            TO {APP_ROLE}
            USING (user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.trusted_user_id() AND app.trusted_user_id() IS NOT NULL);
        """
    )


def downgrade() -> None:
    # Restore the exact pre-cutover expressions (ec102d445fbc).
    op.execute("DROP POLICY IF EXISTS users_read_self ON public.users;")
    op.execute(
        f"""
        CREATE POLICY users_read_self ON public.users
            FOR SELECT
            TO {APP_ROLE}
            USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
        """
    )

    op.execute("DROP POLICY IF EXISTS users_update_self ON public.users;")
    op.execute(
        f"""
        CREATE POLICY users_update_self ON public.users
            FOR UPDATE
            TO {APP_ROLE}
            USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (id = app.current_user_id());
        """
    )

    op.execute("DROP POLICY IF EXISTS session_isolation ON public.auth_sessions;")
    op.execute(
        f"""
        CREATE POLICY session_isolation ON public.auth_sessions
            FOR ALL
            TO {APP_ROLE}
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
        """
    )

    op.execute("DROP POLICY IF EXISTS token_isolation ON public.auth_tokens;")
    op.execute(
        f"""
        CREATE POLICY token_isolation ON public.auth_tokens
            FOR ALL
            TO {APP_ROLE}
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
        """
    )
