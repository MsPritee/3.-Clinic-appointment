"""sr02_phase1_n7b_revoke_runtime_auth_rotate_session_execute

Revision ID: f0a7c3b91e43
Revises: f0a7c3b91e42
Create Date: 2026-11-15 00:00:00.000000

AF-15-adjacent N7 remediation (IR-12 N7 closure set, N7b): revoke the runtime
principal's direct ``EXECUTE`` access to the ``app.auth_rotate_session`` SECURITY
DEFINER function (F7 — refresh-token rotation with reuse detection).

Background (design O2 / D-01; design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D
section 4 and the F7 privilege row):

* Phase 1 design assigns ``app.auth_rotate_session`` (F7) to the authentication
  security boundary: the function is ``SECURITY DEFINER`` owned by
  ``clinicflow_definer`` with a pinned ``search_path``, and its ``EXECUTE`` grant
  must be exclusive to the dedicated ``clinicflow_auth`` credential
  (design privilege row: ``F7 | app.auth_rotate_session(...) | clinicflow_app |
  **clinicflow_auth only**).
* The Stage 4a privilege migration granted ``EXECUTE`` on the F7 signature to the
  runtime-inheriting ``clinicflow_app`` role, which left the runtime principal
  (``clinicflow_rls_runtime`` via inheritance) able to rotate refresh sessions —
  the account-takeover design path the N7 gate expects to be denied with SQLSTATE
  ``42501``.
* This migration closes N7b by revoking ``EXECUTE`` on the exact F7 signature from
  the runtime-inheriting ``clinicflow_app`` role, from the dedicated restricted
  runtime role ``clinicflow_rls_runtime``, and from ``PUBLIC``, then granting
  ``EXECUTE`` to the authorized authentication principal ``clinicflow_auth``.

Safety notes:

* Only the ``app.auth_rotate_session`` function ``EXECUTE`` privilege is revoked
  and re-scoped; no function signature, body, owner or SECURITY DEFINER
  configuration is changed.
* The authorized authentication path (``clinicflow_auth`` executing F7) is
  preserved and is additionally granted here.
* Design remediation section 11.6: the downgrade must not restore a prohibited
  runtime ``EXECUTE`` privilege on the F7 function; the downgrade is therefore
  intentionally a no-op.
"""

# ruff: noqa: E501  # SQL statements may exceed line length

from collections.abc import Sequence

from alembic import op

revision: str = "f0a7c3b91e43"
down_revision: str | None = "f0a7c3b91e42"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text) FROM clinicflow_app;"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text) FROM clinicflow_rls_runtime;"
    )
    op.execute(
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text) FROM public;"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text) TO clinicflow_auth;"
    )


def downgrade() -> None:
    # Design remediation SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 and the
    # fail-closed posture forbid restoring a runtime EXECUTE privilege on the F7
    # function; the downgrade is therefore intentionally a no-op.
    pass
