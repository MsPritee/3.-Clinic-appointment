"""harden_self_escalation_authorization

Revision ID: b4e7c2a91d38
Revises: ec102d445fbc
Create Date: 2026-10-28 00:00:00.000000

Stage 2 of the RLS hardening: block self-escalation through the runtime role.

Objects created (review record: docs/security/STAGE2_SELF_ESCALATION_AUDIT.md):
  * app.is_active_clinic_admin(uuid) - SECURITY DEFINER predicate that answers only
    "is the current context user an active clinic admin of this clinic".
  * app.guard_user_security_columns() - BEFORE UPDATE trigger on users that rejects
    changes to security-sensitive columns unless the caller bypasses RLS or the
    application explicitly asserts the reviewed auth path.

Policies replaced:
  * clinic_memberships: membership_isolation (FOR ALL) -> split SELECT/INSERT/UPDATE/DELETE
    policies that require an active clinic admin for staff writes and allow only
    self-service patient enrollment.
  * platform_admins: platform_admin_isolation (FOR ALL) -> read-self only; the app role
    has no write policy for this table.

# ruff: noqa: E501  # SQL statements may exceed line length
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b4e7c2a91d38"
down_revision: str | None = "ec102d445fbc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Helper: is the current context user an active admin of this clinic?
    #
    # SECURITY DEFINER is required: the function reads clinic_memberships while
    # itself being called from a clinic_memberships policy. The owner must bypass
    # RLS (migration role; BYPASSRLS in split-role deployments) or this recurses.
    # The function takes no user id, so it cannot probe another user's role.
    # ------------------------------------------------------------------
    op.execute("GRANT USAGE ON SCHEMA app TO clinicflow_app;")

    op.execute("""
        CREATE OR REPLACE FUNCTION app.is_active_clinic_admin(p_clinic_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM public.clinic_memberships cm
                WHERE cm.clinic_id = p_clinic_id
                  AND cm.user_id = app.current_user_id()
                  AND cm.role = 'clinic_admin'
                  AND cm.status = 'active'
            );
        $$;
    """)

    op.execute(
        "REVOKE ALL ON FUNCTION app.is_active_clinic_admin(uuid) FROM PUBLIC;"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.is_active_clinic_admin(uuid) TO clinicflow_app;"
    )

    # ------------------------------------------------------------------
    # 2. clinic_memberships: split the FOR ALL policy.
    #
    # The previous policy allowed any user with a clinic context to write any
    # membership in that clinic, including their own staff/clinic_admin row.
    # ------------------------------------------------------------------
    op.execute("DROP POLICY IF EXISTS membership_isolation ON clinic_memberships;")

    op.execute("""
        CREATE POLICY membership_select ON clinic_memberships
            FOR SELECT
            TO clinicflow_app
            USING (
                (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
                OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
            );
    """)

    op.execute("""
        CREATE POLICY membership_insert ON clinic_memberships
            FOR INSERT
            TO clinicflow_app
            WITH CHECK (
                (
                    user_id = app.current_user_id()
                    AND app.current_user_id() IS NOT NULL
                    AND role = 'patient'
                    AND status = 'active'
                )
                OR (
                    clinic_id = app.current_clinic_id()
                    AND app.current_clinic_id() IS NOT NULL
                    AND app.is_active_clinic_admin(app.current_clinic_id())
                )
            );
    """)

    op.execute("""
        CREATE POLICY membership_update ON clinic_memberships
            FOR UPDATE
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
                AND app.is_active_clinic_admin(app.current_clinic_id())
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
                AND app.is_active_clinic_admin(app.current_clinic_id())
            );
    """)

    op.execute("""
        CREATE POLICY membership_delete ON clinic_memberships
            FOR DELETE
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
                AND app.is_active_clinic_admin(app.current_clinic_id())
            );
    """)

    # ------------------------------------------------------------------
    # 3. platform_admins: read your own row only; no app-role writes.
    # ------------------------------------------------------------------
    op.execute("DROP POLICY IF EXISTS platform_admin_isolation ON platform_admins;")

    op.execute("""
        CREATE POLICY platform_admin_read_self ON platform_admins
            FOR SELECT
            TO clinicflow_app
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
    """)

    # ------------------------------------------------------------------
    # 4. users: reject changes to security-sensitive columns unless the caller
    #    bypasses RLS or the application asserts a reviewed auth path.
    #
    # SECURITY INVOKER (default) so current_user is the caller, not the owner.
    # The GUC is an application assertion, not an authorization boundary; Stage 4
    # replaces it with SECURITY DEFINER auth functions and removes table UPDATE.
    # ------------------------------------------------------------------
    op.execute("""
        CREATE OR REPLACE FUNCTION app.guard_user_security_columns()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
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
        $$;
    """)

    op.execute(
        "REVOKE ALL ON FUNCTION app.guard_user_security_columns() FROM PUBLIC;"
    )

    op.execute("DROP TRIGGER IF EXISTS users_guard_security_columns ON users;")
    op.execute("""
        CREATE TRIGGER users_guard_security_columns
            BEFORE UPDATE ON users
            FOR EACH ROW
            EXECUTE FUNCTION app.guard_user_security_columns();
    """)


def downgrade() -> None:
    """Restore the Stage 1 policy set.

    Disposable test/staging use only. Re-introducing ``membership_isolation`` and
    ``platform_admin_isolation`` restores the self-escalation paths and must never be
    used to roll back a production database.
    """
    op.execute("DROP TRIGGER IF EXISTS users_guard_security_columns ON users;")
    op.execute("DROP FUNCTION IF EXISTS app.guard_user_security_columns();")

    op.execute("DROP POLICY IF EXISTS membership_select ON clinic_memberships;")
    op.execute("DROP POLICY IF EXISTS membership_insert ON clinic_memberships;")
    op.execute("DROP POLICY IF EXISTS membership_update ON clinic_memberships;")
    op.execute("DROP POLICY IF EXISTS membership_delete ON clinic_memberships;")

    op.execute("""
        CREATE POLICY membership_isolation ON clinic_memberships
            FOR ALL
            TO clinicflow_app
            USING (
                user_id = app.current_user_id()
                OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
            )
            WITH CHECK (
                user_id = app.current_user_id()
                OR clinic_id = app.current_clinic_id()
            );
    """)

    op.execute("DROP POLICY IF EXISTS platform_admin_read_self ON platform_admins;")

    op.execute("""
        CREATE POLICY platform_admin_isolation ON platform_admins
            FOR ALL
            TO clinicflow_app
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
    """)

    op.execute("DROP FUNCTION IF EXISTS app.is_active_clinic_admin(uuid);")
    op.execute("REVOKE USAGE ON SCHEMA app FROM clinicflow_app;")
