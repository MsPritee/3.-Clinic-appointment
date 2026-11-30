"""a2_trusted_context_primitives

Revision ID: a20000000001
Revises: a1c0d1000001
Create Date: 2026-11-19

A2.0 — trusted context primitives only.

* ``app.begin_clinic_context(uuid,text)``: validates the already-established
  authenticated user ledger row (proof-bound, active session, active user,
  unexpired context) plus active membership in the requested clinic, then
  establishes a ``kind='clinic'`` ledger row with a bounded expiry.
* ``app.invalidate_request_contexts(text)``: removes ledger rows for the session
  matching a refresh-token hash (logout / revocation / rotation).
* ``app.trusted_staff_clinic_id()``: kind-gated getter for staff clinic context;
  public context can never satisfy it.
* ``app.begin_request_context`` expiry is bounded by the session expiry and the
  context expiry (and a short absolute cap), replacing the fixed 15-minute TTL.

No RLS policy is changed. No PUBLIC grant is revoked or added. No public route
is switched. No helper function beyond the listed getter is changed.
"""

from __future__ import annotations

from alembic import op

revision: str = "a20000000001"
down_revision: str | None = "a1c0d1000001"
branch_labels: None = None
depends_on: None = None

DEFINER = "clinicflow_definer"
APP = "clinicflow_app"
RUNTIME = "clinicflow_rls_runtime"
AUTH = "clinicflow_auth"


