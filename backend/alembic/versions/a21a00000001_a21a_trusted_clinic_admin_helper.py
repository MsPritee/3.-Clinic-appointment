"""a21a_trusted_clinic_admin_helper

Revision ID: a21a00000001
Revises: a20000000001
Create Date: 2026-11-19

A2.1a — switch only the user-identity source inside
``app.is_active_clinic_admin(uuid)`` from the caller-settable
``app.current_user_id()`` GUC to the A2.0 ledger-backed
``app.trusted_user_id()``.

The function signature, owner, SECURITY DEFINER status, pinned search path,
EXECUTE grants and supplied ``p_clinic_id`` argument are unchanged. No other
function, role, grant, table, data or RLS policy is modified.
"""

from __future__ import annotations

from alembic import op

revision: str = "a21a00000001"
down_revision: str | None = "a20000000001"
branch_labels: None = None
depends_on: None = None


def upgrade() -> None:
    # CREATE OR REPLACE preserves the existing owner (clinicflow_test_admin),
    # ACLs/grants and function identity. Only the body's identity source changes.
    op.execute(
        """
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
                  AND cm.user_id = app.trusted_user_id()
                  AND cm.role = 'clinic_admin'
                  AND cm.status = 'active'
            );
        $$;
        """
    )


def downgrade() -> None:
    # Restore the exact previous definition (b4e7c2a91d38). Owner, grants,
    # SECURITY DEFINER and search_path are preserved by CREATE OR REPLACE.
    op.execute(
        """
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
        """
    )
