"""sr02_phase0_01_audit_and_platform_cleanup

Revision ID: c2e8b47f1a63
Revises: b1d4f6a90c72
Create Date: 2026-10-31 00:00:00.000000

SR-02 Phase 0, slice 0.1 (decision brief items SR-02a + R14). Three tightly
coupled changes, all on the same trust boundary:

  1. ``audit_isolation`` on ``public.audit_logs`` becomes clinic-only. The
     caller-side ``platform_admins`` lookup and the self/platform branch are
     removed from both ``USING`` and ``WITH CHECK``. Every current runtime
     audit write passes a non-null clinic id, so no legitimate write is lost;
     F15 writes as the definer. A "null clinic + self" branch is deliberately
     not used because it would widen insert ability to any authenticated
     caller.
  2. ``platform_admin_read_self`` is dropped from ``public.platform_admins``.
  3. ``SELECT`` on ``public.platform_admins`` is revoked from
     ``clinicflow_app``. Runtime inherits through its membership, so this
     removes the caller-side platform-admin UUID oracle.

Not touched: every other policy, grant, role, membership, function, ownership,
RLS enable/force flag, and the runtime login role attributes from slice 0A.

Downgrade restores exactly the two original policy texts and the SELECT grant
(see ``ec102d445fbc`` and ``b4e7c2a91d38``). It does not touch any other object.

Review record: docs/security/SR02_PHASE0_SLICE_0_1.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §3.4.2.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c2e8b47f1a63"
down_revision: str | None = "b1d4f6a90c72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "clinicflow_app"

# Original text from ec102d445fbc (audit_isolation) and b4e7c2a91d38
# (platform_admin_read_self). Restored verbatim by downgrade().
ORIGINAL_AUDIT_POLICY = """
    CREATE POLICY audit_isolation ON audit_logs
        FOR ALL
        TO clinicflow_app
        USING (
            (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
            OR (
                actor_user_id = app.current_user_id()
                AND app.current_user_id() IS NOT NULL
                AND EXISTS (
                    SELECT 1 FROM platform_admins pa
                    WHERE pa.user_id = app.current_user_id()
                )
            )
        )
        WITH CHECK (
            clinic_id = app.current_clinic_id()
            OR (
                actor_user_id = app.current_user_id()
                AND EXISTS (
                    SELECT 1 FROM platform_admins pa
                    WHERE pa.user_id = app.current_user_id()
                )
            )
        );
"""

ORIGINAL_PLATFORM_POLICY = """
    CREATE POLICY platform_admin_read_self ON platform_admins
        FOR SELECT
        TO clinicflow_app
        USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
"""

CLINIC_ONLY_AUDIT_POLICY = """
    CREATE POLICY audit_isolation ON audit_logs
        FOR ALL
        TO clinicflow_app
        USING (
            clinic_id = app.current_clinic_id()
            AND app.current_clinic_id() IS NOT NULL
        )
        WITH CHECK (
            clinic_id = app.current_clinic_id()
            AND app.current_clinic_id() IS NOT NULL
        );
"""


def _policy_definition(table: str, policy: str) -> tuple[str, str] | None:
    row = op.get_bind().execute(
        sa.text(
            """
            SELECT pg_get_expr(polqual, polrelid),
                   pg_get_expr(polwithcheck, polrelid)
            FROM pg_policy p
            JOIN pg_class c ON c.oid = p.polrelid
            WHERE c.relname = :table AND p.polname = :policy
            """
        ),
        {"table": table, "policy": policy},
    ).fetchone()
    if row is None:
        return None
    return (row[0] or "", row[1] or "")


def _app_has_select_on_platform_admins() -> bool:
    return bool(
        op.get_bind().execute(
            sa.text(
                "SELECT has_table_privilege(:role, 'public.platform_admins', 'SELECT')"
            ),
            {"role": APP_ROLE},
        ).scalar()
    )


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_isolation ON public.audit_logs;")
    op.execute(CLINIC_ONLY_AUDIT_POLICY)

    op.execute(
        "REVOKE SELECT ON public.platform_admins FROM clinicflow_app;"
    )
    op.execute(
        "DROP POLICY IF EXISTS platform_admin_read_self ON public.platform_admins;"
    )

    # Fail loudly if the intended state was not reached. This keeps a partial
    # apply from silently leaving the caller-side platform oracle in place.
    audit = _policy_definition("audit_logs", "audit_isolation")
    if audit is None:
        raise RuntimeError("audit_isolation policy is missing after upgrade")
    if "platform_admins" in " ".join(audit).lower():
        raise RuntimeError(
            "audit_isolation still references platform_admins after upgrade"
        )
    if _policy_definition("platform_admins", "platform_admin_read_self") is not None:
        raise RuntimeError(
            "platform_admin_read_self still exists after upgrade"
        )
    if _app_has_select_on_platform_admins():
        raise RuntimeError(
            "clinicflow_app still has SELECT on platform_admins after upgrade"
        )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_isolation ON public.audit_logs;")
    op.execute(ORIGINAL_AUDIT_POLICY)

    op.execute("GRANT SELECT ON public.platform_admins TO clinicflow_app;")
    op.execute(
        "DROP POLICY IF EXISTS platform_admin_read_self ON public.platform_admins;"
    )
    op.execute(ORIGINAL_PLATFORM_POLICY)
