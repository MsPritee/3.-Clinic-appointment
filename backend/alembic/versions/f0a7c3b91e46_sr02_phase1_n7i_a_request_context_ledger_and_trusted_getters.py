"""sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters

Revision ID: f0a7c3b91e46
Revises: f0a7c3b91e45
Create Date: 2026-11-15 00:00:00.000000

AF-15-adjacent N7 remediation (IR-12 N7 closure set, N7i-A): implement the O5
per-backend request-context ledger, the context-establishment functions and the
trusted context getters (S3) required by the approved design.

This migration is additive: it does not alter the existing RLS policies or the
``app.current_*`` getters, which continue to read the GUC during the S2 dual-write
window. The new ``app.trusted_*`` getters read only the ledger; the getter flip
(R4) is a separate, later step.

Contents:
* ``app_private.request_context`` ledger table (backend_pid, backend_start, nonce,
  kind, user_id, session_id, clinic_id, created_at, expires_at) with RLS,
  REVOKE ALL and definer ownership.
* ``app.begin_request_context(p_sid uuid, p_context_raw text, p_nonce text)``:
  validates the session/context proof and records the ledger row atomically.
* ``app.begin_public_context(p_clinic_id uuid, p_nonce text)``: validates an
  active clinic and records a public ledger row.
* ``app.trusted_user_id()``, ``app.trusted_clinic_id()``, ``app.trusted_context_kind()``:
  read only the ledger, fail closed on missing/expired/mismatched backend.
* ``app.end_request_context()``: clears the ledger row for the current backend.

Downgrade drops the new functions/table (fail-closed: never leaves a stale ledger).
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e46"
down_revision: str | None = "f0a7c3b91e45"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"
AUTH_ROLE = "clinicflow_auth"
APP_ROLE = "clinicflow_app"
RUNTIME_ROLE = "clinicflow_rls_runtime"


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. app_private.request_context ledger (O5 / §8)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app_private.request_context (
            backend_pid   integer NOT NULL,
            backend_start timestamptz NOT NULL,
            nonce         text NOT NULL,
            kind          text NOT NULL
                          CHECK (kind IN ('user', 'clinic', 'public')),
            user_id       uuid,
            session_id    uuid REFERENCES public.auth_sessions(id) ON DELETE CASCADE,
            clinic_id     uuid,
            created_at    timestamptz NOT NULL DEFAULT pg_catalog.now(),
            expires_at    timestamptz NOT NULL,
            PRIMARY KEY (backend_pid, backend_start, nonce),
            CHECK (expires_at > created_at)
        );
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS request_context_expiry_idx "
        "ON app_private.request_context (expires_at);"
    )
    op.execute("ALTER TABLE app_private.request_context ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE app_private.request_context OWNER TO clinicflow_definer;")
    op.execute(
        "REVOKE ALL ON app_private.request_context FROM PUBLIC, clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform;"
    )

    # ------------------------------------------------------------------
    # 2. begin_request_context (O5 / §5.7 step 5)
    # ------------------------------------------------------------------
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
        SET search_path = pg_catalog, public, app_private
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

            -- delete-before-insert (O5 replay prevention)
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
    op.execute(
        "ALTER FUNCTION app.begin_request_context(uuid, text, text) OWNER TO clinicflow_definer;"
    )
    op.execute("REVOKE ALL ON FUNCTION app.begin_request_context(uuid, text, text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.begin_request_context(uuid, text, text) TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform;"
    )

    # ------------------------------------------------------------------
    # 3. begin_public_context (O5 / public routes)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.begin_public_context(
            p_clinic_id uuid,
            p_nonce text
        )
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
        DECLARE
            v_active boolean;
        BEGIN
            IF p_clinic_id IS NULL OR p_nonce IS NULL THEN
                RAISE EXCEPTION 'missing public context' USING ERRCODE = '22023';
            END IF;

            IF p_nonce !~ '^[A-Za-z0-9_-]{16,64}$' THEN
                RAISE EXCEPTION 'malformed nonce' USING ERRCODE = '22023';
            END IF;

            SELECT c.status = 'active' INTO v_active
            FROM public.clinics c
            WHERE c.id = p_clinic_id;

            IF NOT coalesce(v_active, false) THEN
                RAISE EXCEPTION 'invalid clinic' USING ERRCODE = '42501';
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
                'public',
                NULL,
                NULL,
                p_clinic_id,
                pg_catalog.now(),
                pg_catalog.now() + interval '15 minutes'
            );
        END;
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.begin_public_context(uuid, text) OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.begin_public_context(uuid, text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.begin_public_context(uuid, text) TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, public;"
    )

    # ------------------------------------------------------------------
    # 4. trusted context getters (S3) — read only the ledger, fail closed
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.trusted_user_id()
        RETURNS uuid
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
            SELECT rc.user_id
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.kind = 'user'
              AND rc.expires_at > pg_catalog.now();
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.trusted_user_id() OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.trusted_user_id() FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.trusted_user_id() TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform;"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.trusted_clinic_id()
        RETURNS uuid
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
            SELECT rc.clinic_id
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.kind IN ('user', 'clinic', 'public')
              AND rc.expires_at > pg_catalog.now();
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.trusted_clinic_id() OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.trusted_clinic_id() FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.trusted_clinic_id() TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform;"
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.trusted_context_kind()
        RETURNS text
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
            SELECT rc.kind
            FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time()
              AND rc.expires_at > pg_catalog.now();
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.trusted_context_kind() OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.trusted_context_kind() FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.trusted_context_kind() TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform, public;"
    )

    # ------------------------------------------------------------------
    # 5. end_request_context (cleanup)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.end_request_context()
        RETURNS void
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
            DELETE FROM app_private.request_context rc
            WHERE rc.backend_pid = pg_catalog.pg_backend_pid()
              AND rc.backend_start = pg_catalog.pg_postmaster_start_time();
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.end_request_context() OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.end_request_context() FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.end_request_context() TO {APP_ROLE}, {RUNTIME_ROLE}, {AUTH_ROLE}, clinicflow_platform;"
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS app.end_request_context();")
    op.execute("DROP FUNCTION IF EXISTS app.trusted_context_kind();")
    op.execute("DROP FUNCTION IF EXISTS app.trusted_clinic_id();")
    op.execute("DROP FUNCTION IF EXISTS app.trusted_user_id();")
    op.execute("DROP FUNCTION IF EXISTS app.begin_public_context(uuid, text);")
    op.execute("DROP FUNCTION IF EXISTS app.begin_request_context(uuid, text, text);")
    op.execute("DROP TABLE IF EXISTS app_private.request_context;")
    # leave app_private schema (may be used by auth_session_context) intact
