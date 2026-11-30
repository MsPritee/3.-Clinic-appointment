"""a23c_retire_legacy_session_cleanup

Revision ID: a23c00000001
Revises: a23b00000001
Create Date: 2026-11-22

A2.3 B-3 Phase B — retire the legacy session-wide cleanup definer.

Phase A added ``app.end_request_contexts(uuid, text[], integer[])`` and moved all
application/test callers to it. This migration therefore revokes the legacy
function's grants and drops only ``app.end_session_contexts(uuid)``. The
caller-bound function, all other functions, roles, memberships, grants, RLS
policies, tables and sequences are untouched.

The downgrade recreates the legacy function byte-for-byte from a23p00000001:
same signature, body, owner, SECURITY DEFINER, pinned search_path and grants.
"""

from __future__ import annotations

from alembic import op

revision: str = "a23c00000001"
down_revision: str | None = "a23b00000001"
branch_labels: None = None
depends_on: None = None

DEFINER = "clinicflow_definer"
GRANTEES = "clinicflow_app, clinicflow_rls_runtime, clinicflow_platform, clinicflow_auth"


def upgrade() -> None:
    # Fail closed if the live object does not match the approved specification.
    op.execute(
        """
        DO $$
        BEGIN
            IF to_regprocedure('app.end_session_contexts(uuid)') IS NULL THEN
                RAISE EXCEPTION 'expected legacy function app.end_session_contexts(uuid) is absent';
            END IF;
            IF NOT EXISTS (
                SELECT 1 FROM pg_proc p
                WHERE p.oid = 'app.end_session_contexts(uuid)'::regprocedure
                  AND pg_get_userbyid(p.proowner) = 'clinicflow_definer'
                  AND p.prosecdef
                  AND p.proconfig = ARRAY['search_path=pg_catalog, public']::text[]
                  AND p.provolatile = 'v'
                  AND p.proisstrict = false
                  AND p.prorettype = 'void'::regtype
            ) THEN
                RAISE EXCEPTION 'legacy function catalog properties differ from a23p specification';
            END IF;
        END
        $$;
        """
    )
    op.execute(
        f"REVOKE EXECUTE ON FUNCTION app.end_session_contexts(uuid) FROM {GRANTEES};"
    )
    op.execute("DROP FUNCTION IF EXISTS app.end_session_contexts(uuid);")


def downgrade() -> None:
    # Byte-exact restoration of a23p00000001:upgrade() (lines 30-48).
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
        f"GRANT EXECUTE ON FUNCTION app.end_session_contexts(uuid) TO {GRANTEES};"
    )
