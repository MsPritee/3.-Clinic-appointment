"""sr02_phase1_n7a_revoke_runtime_auth_sessions_select

Revision ID: f0a7c3b91e42
Revises: d2e4f7a1b903
Create Date: 2026-11-15 00:00:00.000000

AF-15-adjacent N7 remediation (IR-12 N7 closure set, N7a): revoke the runtime
principal's direct ``SELECT`` access to ``public.auth_sessions``.

Background (design O2 / D-01; design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D
section 4):

* The Phase 0.6 auth session slice (``d2e4f7a1b903``) moved refresh-token session
  creation behind ``app.auth_create_session`` and revoked ``INSERT, UPDATE`` on
  ``public.auth_sessions`` from the runtime-inheriting ``clinicflow_app`` role.
* The ``SELECT`` privilege was never revoked, so the runtime principal retained
  read access to ``auth_sessions`` through inheritance from ``clinicflow_app``
  (design invariant ``MV-4``: runtime must hold no private-table or session
  verifier access; gate row N7a expects ``42501`` for the runtime SELECT).
* This migration closes N7a by revoking ``SELECT`` on ``public.auth_sessions``
  from the runtime-inheriting role and from the dedicated restricted runtime role.

Safety notes:

* Only the ``auth_sessions`` ``SELECT`` privilege is revoked. No broad grant,
  no table-wide revoke of unrelated privileges, and no change to the
  ``SECURITY DEFINER`` authentication functions (F1/F2/F7/F8/F9) or their owner.
* Authentication-function access is preserved: ``clinicflow_definer`` retains its
  column-scoped grants and the dedicated ``clinicflow_auth`` function grants are
  untouched.
* Design section 11.6: the downgrade must not re-grant runtime
  ``auth_sessions``/``auth_tokens`` DML (that would be a security regression and is
  forbidden). The downgrade is therefore intentionally a no-op.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e42"
down_revision: str | None = "d2e4f7a1b903"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("REVOKE SELECT ON public.auth_sessions FROM clinicflow_app;")
    op.execute("REVOKE SELECT ON public.auth_sessions FROM clinicflow_rls_runtime;")


def downgrade() -> None:
    # Design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 forbids
    # re-granting runtime auth_sessions / auth_tokens DML. The downgrade is
    # therefore intentionally non-restrictive for this security-only change.
    pass
