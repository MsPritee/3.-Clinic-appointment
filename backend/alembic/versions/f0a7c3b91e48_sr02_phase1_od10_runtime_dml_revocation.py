"""sr02_phase1_od10_runtime_dml_revocation

Revision ID: f0a7c3b91e48
Revises: f0a7c3b91e47
Create Date: 2026-11-15 00:00:00.000000

OD-10 follow-up: revoke runtime direct DML on users and auth_tokens now that
registration and token issuance run through the dedicated authentication
principal (F25, F24). Runtime retains SELECT on users (needed for RLS) but
loses INSERT/UPDATE/DELETE; auth_tokens DML is fully revoked from runtime.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e48"
down_revision: str | None = "f0a7c3b91e47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("REVOKE INSERT ON public.users FROM clinicflow_app, clinicflow_rls_runtime;")
    op.execute(
        "REVOKE INSERT, UPDATE, DELETE ON public.auth_tokens FROM clinicflow_app, clinicflow_rls_runtime, clinicflow_auth, clinicflow_platform, public;"
    )
    # F24/F25/F16/F17/F18 EXECUTE already granted only to clinicflow_auth in
    # f0a7c3b91e47; ensure PUBLIC has no access (defensive).
    for fn in (
        "app.auth_issue_token(uuid, text, text, timestamptz)",
        "app.auth_register_user(text, text, text, text)",
        "app.auth_consume_reset_token(text, text)",
        "app.auth_consume_verify_token(text)",
        "app.auth_revoke_all_sessions(uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC;")


def downgrade() -> None:
    pass
