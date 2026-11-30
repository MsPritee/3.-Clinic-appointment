"""a23b_caller_bound_context_cleanup

Revision ID: a23b00000001
Revises: a23p00000001
Create Date: 2026-11-22

A2.3 B-3 Phase A — add a nonce-bound (bearer-capability) cleanup definer.

``app.end_session_contexts(uuid)`` deletes every ledger row for a session id, so a
request teardown can remove the live context of a different concurrent request
using the same session. This migration adds ``app.end_request_contexts(...)`` which
deletes only rows whose nonce values were generated and retained by the calling
request. The old function is deliberately PRESERVED in Phase A for mixed-version
compatibility; it is retired in a separate, later migration after the new
application path is verified and old processes are drained.

No RLS policy, grant broadening to unrelated roles, role, table or ledger-schema
change is included.
"""

from __future__ import annotations

from alembic import op

revision: str = "a23b00000001"
down_revision: str | None = "a23p00000001"
branch_labels: None = None
depends_on: None = None

DEFINER = "clinicflow_definer"
RUNTIME = "clinicflow_rls_runtime"
PLATFORM = "clinicflow_platform"


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.end_request_contexts(
            p_session_id   uuid,
            p_nonces       text[],
            p_backend_pids integer[] DEFAULT NULL
        )
        RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_deleted integer;
        BEGIN
            -- Input validation: never truncate or silently ignore input.
            IF p_session_id IS NULL OR p_nonces IS NULL THEN
                RAISE EXCEPTION 'missing cleanup context' USING ERRCODE = '22023';
            END IF;

            IF pg_catalog.cardinality(p_nonces) = 0
               OR pg_catalog.cardinality(p_nonces) > 64 THEN
                RAISE EXCEPTION 'invalid cleanup key count' USING ERRCODE = '22023';
            END IF;

            IF EXISTS (
                SELECT 1 FROM pg_catalog.unnest(p_nonces) AS n
                WHERE n IS NULL OR n !~ '^[A-Za-z0-9_-]{16,64}$'
            ) THEN
                RAISE EXCEPTION 'malformed context nonce' USING ERRCODE = '22023';
            END IF;

            IF p_backend_pids IS NOT NULL
               AND pg_catalog.cardinality(p_backend_pids)
                   <> pg_catalog.cardinality(p_nonces) THEN
                RAISE EXCEPTION 'mismatched backend keys' USING ERRCODE = '22023';
            END IF;

            -- Bearer-capability predicate: only rows carrying a nonce this request
            -- generated can be deleted. backend_start is deliberately NOT used as
            -- an isolation boundary (it is cluster-wide, not per-backend).
            DELETE FROM app_private.request_context rc
            WHERE rc.session_id = p_session_id
              AND rc.nonce = ANY (p_nonces)
              AND (
                  p_backend_pids IS NULL
                  OR rc.backend_pid = ANY (p_backend_pids)
              );

            GET DIAGNOSTICS v_deleted = ROW_COUNT;
            RETURN v_deleted;
        END;
        $$;
        """
    )
    op.execute(
        "ALTER FUNCTION app.end_request_contexts(uuid, text[], integer[]) "
        f"OWNER TO {DEFINER};"
    )
    op.execute("REVOKE ALL ON FUNCTION app.end_request_contexts(uuid, text[], integer[]) FROM PUBLIC;")
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.end_request_contexts(uuid, text[], integer[]) "
        f"TO {RUNTIME}, {PLATFORM};"
    )
    # Phase A: the legacy session-wide function and its grants are intentionally
    # left untouched. Retirement is a separate, later migration.


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.end_request_contexts(uuid, text[], integer[]) "
        f"FROM {RUNTIME}, {PLATFORM};"
    )
    op.execute("DROP FUNCTION IF EXISTS app.end_request_contexts(uuid, text[], integer[]);")
