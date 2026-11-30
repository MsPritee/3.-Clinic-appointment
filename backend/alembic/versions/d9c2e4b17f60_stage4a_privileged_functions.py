"""stage4a_privileged_functions

Revision ID: d9c2e4b17f60
Revises: b4e7c2a91d38
Create Date: 2026-10-28 00:00:00.000000

Stage 4a of the RLS hardening: a dedicated, non-login definer role and the
first slice of narrowly scoped privileged functions.

Review record: docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md
(§§7.1a, 7.2, 7.3, 8, 15, 16, 17).

Objects created
  * role clinicflow_definer: NOLOGIN, NOSUPERUSER, BYPASSRLS, NOCREATEROLE,
    NOCREATEDB, NOINHERIT, owns no tables, member of nothing.
  * F1  app.auth_credential_for_login(text)
  * F2  app.auth_record_login(uuid)
  * F7  app.auth_rotate_session(text, text, timestamptz, text, text)
  * F8  app.auth_revoke_session(text)
  * F10 app.public_active_clinic_by_slug(text)
  * F10b app.public_clinic_profile(text)          (added in-review for /public/*)
  * F10c app.public_clinic_directory()            (added in-review for /public/*)
  * F11 app.is_platform_admin()
  * F12 app.assert_platform_admin()
  * F13 app.platform_clinic_overview(timestamptz)
  * F14 app.platform_stats(timestamptz)
  * F15 app.platform_set_clinic_status(uuid, text, text)

Runtime DML revoked from clinicflow_app (design §17.4)
  R1 DELETE users
  R2 INSERT, DELETE clinics
  R3 INSERT, UPDATE, DELETE platform_admins
  R4 DELETE auth_sessions
  R5 DELETE auth_tokens
  R6 DELETE notification_outbox
  R7 UPDATE, DELETE notifications
  R8 UPDATE, DELETE audit_logs

R14 (``SELECT ON platform_admins``) is deliberately **not** applied: the
``audit_isolation`` policy on ``audit_logs`` evaluates
``EXISTS (SELECT 1 FROM platform_admins ...)`` with the caller's privileges, so
revoking SELECT breaks every audit_logs write and read. Deferred pending a
reviewed policy decoupling; recorded in the Stage 4a report.

Not in this slice: F3, F5, F6, F9, F16, F17, F18, FORCE ROW LEVEL SECURITY,
worker role, outbox schema changes.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "d9c2e4b17f60"
down_revision: str | None = "b4e7c2a91d38"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


DEFINER = "clinicflow_definer"
APP_ROLE = "clinicflow_app"

FUNCTION_SIGNATURES = [
    "app.auth_credential_for_login(text)",
    "app.auth_record_login(uuid)",
    "app.auth_rotate_session(text, text, timestamptz, text, text)",
    "app.auth_revoke_session(text)",
    "app.public_active_clinic_by_slug(text)",
    "app.public_clinic_profile(text)",
    "app.public_clinic_directory()",
    "app.is_platform_admin()",
    "app.assert_platform_admin()",
    "app.platform_clinic_overview(timestamptz)",
    "app.platform_stats(timestamptz)",
    "app.platform_set_clinic_status(uuid, text, text)",
]


def _create_functions() -> None:
    # ------------------------------------------------------------------
    # F1 - credential material for one password check (design §5.3)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_credential_for_login(p_email text)
        RETURNS TABLE (
            user_id uuid,
            password_hash text,
            is_active boolean,
            is_verified boolean
        )
        LANGUAGE sql
        STABLE
        STRICT
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT u.id, u.password_hash, u.is_active, u.is_verified
            FROM public.users u
            WHERE u.email = pg_catalog.lower(pg_catalog.btrim(p_email));
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F2 - record a successful login without exposing the guard GUC
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_record_login(p_user_id uuid)
        RETURNS void
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            UPDATE public.users
            SET last_login_at = pg_catalog.now()
            WHERE id = p_user_id AND is_active;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F7 - refresh-token rotation with reuse detection
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.auth_rotate_session(
            p_token_hash text,
            p_new_token_hash text,
            p_new_expires_at timestamptz,
            p_user_agent text,
            p_ip text
        )
        RETURNS TABLE (user_id uuid, status text)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_session public.auth_sessions%ROWTYPE;
            v_active boolean;
        BEGIN
            IF p_new_expires_at IS NULL
                OR p_new_expires_at <= pg_catalog.now()
                OR p_new_expires_at > pg_catalog.now() + interval '90 days'
            THEN
                RAISE EXCEPTION 'invalid session expiry' USING ERRCODE = '22023';
            END IF;

            SELECT * INTO v_session
            FROM public.auth_sessions s
            WHERE s.token_hash = p_token_hash
            FOR UPDATE;

            IF NOT FOUND THEN
                RETURN QUERY SELECT NULL::uuid, 'invalid'::text;
                RETURN;
            END IF;

            IF v_session.revoked_at IS NOT NULL THEN
                UPDATE public.auth_sessions s
                SET revoked_at = pg_catalog.now()
                WHERE s.user_id = v_session.user_id AND s.revoked_at IS NULL;
                RETURN QUERY SELECT v_session.user_id, 'reused'::text;
                RETURN;
            END IF;

            SELECT u.is_active INTO v_active
            FROM public.users u
            WHERE u.id = v_session.user_id;

            IF NOT coalesce(v_active, false) THEN
                RETURN QUERY SELECT v_session.user_id, 'disabled'::text;
                RETURN;
            END IF;

            IF v_session.expires_at <= pg_catalog.now() THEN
                RETURN QUERY SELECT v_session.user_id, 'expired'::text;
                RETURN;
            END IF;

            UPDATE public.auth_sessions s
            SET revoked_at = pg_catalog.now()
            WHERE s.id = v_session.id;

            INSERT INTO public.auth_sessions (
                id, user_id, token_hash, expires_at, user_agent, ip_address, created_at
            )
            VALUES (
                pg_catalog.gen_random_uuid(),
                v_session.user_id,
                p_new_token_hash,
                p_new_expires_at,
                NULLIF(pg_catalog.left(p_user_agent, 512), ''),
                NULLIF(pg_catalog.left(p_ip, 64), ''),
                pg_catalog.now()
            );

            RETURN QUERY SELECT v_session.user_id, 'ok'::text;
        END;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F8 - logout without identity context
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # F10 - active clinic resolution by slug (six columns only)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.public_active_clinic_by_slug(p_slug text)
        RETURNS TABLE (
            id uuid,
            name text,
            slug text,
            timezone text,
            currency text,
            status text
        )
        LANGUAGE sql
        STABLE
        STRICT
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT c.id, c.name, c.slug, c.timezone, c.currency, c.status::text
            FROM public.clinics c
            WHERE c.slug = p_slug AND c.status = 'active';
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F10b - public clinic profile (in-review addition, read-only)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.public_clinic_profile(p_slug text)
        RETURNS TABLE (
            id uuid,
            name text,
            slug text,
            timezone text,
            currency text,
            phone text,
            email text,
            address text,
            about text,
            brand_color text
        )
        LANGUAGE sql
        STABLE
        STRICT
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT c.id, c.name, c.slug, c.timezone, c.currency,
                   c.phone, c.email, c.address, c.about, c.brand_color
            FROM public.clinics c
            WHERE c.slug = p_slug AND c.status = 'active';
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F10c - public directory with active doctor/service counts
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.public_clinic_directory()
        RETURNS TABLE (
            id uuid,
            name text,
            slug text,
            timezone text,
            currency text,
            phone text,
            address text,
            about text,
            brand_color text,
            doctors_count bigint,
            services_count bigint
        )
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
            SELECT c.id, c.name, c.slug, c.timezone, c.currency,
                   c.phone, c.address, c.about, c.brand_color,
                   (SELECT count(*) FROM public.doctors d
                     WHERE d.clinic_id = c.id AND d.is_active),
                   (SELECT count(*) FROM public.services s
                     WHERE s.clinic_id = c.id AND s.is_active)
            FROM public.clinics c
            WHERE c.status = 'active'
            ORDER BY c.name;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F11 - is the current context user a platform admin?
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # F12 - assert platform-admin status before any data query
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.assert_platform_admin()
        RETURNS void
        LANGUAGE plpgsql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF NOT app.is_platform_admin() THEN
                RAISE EXCEPTION 'platform administrator access is required'
                    USING ERRCODE = '42501';
            END IF;
        END;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F13 - platform clinic overview (aggregates only)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.platform_clinic_overview(p_since timestamptz)
        RETURNS TABLE (
            id uuid,
            name text,
            slug text,
            status text,
            timezone text,
            currency text,
            created_at timestamptz,
            doctors_count bigint,
            patients_count bigint,
            appointments_30d bigint,
            last_appointment_at timestamptz
        )
        LANGUAGE plpgsql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_since timestamptz := coalesce(p_since, pg_catalog.now() - interval '30 days');
        BEGIN
            IF NOT app.is_platform_admin() THEN
                RETURN;
            END IF;

            RETURN QUERY
                SELECT c.id,
                       c.name::text,
                       c.slug::text,
                       c.status::text,
                       c.timezone::text,
                       c.currency::text,
                       c.created_at,
                       (SELECT count(*) FROM public.doctors d WHERE d.clinic_id = c.id),
                       (SELECT count(*) FROM public.patients p WHERE p.clinic_id = c.id),
                       (SELECT count(*) FROM public.appointments a
                         WHERE a.clinic_id = c.id AND a.created_at >= v_since),
                       (SELECT max(a.created_at) FROM public.appointments a
                         WHERE a.clinic_id = c.id)
                FROM public.clinics c
                ORDER BY c.created_at DESC;
        END;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F14 - platform totals (no row-level tenant data)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.platform_stats(p_since timestamptz)
        RETURNS TABLE (
            clinics_total bigint,
            clinics_active bigint,
            clinics_suspended bigint,
            doctors_total bigint,
            patients_total bigint,
            appointments_30d bigint,
            collections_30d_minor bigint
        )
        LANGUAGE plpgsql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_since timestamptz := coalesce(p_since, pg_catalog.now() - interval '30 days');
        BEGIN
            IF NOT app.is_platform_admin() THEN
                RETURN;
            END IF;

            RETURN QUERY
                SELECT (SELECT count(*) FROM public.clinics),
                       (SELECT count(*) FROM public.clinics WHERE status = 'active'),
                       (SELECT count(*) FROM public.clinics WHERE status = 'suspended'),
                       (SELECT count(*) FROM public.doctors),
                       (SELECT count(*) FROM public.patients),
                       (SELECT count(*) FROM public.appointments a
                         WHERE a.created_at >= v_since),
                       coalesce(
                           (SELECT sum(p.amount_minor) FROM public.payments p
                             WHERE p.paid_at >= v_since), 0)::bigint
                       - coalesce(
                           (SELECT sum(r.amount_minor) FROM public.refunds r
                             WHERE r.refunded_at >= v_since), 0)::bigint;
        END;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # F15 - platform clinic status change (update + notify + audit)
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.platform_set_clinic_status(
            p_clinic_id uuid,
            p_status text,
            p_reason text
        )
        RETURNS TABLE (
            id uuid,
            name text,
            slug text,
            status text,
            timezone text,
            currency text,
            created_at timestamptz,
            doctors_count bigint,
            patients_count bigint,
            appointments_30d bigint,
            last_appointment_at timestamptz
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_reason text;
            v_title text;
            v_body text;
            v_since timestamptz := pg_catalog.now() - interval '30 days';
        BEGIN
            IF NOT app.is_platform_admin() THEN
                RETURN;
            END IF;

            IF p_status IS NULL OR p_status NOT IN ('active', 'suspended') THEN
                RAISE EXCEPTION 'invalid clinic status' USING ERRCODE = '22023';
            END IF;

            v_reason := NULLIF(pg_catalog.left(pg_catalog.btrim(coalesce(p_reason, '')), 500), '');

            PERFORM 1 FROM public.clinics c WHERE c.id = p_clinic_id FOR UPDATE;
            IF NOT FOUND THEN
                RETURN;
            END IF;

            UPDATE public.clinics c
            SET status = p_status
            WHERE c.id = p_clinic_id;

            v_title := CASE
                WHEN p_status = 'suspended' THEN 'Clinic access suspended'
                ELSE 'Clinic access restored'
            END;
            v_body := coalesce(
                v_reason,
                CASE
                    WHEN p_status = 'suspended' THEN
                        'Contact ClinicFlow support if you need help.'
                    ELSE
                        'Your clinic workspace is active again.'
                END
            );

            INSERT INTO public.notifications (
                id, user_id, clinic_id, type, title, body, read_at, created_at
            )
            SELECT pg_catalog.gen_random_uuid(),
                   cm.user_id,
                   p_clinic_id,
                   'system',
                   v_title,
                   v_body,
                   NULL,
                   pg_catalog.now()
            FROM public.clinic_memberships cm
            WHERE cm.clinic_id = p_clinic_id
              AND cm.role = 'clinic_admin'
              AND cm.status = 'active';

            INSERT INTO public.audit_logs (
                id, clinic_id, actor_user_id, action, resource_type,
                resource_id, meta, request_id, created_at
            )
            VALUES (
                pg_catalog.gen_random_uuid(),
                p_clinic_id,
                app.current_user_id(),
                'platform.clinic_status_changed',
                'clinic',
                p_clinic_id::text,
                pg_catalog.jsonb_build_object('status', p_status, 'reason', v_reason),
                NULL,
                pg_catalog.now()
            );

            RETURN QUERY
                SELECT c.id,
                       c.name::text,
                       c.slug::text,
                       c.status::text,
                       c.timezone::text,
                       c.currency::text,
                       c.created_at,
                       (SELECT count(*) FROM public.doctors d WHERE d.clinic_id = c.id),
                       (SELECT count(*) FROM public.patients p WHERE p.clinic_id = c.id),
                       (SELECT count(*) FROM public.appointments a
                         WHERE a.clinic_id = c.id AND a.created_at >= v_since),
                       (SELECT max(a.created_at) FROM public.appointments a
                         WHERE a.clinic_id = c.id)
                FROM public.clinics c
                WHERE c.id = p_clinic_id;
        END;
        $$;
        """
    )


