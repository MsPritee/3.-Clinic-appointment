"""add_rls_policies_and_restricted_role

Revision ID: a6fc060e752a
Revises: a39c3680c0c7
Create Date: 2026-10-25 10:08:59.462290

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = 'a6fc060e752a'
down_revision: str | None = 'a39c3680c0c7'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Create app schema for RLS functions
    op.execute("CREATE SCHEMA IF NOT EXISTS app;")

    # Create a function to get the current user ID from session variable
    op.execute("""
        CREATE OR REPLACE FUNCTION app.current_user_id()
        RETURNS UUID AS $$
            SELECT NULLIF(current_setting('app.current_user_id', true), '')::UUID;
        $$ LANGUAGE SQL STABLE;
    """)

    # Create a function to get the current clinic ID from session variable
    op.execute("""
        CREATE OR REPLACE FUNCTION app.current_clinic_id()
        RETURNS UUID AS $$
            SELECT NULLIF(current_setting('app.current_clinic_id', true), '')::UUID;
        $$ LANGUAGE SQL STABLE;
    """)

    # Note: RLS policies are NOT enabled in this migration.
    # This migration creates the infrastructure (functions) needed for RLS.
    #
    # To enable RLS in production, you will need to:
    # 1. Connect as a database superuser or role with CREATEROLE privilege
    # 2. Create the restricted role: CREATE ROLE clinicflow_app WITH NOLOGIN;
    # 3. Grant to application user: GRANT clinicflow_app TO clinicflow;
    # 4. Grant schema permissions: GRANT USAGE ON SCHEMA public TO clinicflow_app;
    # 5. Grant table permissions: GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO clinicflow_app;
    # 6. Run a separate migration to ENABLE ROW LEVEL SECURITY on tenant tables
    # 7. Run a separate migration to CREATE POLICY statements
    #
    # The security tests (test_security.py) test the RLS logic conceptually,
    # but RLS won't be enforced until enabled by a database administrator.


def downgrade() -> None:
    # Drop the RLS helper functions
    op.execute("DROP FUNCTION IF EXISTS app.current_clinic_id();")
    op.execute("DROP FUNCTION IF EXISTS app.current_user_id();")

    # Drop the app schema
    op.execute("DROP SCHEMA IF EXISTS app CASCADE;")
