"""b5_trusted_clinic_staff_identity

Revision ID: b5c100000001
Revises: a22g10000001
Create Date: 2026-11-22

B-5 — trusted clinic-staff identity, derived from the already-validated
``kind='clinic'`` ledger row (approved Option A). Adds two SECURITY DEFINER
helpers:

* ``app.trusted_clinic_user_id()`` — backend-bound, unexpired clinic-context user.
* ``app.is_active_clinic_admin_for_clinic_context(uuid)`` — clinic-bound admin check
  that re-reads live membership AND live clinic status on every call.

``app.trusted_user_id()`` and all Group 1 / tenant policies are untouched. B-2 worker
identity is out of scope. READ COMMITTED snapshot semantics apply: revocation is
statement-granular, not instantaneous.
"""

from __future__ import annotations

from alembic import op

revision: str = "b5c100000001"
down_revision: str | None = "a22g10000001"
branch_labels: None = None
depends_on: None = None

DEFINER = "clinicflow_definer"
GRANTEES = "clinicflow_app, clinicflow_rls_runtime"


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.trusted_clinic_user_id()
        RETURNS uuid
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT rc.user_id
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.kind = 'clinic'
              AND rc.user_id IS NOT NULL
              AND rc.clinic_id IS NOT NULL
              AND rc.expires_at > pg_catalog.now();
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.trusted_clinic_user_id() OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.trusted_clinic_user_id() FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION app.trusted_clinic_user_id() TO {GRANTEES};")

    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.is_active_clinic_admin_for_clinic_context(p_clinic_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM public.clinic_memberships cm
                WHERE p_clinic_id IS NOT NULL
                  AND cm.clinic_id = p_clinic_id
                  AND cm.user_id = app.trusted_clinic_user_id()
                  AND cm.role = 'clinic_admin'
                  AND cm.status = 'active'
                  AND p_clinic_id = app.trusted_staff_clinic_id()
                  AND EXISTS (
                      SELECT 1 FROM public.clinics c
                      WHERE c.id = p_clinic_id AND c.status = 'active'
                  )
            );
        $$;
        """
    )
    op.execute(
        "ALTER FUNCTION app.is_active_clinic_admin_for_clinic_context(uuid) "
        f"OWNER TO {DEFINER};"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION app.is_active_clinic_admin_for_clinic_context(uuid) FROM PUBLIC;"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.is_active_clinic_admin_for_clinic_context(uuid) "
        f"TO {GRANTEES};"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.is_active_clinic_admin_for_clinic_context(uuid) "
        f"FROM {GRANTEES};"
    )
    op.execute("DROP FUNCTION IF EXISTS app.is_active_clinic_admin_for_clinic_context(uuid);")
    op.execute(f"REVOKE EXECUTE ON FUNCTION app.trusted_clinic_user_id() FROM {GRANTEES};")
    op.execute("DROP FUNCTION IF EXISTS app.trusted_clinic_user_id();")
