"""a23p_trusted_context_lifecycle

Revision ID: a23p00000001
Revises: a21b00000001
Create Date: 2026-11-19

A2.3-prep — add a SECURITY DEFINER cleanup primitive that removes every trusted
request-context ledger row for a session across ALL PostgreSQL backends.

``app.end_request_context()`` only deletes the row for the current backend PID;
after a mid-request commit SQLAlchemy may place the next query on a different
pooled connection, leaving the earlier row alive until its bounded TTL. This
function lets request teardown remove all rows written for one validated
session, preventing stale context reuse.

No RLS policy, grant broadening, GUC write or public-route change is included.
"""

from __future__ import annotations

from alembic import op

revision: str = "a23p00000001"
down_revision: str | None = "a21b00000001"
branch_labels: None = None
depends_on: None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.end_session_contexts(p_session_id uuid)
        RETURNS void
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            DELETE FROM app_private.request_context rc
            WHERE rc.session_id = p_session_id;
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.end_session_contexts(uuid) OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.end_session_contexts(uuid) FROM PUBLIC;")
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.end_session_contexts(uuid) "
        "TO clinicflow_app, clinicflow_rls_runtime, clinicflow_platform, clinicflow_auth;"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.end_session_contexts(uuid) "
        "FROM clinicflow_app, clinicflow_rls_runtime, clinicflow_platform, clinicflow_auth;"
    )
    op.execute("DROP FUNCTION IF EXISTS app.end_session_contexts(uuid)")
