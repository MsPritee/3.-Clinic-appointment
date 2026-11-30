"""sr02_phase1_od10_f25_full_auth_lifecycle_surface

Revision ID: f0a7c3b91e47
Revises: f0a7c3b91e46
Create Date: 2026-11-15 00:00:00.000000

OD-10 = FULL AUTH SURFACE and F25 = AUTH_ONLY implementation.

Implements the dedicated authentication SECURITY DEFINER functions for the full
authentication lifecycle, all owned by ``clinicflow_definer`` with a pinned
``search_path`` and exclusive ``EXECUTE`` grant to ``clinicflow_auth``:

* F24  ``app.auth_issue_token(p_user_id, p_purpose, p_token_hash, p_expires_at)``
       RETURNS uuid  -- stores only the token hash; returns the token row id.
* F25  ``app.auth_register_user(p_email, p_password_hash, p_full_name, p_phone)``
       RETURNS TABLE (status text, user_id uuid)
* F16  ``app.auth_consume_reset_token(p_token_hash, p_new_password_hash)``
       RETURNS TABLE (user_id uuid, status text)
* F17  ``app.auth_consume_verify_token(p_token_hash)``
       RETURNS TABLE (user_id uuid, status text)
* F18  ``app.auth_revoke_all_sessions(p_user_id)``
       RETURNS integer

Runtime and PUBLIC have no EXECUTE on any of these; runtime has no DML on
``auth_tokens``/``auth_sessions``/``users`` (already revoked in prior phases).

Downgrade is a no-op (fail-closed).
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e47"
down_revision: str | None = "f0a7c3b91e46"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFINER = "clinicflow_definer"
AUTH_ROLE = "clinicflow_auth"


def upgrade() -> None:
    # ------------------------------------------------------------------
    # F24 — issue reset/verification token (stores hash only)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_issue_token(
            p_user_id uuid,
            p_purpose text,
            p_token_hash text,
            p_expires_at timestamptz
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_token_id uuid;
        BEGIN
            IF p_user_id IS NULL
                OR p_purpose IS NULL
                OR p_purpose NOT IN ('password_reset', 'email_verification')
                OR p_token_hash IS NULL
                OR p_expires_at IS NULL
                OR p_expires_at <= pg_catalog.now()
            THEN
                RAISE EXCEPTION 'invalid token issuance request' USING ERRCODE = '22023';
            END IF;

            IF NOT EXISTS (SELECT 1 FROM public.users u WHERE u.id = p_user_id AND u.is_active) THEN
                RAISE EXCEPTION 'invalid user' USING ERRCODE = '28000';
            END IF;

            v_token_id := pg_catalog.gen_random_uuid();

            INSERT INTO public.auth_tokens (id, user_id, purpose, token_hash, expires_at, created_at)
            VALUES (v_token_id, p_user_id, p_purpose, p_token_hash, p_expires_at, pg_catalog.now());

            RETURN v_token_id;
        END;
        $$;
        """
    )
    op.execute(
        f"ALTER FUNCTION app.auth_issue_token(uuid, text, text, timestamptz) OWNER TO {DEFINER};"
    )
    op.execute(
        "REVOKE ALL ON FUNCTION app.auth_issue_token(uuid, text, text, timestamptz) FROM PUBLIC;"
    )
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.auth_issue_token(uuid, text, text, timestamptz) TO {AUTH_ROLE};"
    )

    # ------------------------------------------------------------------
    # F25 — auth-only registration
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_register_user(
            p_email text,
            p_password_hash text,
            p_full_name text,
            p_phone text
        )
        RETURNS TABLE (status text, user_id uuid)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_email text;
            v_user_id uuid;
            v_phone text;
        BEGIN
            IF p_email IS NULL OR p_password_hash IS NULL OR p_full_name IS NULL THEN
                RAISE EXCEPTION 'invalid registration request' USING ERRCODE = '22023';
            END IF;

            v_email := pg_catalog.lower(pg_catalog.btrim(p_email));
            IF v_email !~ '^[^@]+@[^@]+\\.[^@]+$' THEN
                RAISE EXCEPTION 'invalid email' USING ERRCODE = '22023';
            END IF;

            v_phone := NULLIF(pg_catalog.btrim(COALESCE(p_phone, '')), '');
            IF v_phone IS NOT NULL AND v_phone !~ '^\\+?[0-9]{7,15}$' THEN
                RAISE EXCEPTION 'invalid phone' USING ERRCODE = '22023';
            END IF;

            IF EXISTS (SELECT 1 FROM public.users u WHERE u.email = v_email) THEN
                RETURN QUERY SELECT 'email_taken'::text, NULL::uuid;
                RETURN;
            END IF;

            v_user_id := pg_catalog.gen_random_uuid();

            INSERT INTO public.users (id, email, password_hash, full_name, phone, is_active, is_verified, created_at, updated_at)
            VALUES (v_user_id, v_email, p_password_hash, pg_catalog.btrim(p_full_name), v_phone, true, false, pg_catalog.now(), pg_catalog.now());

            -- audit event: no secret material (only user id + status)
            INSERT INTO public.audit_logs (id, actor_user_id, action, resource_type, resource_id, meta, created_at)
            VALUES (pg_catalog.gen_random_uuid(), v_user_id, 'user.registered', 'user', v_user_id::text, '{}'::jsonb, pg_catalog.now());

            RETURN QUERY SELECT 'ok'::text, v_user_id;
            RETURN;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.auth_register_user(text, text, text, text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.auth_register_user(text, text, text, text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.auth_register_user(text, text, text, text) TO {AUTH_ROLE};"
    )

    # ------------------------------------------------------------------
    # F18 — revoke all sessions + delete context rows
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_revoke_all_sessions(p_user_id uuid)
        RETURNS integer
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
        DECLARE
            v_count integer;
        BEGIN
            IF p_user_id IS NULL THEN
                RAISE EXCEPTION 'invalid user' USING ERRCODE = '22023';
            END IF;

            WITH revoked AS (
                UPDATE public.auth_sessions s
                SET revoked_at = pg_catalog.now()
                WHERE s.user_id = p_user_id AND s.revoked_at IS NULL
                RETURNING s.id
            )
            SELECT count(*) INTO v_count FROM revoked;

            DELETE FROM app_private.auth_session_context c
            WHERE c.session_id IN (SELECT s.id FROM public.auth_sessions s WHERE s.user_id = p_user_id);

            -- audit
            INSERT INTO public.audit_logs (id, actor_user_id, action, resource_type, resource_id, meta, created_at)
            VALUES (pg_catalog.gen_random_uuid(), p_user_id, 'sessions.revoked_all', 'user', p_user_id::text, '{}'::jsonb, pg_catalog.now());

            RETURN v_count;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.auth_revoke_all_sessions(uuid) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.auth_revoke_all_sessions(uuid) FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION app.auth_revoke_all_sessions(uuid) TO {AUTH_ROLE};")

    # ------------------------------------------------------------------
    # F17 — consume email verification token (single-use)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_consume_verify_token(p_token_hash text)
        RETURNS TABLE (user_id uuid, status text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_token public.auth_tokens%ROWTYPE;
            v_user_id uuid;
        BEGIN
            IF p_token_hash IS NULL THEN
                RAISE EXCEPTION 'invalid token' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_token
            FROM public.auth_tokens t
            WHERE t.token_hash = p_token_hash
            FOR UPDATE;

            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            IF v_token.purpose <> 'email_verification' THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            IF v_token.used_at IS NOT NULL THEN
                RETURN QUERY SELECT v_token.user_id, 'reused'::text;
                RETURN;
            END IF;

            IF v_token.expires_at <= pg_catalog.now() THEN
                RETURN QUERY SELECT v_token.user_id, 'expired'::text;
                RETURN;
            END IF;

            -- mark used
            UPDATE public.auth_tokens t
            SET used_at = pg_catalog.now()
            WHERE t.id = v_token.id;

            -- verify user
            UPDATE public.users u
            SET is_verified = true, updated_at = pg_catalog.now()
            WHERE u.id = v_token.user_id;

            v_user_id := v_token.user_id;

            -- audit
            INSERT INTO public.audit_logs (id, actor_user_id, action, resource_type, resource_id, meta, created_at)
            VALUES (pg_catalog.gen_random_uuid(), v_user_id, 'email.verified', 'user', v_user_id::text, '{}'::jsonb, pg_catalog.now());

            RETURN QUERY SELECT v_user_id, 'ok'::text;
            RETURN;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.auth_consume_verify_token(text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.auth_consume_verify_token(text) FROM PUBLIC;")
    op.execute(f"GRANT EXECUTE ON FUNCTION app.auth_consume_verify_token(text) TO {AUTH_ROLE};")

    # ------------------------------------------------------------------
    # F16 — consume password-reset token, update password, revoke all sessions
    # ------------------------------------------------------------------
    # F16/F17 must advance ``users.updated_at``. The definer holds only the
    # minimum column privileges (design §7.3), so extend the existing
    # column-scoped UPDATE grant by the audit timestamp it needs.
    op.execute(f"GRANT UPDATE (updated_at) ON public.users TO {DEFINER};")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_consume_reset_token(
            p_token_hash text,
            p_new_password_hash text
        )
        RETURNS TABLE (user_id uuid, status text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public, app_private
        AS $$
        DECLARE
            v_token public.auth_tokens%ROWTYPE;
            v_token_id uuid;
            v_user_id uuid;
        BEGIN
            IF p_token_hash IS NULL OR p_new_password_hash IS NULL THEN
                RAISE EXCEPTION 'invalid reset request' USING ERRCODE = '22023';
            END IF;

            -- Read token (no lock) only to discover the owning user. Nothing
            -- from this read is trusted after the locks below are acquired.
            SELECT * INTO v_token
            FROM public.auth_tokens t
            WHERE t.token_hash = p_token_hash;

            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            IF v_token.purpose <> 'password_reset' THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            v_token_id := v_token.id;
            v_user_id := v_token.user_id;

            -- Approved lock order: the user row first, then the token row.
            -- The user lock serializes every reset attempt for this account,
            -- including attempts that present different sibling tokens.
            PERFORM 1
            FROM public.users u
            WHERE u.id = v_user_id
            FOR UPDATE;
            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            SELECT * INTO v_token
            FROM public.auth_tokens t
            WHERE t.id = v_token_id
            FOR UPDATE;
            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            -- Revalidate every security-relevant field after the locks. A
            -- concurrent writer could have changed or replaced the row between
            -- the unlocked read and the lock acquisition.
            IF v_token.id <> v_token_id
               OR v_token.user_id <> v_user_id
               OR v_token.token_hash <> p_token_hash
               OR v_token.purpose <> 'password_reset'
            THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            IF v_token.used_at IS NOT NULL THEN
                RETURN QUERY SELECT v_user_id, 'reused'::text;
                RETURN;
            END IF;

            IF v_token.expires_at <= pg_catalog.now() THEN
                RETURN QUERY SELECT v_user_id, 'expired'::text;
                RETURN;
            END IF;

            -- mark token used
            UPDATE public.auth_tokens t
            SET used_at = pg_catalog.now()
            WHERE t.id = v_token_id;

            -- invalidate sibling reset tokens
            UPDATE public.auth_tokens t
            SET used_at = pg_catalog.now()
            WHERE t.user_id = v_user_id
              AND t.purpose = 'password_reset'
              AND t.id <> v_token_id
              AND t.used_at IS NULL;

            -- update password
            UPDATE public.users u
            SET password_hash = p_new_password_hash, updated_at = pg_catalog.now()
            WHERE u.id = v_user_id;

            -- revoke all sessions + delete context rows (F18)
            PERFORM app.auth_revoke_all_sessions(v_user_id);

            -- audit
            INSERT INTO public.audit_logs (id, actor_user_id, action, resource_type, resource_id, meta, created_at)
            VALUES (pg_catalog.gen_random_uuid(), v_user_id, 'password.reset', 'user', v_user_id::text, '{}'::jsonb, pg_catalog.now());

            RETURN QUERY SELECT v_user_id, 'ok'::text;
            RETURN;
        END;
        $$;
        """
    )
    op.execute(f"ALTER FUNCTION app.auth_consume_reset_token(text, text) OWNER TO {DEFINER};")
    op.execute("REVOKE ALL ON FUNCTION app.auth_consume_reset_token(text, text) FROM PUBLIC;")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION app.auth_consume_reset_token(text, text) TO {AUTH_ROLE};"
    )


def downgrade() -> None:
    # Fail-closed: drop all OD-10/F25 functions. No-op restoration of runtime DML.
    op.execute("DROP FUNCTION IF EXISTS app.auth_consume_reset_token(text, text);")
    op.execute("DROP FUNCTION IF EXISTS app.auth_consume_verify_token(text);")
    op.execute("DROP FUNCTION IF EXISTS app.auth_revoke_all_sessions(uuid);")
    op.execute("DROP FUNCTION IF EXISTS app.auth_register_user(text, text, text, text);")
    op.execute("DROP FUNCTION IF EXISTS app.auth_issue_token(uuid, text, text, timestamptz);")
