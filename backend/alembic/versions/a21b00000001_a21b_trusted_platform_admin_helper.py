"""a21b_trusted_platform_admin_helper

Revision ID: a21b00000001
Revises: a21a00000001
Create Date: 2026-11-19

A2.1b — switch only the user-identity source inside
``app.is_platform_admin()`` from the caller-settable ``app.current_user_id()``
GUC to the A2.0 ledger-backed ``app.trusted_user_id()``.

No GUC fallback is provided. Signature, owner (clinicflow_definer), SECURITY
DEFINER, STABLE, search_path, EXECUTE grants and all F12-F15 functions are
unchanged.
"""

from __future__ import annotations

from alembic import op

revision: str = "a21b00000001"
down_revision: str | None = "a21a00000001"
branch_labels: None = None
depends_on: None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.is_platform_admin()
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM public.platform_admins pa
                WHERE pa.user_id = app.trusted_user_id()
            );
        $$;
        """
    )


def downgrade() -> None:
    # Restore the exact prior definition (d9c2e4b17f60). CREATE OR REPLACE
    # preserves owner, ACLs and attributes.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.is_platform_admin()
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT EXISTS (
                SELECT 1
                FROM public.platform_admins pa
                WHERE pa.user_id = app.current_user_id()
            );
        $$;
        """
    )