def upgrade() -> None:
    # 1. begin_request_context with bounded expiry (same signature as before).
    # The function body is otherwise unchanged; proof/session validation is
    # preserved verbatim from f0a7c3b91e46.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.begin_request_context(
            p_sid uuid,
            p_context_raw text,
            p_nonce text
        )
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_session public.auth_sessions%ROWTYPE;
            v_context_hash text;
            v_stored_hash text;
            v_user_active boolean;
            v_context_expires timestamptz;
        BEGIN
            IF p_sid IS NULL OR p_context_raw IS NULL OR p_nonce IS NULL THEN
                RAISE EXCEPTION 'missing authentication context' USING ERRCODE = '22023';
            END IF;

            IF p_context_raw !~ '^[A-Za-z0-9_-]{43}$' THEN
                RAISE EXCEPTION 'malformed context proof' USING ERRCODE = '22023';
            END IF;

            IF p_nonce !~ '^[A-Za-z0-9_-]{16,64}$' THEN
                RAISE EXCEPTION 'malformed nonce' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_session
            FROM public.auth_sessions s
            WHERE s.id = p_sid;

            IF NOT FOUND
                OR v_session.revoked_at IS NOT NULL
                OR v_session.expires_at <= pg_catalog.now()
            THEN
                RAISE EXCEPTION 'invalid session' USING ERRCODE = '42501';
            END IF;

            SELECT u.is_active INTO v_user_active
            FROM public.users u
            WHERE u.id = v_session.user_id;

            IF NOT coalesce(v_user_active, false) THEN
                RAISE EXCEPTION 'inactive user' USING ERRCODE = '42501';
            END IF;

            SELECT c.context_hash, c.expires_at
            INTO v_stored_hash, v_context_expires
            FROM app_private.auth_session_context c
            WHERE c.session_id = p_sid;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'missing context row' USING ERRCODE = '42501';
            END IF;

            IF v_context_expires <= pg_catalog.now() THEN
                RAISE EXCEPTION 'expired context' USING ERRCODE = '42501';
            END IF;

            v_context_hash := pg_catalog.encode(
                pg_catalog.sha256(pg_catalog.convert_to('ctx:' || p_context_raw, 'UTF8')),
                'hex'
            );

            IF v_context_hash IS DISTINCT FROM v_stored_hash THEN
                RAISE EXCEPTION 'context mismatch' USING ERRCODE = '42501';
            END IF;

            DELETE FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time();

            INSERT INTO app_private.request_context (
                backend_pid, backend_start, nonce, kind, user_id, session_id, clinic_id,
                created_at, expires_at
            )
            VALUES (
                pg_catalog.pg_backend_pid(),
                pg_catalog.pg_postmaster_start_time(),
                p_nonce,
                'user',
                v_session.user_id,
                p_sid,
                NULL,
                pg_catalog.now(),
                LEAST(
                    v_session.expires_at,
                    v_context_expires,
                    pg_catalog.now() + interval '5 minutes'
                )
            );
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.begin_request_context(uuid, text, text) OWNER TO {DEFINER};")
    op.execute(
        "REVOKE ALL ON FUNCTION app.begin_request_context(uuid, text, text) FROM PUBLIC;"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.begin_request_context(uuid, text, text) "
        f"TO {APP}, {RUNTIME}, {AUTH}, clinicflow_platform;"
    )

    # 2. begin_clinic_context — validates the existing proof-bound user context
    # before establishing a clinic-scoped ledger row.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.begin_clinic_context(
            p_clinic_id uuid,
            p_nonce text
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_ledger app_private.request_context%ROWTYPE;
            v_session public.auth_sessions%ROWTYPE;
            v_context_expires timestamptz;
            v_user_active boolean;
        BEGIN
            IF p_clinic_id IS NULL OR p_nonce IS NULL THEN
                RAISE EXCEPTION 'missing clinic context' USING ERRCODE = '22023';
            END IF;
            IF p_nonce !~ '^[A-Za-z0-9_-]{16,64}$' THEN
                RAISE EXCEPTION 'malformed nonce' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_ledger
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.nonce = p_nonce
              AND rc.kind = 'user'
              AND rc.expires_at > pg_catalog.now();
            IF NOT FOUND THEN
                RAISE EXCEPTION 'no validated user context' USING ERRCODE = '42501';
            END IF;

            SELECT * INTO v_session
            FROM public.auth_sessions s
            WHERE s.id = v_ledger.session_id
              AND s.revoked_at IS NULL
              AND s.expires_at > pg_catalog.now();
            IF NOT FOUND THEN
                RAISE EXCEPTION 'invalid session' USING ERRCODE = '42501';
            END IF;

            SELECT u.is_active INTO v_user_active
            FROM public.users u
            WHERE u.id = v_ledger.user_id;
            IF NOT coalesce(v_user_active, false) THEN
                RAISE EXCEPTION 'inactive user' USING ERRCODE = '42501';
            END IF;

            SELECT c.expires_at INTO v_context_expires
            FROM app_private.auth_session_context c
            WHERE c.session_id = v_ledger.session_id
              AND c.expires_at > pg_catalog.now();
            IF NOT FOUND THEN
                RAISE EXCEPTION 'expired context' USING ERRCODE = '42501';
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM public.clinic_memberships m
                WHERE m.user_id = v_ledger.user_id
                  AND m.clinic_id = p_clinic_id
                  AND m.status = 'active'
            ) THEN
                RAISE EXCEPTION 'clinic membership unavailable' USING ERRCODE = '42501';
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM public.clinics c
                WHERE c.id = p_clinic_id AND c.status = 'active'
            ) THEN
                RAISE EXCEPTION 'clinic unavailable' USING ERRCODE = '42501';
            END IF;

            DELETE FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time();

            INSERT INTO app_private.request_context (
                backend_pid, backend_start, nonce, kind, user_id, session_id, clinic_id,
                created_at, expires_at
            )
            VALUES (
                pg_catalog.pg_backend_pid(),
                pg_catalog.pg_postmaster_start_time(),
                p_nonce,
                'clinic',
                v_ledger.user_id,
                v_ledger.session_id,
                p_clinic_id,
                pg_catalog.now(),
                LEAST(
                    v_session.expires_at,
                    v_context_expires,
                    pg_catalog.now() + interval '5 minutes'
                )
            );
            RETURN p_clinic_id;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.begin_clinic_context(uuid, text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.begin_clinic_context(uuid, text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.begin_clinic_context(uuid, text) TO {APP}, {RUNTIME};"
    )

    # 3. invalidation by refresh-token hash (logout / revoke / rotation).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.invalidate_request_contexts(p_token_hash text)
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF p_token_hash IS NULL OR p_token_hash !~ '^[A-Fa-f0-9]{64}$' THEN
                RAISE EXCEPTION 'malformed token hash' USING ERRCODE = '22023';
            END IF;
            DELETE FROM app_private.request_context rc
            WHERE rc.session_id IN (
                SELECT s.id FROM public.auth_sessions s WHERE s.token_hash = p_token_hash
            );
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.invalidate_request_contexts(text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.invalidate_request_contexts(text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.invalidate_request_contexts(text) "
        f"TO {APP}, {RUNTIME}, {AUTH};"
    )

    # 4. kind-gated staff clinic getter; public context cannot satisfy it.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.trusted_staff_clinic_id()
        RETURNS uuid
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT rc.clinic_id
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.kind IN ('user', 'clinic')
              AND rc.user_id IS NOT NULL
              AND rc.clinic_id IS NOT NULL
              AND rc.expires_at > pg_catalog.now();
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.trusted_staff_clinic_id() OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.trusted_staff_clinic_id() FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.trusted_staff_clinic_id() TO {APP}, {RUNTIME};"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.trusted_staff_clinic_id() "
        "FROM clinicflow_app, clinicflow_rls_runtime;"
    )
    op.execute("DROP FUNCTION IF EXISTS app.trusted_staff_clinic_id()")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.invalidate_request_contexts(text) "
        "FROM clinicflow_app, clinicflow_rls_runtime, clinicflow_auth;"
    )
    op.execute("DROP FUNCTION IF EXISTS app.invalidate_request_contexts(text)")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.begin_clinic_context(uuid, text) "
        "FROM clinicflow_app, clinicflow_rls_runtime;"
    )
    op.execute("DROP FUNCTION IF EXISTS app.begin_clinic_context(uuid, text)")

    # Restore the original begin_request_context (fixed 15-minute ledger TTL).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.begin_request_context(
            p_sid uuid,
            p_context_raw text,
            p_nonce text
        )
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_session public.auth_sessions%ROWTYPE;
            v_context_hash text;
            v_stored_hash text;
            v_user_active boolean;
            v_context_expires timestamptz;
        BEGIN
            IF p_sid IS NULL OR p_context_raw IS NULL OR p_nonce IS NULL THEN
                RAISE EXCEPTION 'missing authentication context' USING ERRCODE = '22023';
            END IF;

            IF p_context_raw !~ '^[A-Za-z0-9_-]{43}$' THEN
                RAISE EXCEPTION 'malformed context proof' USING ERRCODE = '22023';
            END IF;

            IF p_nonce !~ '^[A-Za-z0-9_-]{16,64}$' THEN
                RAISE EXCEPTION 'malformed nonce' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_session
            FROM public.auth_sessions s
            WHERE s.id = p_sid;

            IF NOT FOUND
                OR v_session.revoked_at IS NOT NULL
                OR v_session.expires_at <= pg_catalog.now()
            THEN
                RAISE EXCEPTION 'invalid session' USING ERRCODE = '42501';
            END IF;

            SELECT u.is_active INTO v_user_active
            FROM public.users u
            WHERE u.id = v_session.user_id;

            IF NOT coalesce(v_user_active, false) THEN
                RAISE EXCEPTION 'inactive user' USING ERRCODE = '42501';
            END IF;

            SELECT c.context_hash, c.expires_at
            INTO v_stored_hash, v_context_expires
            FROM app_private.auth_session_context c
            WHERE c.session_id = p_sid;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'missing context row' USING ERRCODE = '42501';
            END IF;

            IF v_context_expires <= pg_catalog.now() THEN
                RAISE EXCEPTION 'expired context' USING ERRCODE = '42501';
            END IF;

            v_context_hash := pg_catalog.encode(
                pg_catalog.sha256(pg_catalog.convert_to('ctx:' || p_context_raw, 'UTF8')),
                'hex'
            );

            IF v_context_hash IS DISTINCT FROM v_stored_hash THEN
                RAISE EXCEPTION 'context mismatch' USING ERRCODE = '42501';
            END IF;

            DELETE FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time();

            INSERT INTO app_private.request_context (
                backend_pid, backend_start, nonce, kind, user_id, session_id, clinic_id,
                created_at, expires_at
            )
            VALUES (
                pg_catalog.pg_backend_pid(),
                pg_catalog.pg_postmaster_start_time(),
                p_nonce,
                'user',
                v_session.user_id,
                p_sid,
                NULL,
                pg_catalog.now(),
                pg_catalog.now() + interval '15 minutes'
            );
        END;
        $$;
        """
    )
