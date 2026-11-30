"""sr02_phase1_n7i_version2_session_context_contracts

Revision ID: f0a7c3b91e45
Revises: f0a7c3b91e44
Create Date: 2026-11-15 00:00:00.000000

AF-15-adjacent N7 remediation (IR-12 N7 closure set, N7i): implement the O3
version-2 session and authentication-context contracts.

This migration introduces the ``app_private.auth_session_context`` store and redefines
the authentication lifecycle functions as their approved v2 signatures:

* F9  ``app.auth_create_session(p_user_id, p_token_hash, p_context_raw,
       p_password_hash, p_expires_at, p_user_agent, p_ip)``
       RETURNS TABLE (session_id uuid, context_raw text)
* F7  ``app.auth_rotate_session(p_token_hash, p_new_token_hash, p_new_context_raw,
       p_new_expires_at, p_user_agent, p_ip)``
       RETURNS TABLE (user_id uuid, status text, session_id uuid, new_context_raw text)
* F8  ``app.auth_revoke_session(p_token_hash)`` (unchanged signature; now also
       deletes the context row).

The raw context proof is never persisted: only its domain-separated SHA-256 hash
(``encode(sha256(convert_to('ctx:' || context_raw, 'UTF8')), 'hex')``) is stored.
The raw value is echoed once by F9/F7 and travels only in the application layer.

Safety notes:

* The context store is owned by ``clinicflow_definer``; ``REVOKE ALL`` from
  ``PUBLIC`` and the runtime/auth/app/platform roles, so only definer-owned
  SECURITY DEFINER functions may touch it.
* ``EXECUTE`` on F9/F7/F8 remains exclusive to ``clinicflow_auth`` (N7b/N7c).
* Function ownership and SECURITY DEFINER configuration are preserved.
* Downgrade is intentionally a no-op (fail-closed): never restore the weaker
  v1 signatures or drop the context store in a way that re-opens the proof-less
  path.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e45"
down_revision: str | None = "f0a7c3b91e44"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"
AUTH_ROLE = "clinicflow_auth"


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. app_private schema + auth_session_context store (O3 / §5.2)
    # ------------------------------------------------------------------
    op.execute("CREATE SCHEMA IF NOT EXISTS app_private AUTHORIZATION clinicflow_definer;")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS app_private.auth_session_context (
            session_id   uuid PRIMARY KEY
                         REFERENCES public.auth_sessions(id) ON DELETE CASCADE,
            context_hash text NOT NULL UNIQUE
                         CHECK (context_hash ~ '^[0-9a-f]{64}$'),
            created_at   timestamptz NOT NULL DEFAULT pg_catalog.now(),
            expires_at   timestamptz NOT NULL,
            CHECK (expires_at > created_at)
        );
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS auth_session_context_expiry_idx "
        "ON app_private.auth_session_context (expires_at);"
    )
    op.execute("ALTER TABLE app_private.auth_session_context ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE app_private.auth_session_context OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON SCHEMA app_private FROM PUBLIC;")
    op.execute(
        "REVOKE USAGE ON SCHEMA app_private FROM clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform, public;"
    )
    op.execute(
        "REVOKE ALL ON app_private.auth_session_context FROM PUBLIC, clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform;"
    )

    # ------------------------------------------------------------------
    # 2. F9 v2 — session + context creation (O3 / §5.3)
    # ------------------------------------------------------------------
    op.execute(
        "DROP FUNCTION IF EXISTS app.auth_create_session(uuid, text, timestamptz, text, text);"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_create_session(
            p_user_id uuid,
            p_token_hash text,
            p_context_raw text,
            p_password_hash text,
            p_expires_at timestamptz,
            p_user_agent text,
            p_ip text
        )
        RETURNS TABLE (session_id uuid, context_raw text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
        DECLARE
            v_session_id uuid;
            v_user_password_hash text;
            v_is_active boolean;
            v_context_hash text;
        BEGIN
            IF p_user_id IS NULL
                OR p_token_hash IS NULL
                OR p_context_raw IS NULL
                OR p_password_hash IS NULL
                OR p_expires_at IS NULL
            THEN
                RAISE EXCEPTION 'invalid session creation request' USING ERRCODE = '22023';
            END IF;

            IF p_context_raw !~ '^[A-Za-z0-9_-]{43}$' THEN
                RAISE EXCEPTION 'invalid context proof' USING ERRCODE = '22023';
            END IF;

            IF p_expires_at <= pg_catalog.now()
                OR p_expires_at > pg_catalog.now() + interval '90 days'
            THEN
                RAISE EXCEPTION 'invalid session expiry' USING ERRCODE = '22023';
            END IF;

            SELECT u.password_hash, u.is_active
            INTO v_user_password_hash, v_is_active
            FROM public.users u
            WHERE u.id = p_user_id
            FOR SHARE;

            IF NOT FOUND OR NOT coalesce(v_is_active, false) THEN
                RAISE EXCEPTION 'invalid user' USING ERRCODE = '28000';
            END IF;

            IF v_user_password_hash IS DISTINCT FROM p_password_hash THEN
                RAISE EXCEPTION 'credential mismatch' USING ERRCODE = '28000';
            END IF;

            v_session_id := pg_catalog.gen_random_uuid();
            v_context_hash := pg_catalog.encode(
                pg_catalog.sha256(pg_catalog.convert_to('ctx:' || p_context_raw, 'UTF8')),
                'hex'
            );

            INSERT INTO public.auth_sessions (
                id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
            )
            VALUES (
                v_session_id, p_user_id, p_token_hash, p_expires_at,
                NULLIF(pg_catalog.left(p_user_agent, 512), ''),
                NULLIF(pg_catalog.left(p_ip, 64), ''),
                pg_catalog.now()
            );

            INSERT INTO app_private.auth_session_context (session_id, context_hash, expires_at)
            VALUES (v_session_id, v_context_hash, p_expires_at);

            RETURN QUERY SELECT v_session_id, p_context_raw;
            RETURN;
        END;
        $$;
        """
    )
    op.execute(
        f"ALTER FUNCTION app.auth_create_session(uuid, text, text, text, timestamptz, text, text) OWNER TO {DEFINER};"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION app.auth_create_session(uuid, text, text, text, timestamptz, text, text) FROM PUBLIC;"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.auth_create_session(uuid, text, text, text, timestamptz, text, text) TO {AUTH_ROLE};"
    )

    # ------------------------------------------------------------------
    # 3. F7 v2 — rotation with context proof (O3 / §5.4)
    # ------------------------------------------------------------------
    op.execute(
        "DROP FUNCTION IF EXISTS app.auth_rotate_session(text, text, timestamptz, text, text);"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_rotate_session(
            p_token_hash text,
            p_new_token_hash text,
            p_new_context_raw text,
            p_new_expires_at timestamptz,
            p_user_agent text,
            p_ip text
        )
        RETURNS TABLE (user_id uuid, status text, session_id uuid, new_context_raw text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
        DECLARE
            v_old_session public.auth_sessions%ROWTYPE;
            v_user_id uuid;
            v_active boolean;
            v_new_session_id uuid;
            v_new_context_hash text;
        BEGIN
            IF p_token_hash IS NULL
                OR p_new_token_hash IS NULL
                OR p_new_context_raw IS NULL
                OR p_new_expires_at IS NULL
                OR p_new_expires_at <= pg_catalog.now()
                OR p_new_expires_at > pg_catalog.now() + interval '90 days'
            THEN
                RAISE EXCEPTION 'invalid session rotation request' USING ERRCODE = '22023';
            END IF;

            IF p_new_context_raw !~ '^[A-Za-z0-9_-]{43}$' THEN
                RAISE EXCEPTION 'invalid context proof' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_old_session
            FROM public.auth_sessions s
            WHERE s.token_hash = p_token_hash;

            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text, NULL::uuid, NULL::text;
                RETURN;
            END IF;

            v_user_id := v_old_session.user_id;

            SELECT u.is_active INTO v_active
            FROM public.users u
            WHERE u.id = v_user_id
            FOR SHARE;

            IF NOT FOUND OR NOT coalesce(v_active, false) THEN
                RETURN QUERY SELECT v_user_id, 'disabled'::text, NULL::uuid, NULL::text;
                RETURN;
            END IF;

            SELECT * INTO v_old_session
            FROM public.auth_sessions s
            WHERE s.id = v_old_session.id
            FOR UPDATE;

            IF v_old_session.token_hash IS DISTINCT FROM p_token_hash THEN
                RETURN QUERY SELECT v_user_id, 'invalid'::text, NULL::uuid, NULL::text;
                RETURN;
            END IF;

            IF v_old_session.revoked_at IS NOT NULL THEN
                UPDATE public.auth_sessions s
                SET revoked_at = pg_catalog.now()
                WHERE s.user_id = v_user_id AND s.revoked_at IS NULL;

                DELETE FROM app_private.auth_session_context c
                WHERE c.session_id IN (
                    SELECT s.id FROM public.auth_sessions s WHERE s.user_id = v_user_id
                );

                RETURN QUERY SELECT v_user_id, 'reused'::text, NULL::uuid, NULL::text;
                RETURN;
            END IF;

            IF v_old_session.expires_at <= pg_catalog.now() THEN
                RETURN QUERY SELECT v_user_id, 'expired'::text, NULL::uuid, NULL::text;
                RETURN;
            END IF;

            UPDATE public.auth_sessions s
            SET revoked_at = pg_catalog.now()
            WHERE s.id = v_old_session.id;

            v_new_session_id := pg_catalog.gen_random_uuid();

            INSERT INTO public.auth_sessions (
                id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
            )
            VALUES (
                v_new_session_id, v_user_id, p_new_token_hash, p_new_expires_at,
                NULLIF(pg_catalog.left(p_user_agent, 512), ''),
                NULLIF(pg_catalog.left(p_ip, 64), ''),
                pg_catalog.now()
            );

            DELETE FROM app_private.auth_session_context c
            WHERE c.session_id = v_old_session.id;

            v_new_context_hash := pg_catalog.encode(
                pg_catalog.sha256(pg_catalog.convert_to('ctx:' || p_new_context_raw, 'UTF8')),
                'hex'
            );

            INSERT INTO app_private.auth_session_context (session_id, context_hash, expires_at)
            VALUES (v_new_session_id, v_new_context_hash, p_new_expires_at);

            RETURN QUERY SELECT v_user_id, 'ok'::text, v_new_session_id, p_new_context_raw;
            RETURN;
        END;
        $$;
        """
    )
    op.execute(
        f"ALTER FUNCTION app.auth_rotate_session(text, text, text, timestamptz, text, text) OWNER TO {DEFINER};"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION app.auth_rotate_session(text, text, text, timestamptz, text, text) FROM PUBLIC;"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.auth_rotate_session(text, text, text, timestamptz, text, text) TO {AUTH_ROLE};"
    )

    # ------------------------------------------------------------------
    # 4. F8 v2 — revoke session + delete context row (O3 / §5.5)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_revoke_session(p_token_hash text)
        RETURNS boolean
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
            WITH revoked AS (
                UPDATE public.auth_sessions s
                SET revoked_at = pg_catalog.now()
                WHERE s.token_hash = p_token_hash AND s.revoked_at IS NULL
                RETURNING s.id
            ),
            deleted AS (
                DELETE FROM app_private.auth_session_context c
                WHERE c.session_id IN (SELECT id FROM revoked)
            )
            SELECT EXISTS (SELECT 1 FROM revoked);
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.auth_revoke_session(text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.auth_revoke_session(text) FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION app.auth_revoke_session(text) TO {AUTH_ROLE};")


def downgrade() -> None:
    # Fail-closed: drop the v2 functions and context store so the downgrade
    # chain can remove every function; never leave the v2 signatures in place
    # after a downgrade. The weaker v1 signatures are restored by the earlier
    # migrations' own downgrade steps where applicable.
    op.execute(
        "DROP FUNCTION IF EXISTS app.auth_create_session(uuid, text, text, text, timestamptz, text, text);"
    )
    op.execute(
        "DROP FUNCTION IF EXISTS app.auth_rotate_session(text, text, text, timestamptz, text, text);"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_revoke_session(p_token_hash text)
        RETURNS boolean
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            WITH revoked AS (
                UPDATE public.auth_sessions s
                SET revoked_at = pg_catalog.now()
                WHERE s.token_hash = p_token_hash AND s.revoked_at IS NULL
                RETURNING 1
            )
            SELECT EXISTS (SELECT 1 FROM revoked);
        $$;
        """
    )
    op.execute("ALTER FUNCTION app.auth_revoke_session(text) OWNER TO clinicflow_definer;")
    op.execute("REVOKE ALL ON FUNCTION app.auth_revoke_session(text) FROM PUBLIC;")
    op.execute("GRANT EXECUTE ON FUNCTION app.auth_revoke_session(text) TO clinicflow_auth;")
    op.execute("DROP TABLE IF EXISTS app_private.auth_session_context;")
    op.execute("DROP SCHEMA IF EXISTS app_private;")
