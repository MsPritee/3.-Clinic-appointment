"""a1_public_role_privilege_boundary

Revision ID: a1c0d1000001
Revises: f0a7c3b91e4c
Create Date: 2026-11-19

A1.1 — dedicated, zero-grant public database principal.

This migration adds only the database privilege foundation authorised for A1.1:

* a least-privilege ``clinicflow_public`` role (no memberships, no direct table,
  sequence or function privileges by default);
* an explicit allowlist of three definer operations (public clinic profile,
  public clinic directory and a new public-context wrapper);
* a narrow SECURITY DEFINER wrapper that resolves the slug through the existing
  definer profile function before establishing the existing public ledger context;
* removal of the legacy built-in ``PUBLIC`` EXECUTE grants on the two public
  context functions (application paths use the runtime role, not PUBLIC).

It does NOT switch public routes to the new credential (A1.2), change any RLS
policy to trusted getters (A2), add rate limiting (A1.3) or change readiness
(A1.4). No table owner, grant to clinicflow_app/runtime, or RLS policy is changed.
"""

from __future__ import annotations

import os
import re

from alembic import op

revision: str = "a1c0d1000001"
down_revision: str | None = "f0a7c3b91e4c"
branch_labels: None = None
depends_on: None = None

PUBLIC_ROLE = "clinicflow_public"
_SAFE_PASSWORD = re.compile(r"^[A-Za-z0-9_\-]{16,128}$")


def _public_password() -> str:
    """Read and validate the dedicated credential; never log its value."""
    password = os.environ.get("DATABASE_PUBLIC_PASSWORD", "").strip()
    if not _SAFE_PASSWORD.fullmatch(password):
        raise RuntimeError(
            "DATABASE_PUBLIC_PASSWORD must be 16-128 URL-safe characters "
            "([A-Za-z0-9_-]) for the A1.1 public role migration"
        )
    return password


def upgrade() -> None:
    password = _public_password()

    # Role creation is idempotent: this cluster role outlives individual test DBs.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = '{PUBLIC_ROLE}'
            ) THEN
                CREATE ROLE {PUBLIC_ROLE} LOGIN PASSWORD '{password}'
                    NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
            END IF;
        END
        $$;
        """
    )

    # Deny all direct data access, including anything granted via default privileges.
    for statement in (
        f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {PUBLIC_ROLE}",
        f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {PUBLIC_ROLE}",
        f"REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM {PUBLIC_ROLE}",
        f"REVOKE ALL ON ALL FUNCTIONS IN SCHEMA app FROM {PUBLIC_ROLE}",
        f"REVOKE CREATE ON SCHEMA public, app, app_private FROM {PUBLIC_ROLE}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM {PUBLIC_ROLE}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM {PUBLIC_ROLE}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM {PUBLIC_ROLE}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA app REVOKE ALL ON TABLES FROM {PUBLIC_ROLE}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA app REVOKE ALL ON FUNCTIONS FROM {PUBLIC_ROLE}",
        "REVOKE ALL ON FUNCTION app.begin_public_context(uuid, text) FROM PUBLIC",
        "REVOKE ALL ON FUNCTION app.trusted_context_kind() FROM PUBLIC",
    ):
        op.execute(statement)

    # Schema USAGE and the three-function allowlist are the only grants.
    op.execute(f"GRANT USAGE ON SCHEMA app TO {PUBLIC_ROLE}")
    for signature in (
        "app.public_clinic_profile(text)",
        "app.public_clinic_directory()",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {signature} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {signature} TO {PUBLIC_ROLE}")

    # Narrow public-context wrapper. SECURITY DEFINER with a pinned search path;
    # all calls are schema-qualified and inputs are validated before use.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION app.begin_public_session(
            p_slug text,
            p_nonce text
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $$
        DECLARE
            v_clinic_id uuid;
        BEGIN
            IF p_slug IS NULL OR btrim(p_slug) = '' OR length(btrim(p_slug)) > 120 THEN
                RAISE EXCEPTION 'invalid clinic slug' USING ERRCODE = '22023';
            END IF;
            IF p_nonce IS NULL OR p_nonce !~ '^[A-Za-z0-9_-]{16,64}$' THEN
                RAISE EXCEPTION 'malformed nonce' USING ERRCODE = '22023';
            END IF;

            SELECT c.id INTO v_clinic_id
            FROM app.public_clinic_profile(btrim(p_slug)) AS c;
            IF v_clinic_id IS NULL THEN
                RAISE EXCEPTION 'invalid clinic' USING ERRCODE = '42501';
            END IF;

            PERFORM app.begin_public_context(v_clinic_id, p_nonce);
            RETURN v_clinic_id;
        END;
        $$;
        """
    )
    op.execute(
        "ALTER FUNCTION app.begin_public_session(text, text) OWNER TO clinicflow_definer"
    )
    op.execute("REVOKE ALL ON FUNCTION app.begin_public_session(text, text) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.begin_public_session(text, text) TO clinicflow_public"
    )


def downgrade() -> None:
    # Restore PUBLIC grants that existed before A1.1.
    op.execute("GRANT EXECUTE ON FUNCTION app.begin_public_context(uuid, text) TO PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION app.trusted_context_kind() TO PUBLIC")

    for signature in (
        "app.public_clinic_profile(text)",
        "app.public_clinic_directory()",
        "app.begin_public_session(text, text)",
    ):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {signature} FROM {PUBLIC_ROLE}")

    op.execute("DROP FUNCTION IF EXISTS app.begin_public_session(text, text)")
    op.execute(f"REVOKE USAGE ON SCHEMA app FROM {PUBLIC_ROLE}")
    op.execute(f"DROP ROLE IF EXISTS {PUBLIC_ROLE}")
