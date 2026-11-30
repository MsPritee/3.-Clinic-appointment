"""sr02_phase1_n7c_revoke_runtime_auth_lifecycle_execute

Revision ID: f0a7c3b91e44
Revises: f0a7c3b91e43
Create Date: 2026-11-15 00:00:00.000000

AF-15-adjacent N7 remediation (IR-12 N7 closure set, N7c): revoke the runtime
principal's direct ``EXECUTE`` access to the remaining authentication-sensitive
``SECURITY DEFINER`` functions of the refresh-token/session lifecycle.

Background (design O2 / D-01; design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D
appendix C and threat T-01):

* Design O2 (approved) moves ``EXECUTE`` on F1/F2/F7/F8/F9 from ``clinicflow_app``
  (the runtime-inheriting principal) to ``clinicflow_auth`` only, with
  ``clinicflow_definer`` owning the auth functions and the identity getters.
* Phase 1 N7b already moved F7 (``app.auth_rotate_session``) execution to
  ``clinicflow_auth`` (migration ``f0a7c3b91e43``).
* Phase 0.6 already moved F9 (``app.auth_create_session``) execution to
  ``clinicflow_auth`` (migration ``d2e4f7a1b903``).
* F2 (``app.auth_record_login``) and F8 (``app.auth_revoke_session``) were still
  runtime-executable through ``clinicflow_app``; this migration closes those two
  remaining runtime EXECUTE boundaries by moving them to the authorized
  authentication principal ``clinicflow_auth`` only.

Safety notes:

* Only the ``app.auth_record_login`` and ``app.auth_revoke_session`` function
  ``EXECUTE`` privileges are revoked and re-scoped; no function signature, body,
  owner or SECURITY DEFINER configuration is changed.
* F7 and F9 are explicitly left in their approved state (N7b / Phase 0.6) and are
  re-asserted by the focused N7c tests.
* Design remediation section 11.6: the downgrade must not restore a prohibited
  runtime ``EXECUTE`` privilege; the downgrade is therefore intentionally a no-op.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e44"
down_revision: str | None = "f0a7c3b91e43"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # F2 - record last login (auth lifecycle write).
    op.execute("REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_app;")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_rls_runtime;"
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM public;")
    op.execute("GRANT EXECUTE ON FUNCTION app.auth_record_login(uuid) TO clinicflow_auth;")

    # F8 - revoke session (auth lifecycle write).
    op.execute("REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_app;")
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_rls_runtime;"
    )
    op.execute("REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM public;")
    op.execute("GRANT EXECUTE ON FUNCTION app.auth_revoke_session(text) TO clinicflow_auth;")


def downgrade() -> None:
    # Design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 and the
    # fail-closed posture forbid restoring a runtime EXECUTE privilege on the
    # authentication lifecycle functions; the downgrade is therefore a no-op.
    pass