def _grant_and_own_functions() -> None:
    for signature in FUNCTION_SIGNATURES:
        op.execute(f"ALTER FUNCTION {signature} OWNER TO {DEFINER};")
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC;")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {APP_ROLE};")


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. Dedicated definer role (never a connection identity).
    # ------------------------------------------------------------------
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = '{DEFINER}') THEN
                CREATE ROLE {DEFINER} NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT;
            END IF;
        END
        $$;
        """
    )
    op.execute(
        f"ALTER ROLE {DEFINER} NOLOGIN NOSUPERUSER BYPASSRLS NOCREATEROLE NOCREATEDB NOINHERIT;"
    )

    op.execute(f"GRANT USAGE ON SCHEMA public TO {DEFINER};")
    op.execute(f"GRANT USAGE, CREATE ON SCHEMA app TO {DEFINER};")

    # ------------------------------------------------------------------
    # 2. Column-scoped table privileges (design §7.3).
    #
    # BYPASSRLS bypasses policies, not privileges. The definer gets the
    # minimum columns each function reads or writes, plus the public profile
    # columns required by the in-review F10b/F10c.
    # ------------------------------------------------------------------
    op.execute(
        f"GRANT SELECT (id, email, password_hash, full_name, phone, is_active, is_verified) "
        f"ON users TO {DEFINER};"
    )
    op.execute(
        f"GRANT INSERT (id, email, password_hash, full_name, phone, is_active, is_verified, "
        f"created_at, updated_at) ON users TO {DEFINER};"
    )
    op.execute(
        f"GRANT UPDATE (last_login_at, password_hash, is_verified) ON users TO {DEFINER};"
    )

    op.execute(
        f"GRANT SELECT (id, user_id, token_hash, expires_at, revoked_at, user_agent, "
        f"ip_address, created_at), INSERT, UPDATE ON auth_sessions TO {DEFINER};"
    )
    op.execute(
        f"GRANT SELECT (id, user_id, purpose, token_hash, expires_at, used_at, created_at), "
        f"INSERT, UPDATE ON auth_tokens TO {DEFINER};"
    )

    # F11/F12/F13/F14/F15 derive platform-admin status from this table. The
    # runtime role keeps its read-self grant (R14 is deferred); the definer only
    # ever reads user_id.
    op.execute(f"GRANT SELECT (user_id) ON platform_admins TO {DEFINER};")

    op.execute(
        f"GRANT SELECT (id, name, slug, status, timezone, currency, created_at, "
        f"phone, email, address, about, brand_color) ON clinics TO {DEFINER};"
    )
    op.execute(f"GRANT UPDATE (status) ON clinics TO {DEFINER};")

    op.execute(
        f"GRANT SELECT (user_id, clinic_id, role, status) ON clinic_memberships TO {DEFINER};"
    )
    op.execute(f"GRANT SELECT (id, clinic_id, is_active) ON doctors TO {DEFINER};")
    op.execute(f"GRANT SELECT (id, clinic_id) ON patients TO {DEFINER};")
    op.execute(f"GRANT SELECT (id, clinic_id, created_at) ON appointments TO {DEFINER};")
    op.execute(f"GRANT SELECT (amount_minor, paid_at) ON payments TO {DEFINER};")
    op.execute(f"GRANT SELECT (amount_minor, refunded_at) ON refunds TO {DEFINER};")
    op.execute(f"GRANT SELECT (id, clinic_id, is_active) ON services TO {DEFINER};")

    op.execute(
        f"GRANT INSERT (id, user_id, clinic_id, type, title, body, read_at, created_at) "
        f"ON notifications TO {DEFINER};"
    )
    op.execute(
        f"GRANT INSERT (id, clinic_id, actor_user_id, action, resource_type, resource_id, "
        f"meta, request_id, created_at) ON audit_logs TO {DEFINER};"
    )
    op.execute(
        f"GRANT INSERT (id, clinic_id, kind, recipient_email, subject, body, scheduled_at, "
        f"status, attempts, last_error, dedupe_key, sent_at, created_at) "
        f"ON notification_outbox TO {DEFINER};"
    )

    # IR-08 / design §14.4-§14.5 (F22 write set): the definer is the only writer
    # for public booking. Grants are column-scoped and least-privilege only.
    op.execute(
        f"GRANT SELECT (id, clinic_id, patient_number, full_name, phone, email, is_active, "
        f"created_at), INSERT (id, clinic_id, patient_number, full_name, phone, email, is_active, "
        f"created_at) ON patients TO {DEFINER};"
    )
    op.execute(
        f"GRANT SELECT (clinic_id, doctor_id, occupied_start_at, occupied_end_at, status, source) "
        f"ON appointments TO {DEFINER};"
    )
    op.execute(
        f"GRANT INSERT (id, clinic_id, branch_id, patient_id, doctor_id, service_id, reference, "
        f"start_at, end_at, occupied_start_at, occupied_end_at, status, source, fee_minor, currency, "
        f"created_by_user_id) ON appointments TO {DEFINER};"
    )
    op.execute(
        f"GRANT INSERT (id, clinic_id, appointment_id, from_status, to_status, actor_user_id, "
        f"reason, created_at) ON appointment_status_history TO {DEFINER};"
    )

    # ------------------------------------------------------------------
    # 3. Functions, owner, and ACL.
    # ------------------------------------------------------------------
    _create_functions()
    _grant_and_own_functions()

    # ------------------------------------------------------------------
    # 4. Guard trigger: the definer may write exactly the auth columns.
    #
    # The function owner has BYPASSRLS, which already satisfies the generic
    # bypass branch; this branch narrows it to the three reviewed columns so a
    # future definer function cannot silently rewrite identity or activation.
    # ------------------------------------------------------------------
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.guard_user_security_columns()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF current_user = 'clinicflow_definer' THEN
                IF NEW.id IS DISTINCT FROM OLD.id
                    OR NEW.email IS DISTINCT FROM OLD.email
                    OR NEW.is_active IS DISTINCT FROM OLD.is_active
                THEN
                    RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                        USING ERRCODE = '42501',
                              HINT = 'Use a reviewed authentication/administration flow.';
                END IF;
                RETURN NEW;
            END IF;

            IF (
                SELECT r.rolsuper OR r.rolbypassrls
                FROM pg_catalog.pg_roles r
                WHERE r.rolname = current_user
            ) THEN
                RETURN NEW;
            END IF;

            IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on' THEN
                RETURN NEW;
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.email IS DISTINCT FROM OLD.email
                OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
                OR NEW.is_active IS DISTINCT FROM OLD.is_active
                OR NEW.is_verified IS DISTINCT FROM OLD.is_verified
                OR NEW.last_login_at IS DISTINCT FROM OLD.last_login_at
            THEN
                RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                    USING ERRCODE = '42501',
                          HINT = 'Use a reviewed authentication/administration flow.';
            END IF;

            RETURN NEW;
        END;
        $$;
        """
    )

    # ------------------------------------------------------------------
    # 5. Runtime DML revokes R1-R8 (design §17.4). R14 is deferred.
    # ------------------------------------------------------------------
    op.execute("REVOKE DELETE ON users FROM clinicflow_app;")
    op.execute("REVOKE INSERT, DELETE ON clinics FROM clinicflow_app;")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON platform_admins FROM clinicflow_app;")
    op.execute("REVOKE DELETE ON auth_sessions FROM clinicflow_app;")
    op.execute("REVOKE DELETE ON auth_tokens FROM clinicflow_app;")
    op.execute("REVOKE DELETE ON notification_outbox FROM clinicflow_app;")
    op.execute("REVOKE UPDATE, DELETE ON notifications FROM clinicflow_app;")
    op.execute("REVOKE UPDATE, DELETE ON audit_logs FROM clinicflow_app;")

    # ------------------------------------------------------------------
    # 6. Fail the migration if ownership, ACL, or role attributes drift.
    # ------------------------------------------------------------------
    op.execute(
        f"""
        DO $$
        DECLARE
            v_bad integer;
        BEGIN
            SELECT count(*) INTO v_bad
            FROM pg_catalog.pg_proc p
            JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
            JOIN pg_catalog.pg_roles r ON r.oid = p.proowner
            WHERE n.nspname = 'app'
              AND p.proname IN (
                  'auth_credential_for_login', 'auth_record_login',
                  'auth_rotate_session', 'auth_revoke_session',
                  'public_active_clinic_by_slug', 'public_clinic_profile',
                  'public_clinic_directory', 'is_platform_admin',
                  'assert_platform_admin', 'platform_clinic_overview',
                  'platform_stats', 'platform_set_clinic_status'
              )
              AND (
                  r.rolname <> '{DEFINER}'
                  OR NOT p.prosecdef
                  OR p.proconfig IS NULL
                  OR NOT ('search_path=pg_catalog, public' = ANY (p.proconfig))
                  OR EXISTS (
                      SELECT 1 FROM pg_catalog.aclexplode(p.proacl) a
                      WHERE a.grantee = 0
                  )
                  OR EXISTS (
                      SELECT 1
                      FROM pg_catalog.aclexplode(p.proacl) a
                      JOIN pg_catalog.pg_roles g ON g.oid = a.grantee
                      WHERE a.privilege_type = 'EXECUTE'
                        AND g.rolname NOT IN ('{APP_ROLE}', '{DEFINER}')
                  )
              );

            IF v_bad <> 0 THEN
                RAISE EXCEPTION 'Stage 4a function owner/ACL assertions failed for % function(s)', v_bad;
            END IF;

            IF (SELECT count(*) FROM pg_catalog.pg_proc p
                JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'app'
                  AND p.proname IN (
                      'auth_credential_for_login', 'auth_record_login',
                      'auth_rotate_session', 'auth_revoke_session',
                      'public_active_clinic_by_slug', 'public_clinic_profile',
                      'public_clinic_directory', 'is_platform_admin',
                      'assert_platform_admin', 'platform_clinic_overview',
                      'platform_stats', 'platform_set_clinic_status'
                  )) <> {len(FUNCTION_SIGNATURES)} THEN
                RAISE EXCEPTION 'Stage 4a expected {len(FUNCTION_SIGNATURES)} functions in schema app';
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM pg_catalog.pg_roles r
                WHERE r.rolname = '{DEFINER}'
                  AND NOT r.rolcanlogin
                  AND NOT r.rolsuper
                  AND r.rolbypassrls
                  AND NOT r.rolcreaterole
                  AND NOT r.rolcreatedb
                  AND NOT r.rolinherit
            ) THEN
                RAISE EXCEPTION 'clinicflow_definer role attributes drifted';
            END IF;

            IF EXISTS (
                SELECT 1 FROM pg_catalog.pg_auth_members
                WHERE roleid = '{DEFINER}'::regrole
                   OR member = '{DEFINER}'::regrole
            ) THEN
                RAISE EXCEPTION 'clinicflow_definer must have no role memberships';
            END IF;

            IF EXISTS (
                SELECT 1 FROM pg_catalog.pg_class
                WHERE relowner = '{DEFINER}'::regrole
                  AND relkind IN ('r', 'p', 'v', 'm', 'f')
            ) THEN
                RAISE EXCEPTION 'clinicflow_definer must not own tables';
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    """Restore the Stage 2/3 state.

    The definer role is intentionally left in place (inert: NOLOGIN, no
    memberships, no table ownership). Functions and their grants are removed and
    the R1-R8 grants are restored exactly.
    """
    for signature in reversed(FUNCTION_SIGNATURES):
        op.execute(f"DROP FUNCTION IF EXISTS {signature};")

    # Column-level grants are tracked separately from table-level grants, so
    # both must be revoked before the role is left dormant.
    op.execute(
        """
        DO $$
        DECLARE
            r record;
        BEGIN
            FOR r IN
                SELECT table_name, column_name, privilege_type
                FROM information_schema.column_privileges
                WHERE grantee = 'clinicflow_definer'
                  AND table_schema = 'public'
            LOOP
                EXECUTE format(
                    'REVOKE %s (%I) ON public.%I FROM clinicflow_definer',
                    r.privilege_type, r.column_name, r.table_name
                );
            END LOOP;
        END
        $$;
        """
    )

    op.execute(
        "GRANT DELETE ON users TO clinicflow_app;"
    )
    op.execute(
        "GRANT INSERT, DELETE ON clinics TO clinicflow_app;"
    )
    op.execute(
        "GRANT INSERT, UPDATE, DELETE ON platform_admins TO clinicflow_app;"
    )
    op.execute("GRANT DELETE ON auth_sessions TO clinicflow_app;")
    op.execute("GRANT DELETE ON auth_tokens TO clinicflow_app;")
    op.execute("GRANT DELETE ON notification_outbox TO clinicflow_app;")
    op.execute("GRANT UPDATE, DELETE ON notifications TO clinicflow_app;")
    op.execute("GRANT UPDATE, DELETE ON audit_logs TO clinicflow_app;")

    op.execute("REVOKE ALL ON users FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON auth_sessions FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON auth_tokens FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON platform_admins FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON clinics FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON clinic_memberships FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON doctors FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON patients FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON appointments FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON payments FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON refunds FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON services FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON notifications FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON audit_logs FROM clinicflow_definer;")
    op.execute("REVOKE ALL ON notification_outbox FROM clinicflow_definer;")
    op.execute("REVOKE USAGE, CREATE ON SCHEMA app FROM clinicflow_definer;")
    op.execute("REVOKE USAGE ON SCHEMA public FROM clinicflow_definer;")

    # Restore the Stage 2 trigger body.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.guard_user_security_columns()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF (
                SELECT r.rolsuper OR r.rolbypassrls
                FROM pg_catalog.pg_roles r
                WHERE r.rolname = current_user
            ) THEN
                RETURN NEW;
            END IF;

            IF coalesce(current_setting('app.allow_user_security_update', true), '') = 'on' THEN
                RETURN NEW;
            END IF;

            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.email IS DISTINCT FROM OLD.email
                OR NEW.password_hash IS DISTINCT FROM OLD.password_hash
                OR NEW.is_active IS DISTINCT FROM OLD.is_active
                OR NEW.is_verified IS DISTINCT FROM OLD.is_verified
                OR NEW.last_login_at IS DISTINCT FROM OLD.last_login_at
            THEN
                RAISE EXCEPTION 'Changing security-sensitive user columns is not permitted'
                    USING ERRCODE = '42501',
                          HINT = 'Use a reviewed authentication/administration flow.';
            END IF;

            RETURN NEW;
        END;
        $$;
        """
    )
