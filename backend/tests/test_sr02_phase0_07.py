"""SR-02 Phase 0, slice 0.7: negative security-test programme.

Adds the missing negative coverage from the approved SR-02 decision-brief
acceptance matrix that was not yet exercised before this slice, and executes the
negative evidence already delivered by Phases 0.1–0.6.

Added here (missing at the start of Phase 0.7):

* N20 — error responses must not leak internals (SQL, DSN, hash, nonce, token
  material) for failed authentication and denied-context responses.

Already covered by earlier slices (executed again as part of this phase's
negative programme):

* N1 — cross-tenant HTTP access denied (Phase 0 regression evidence);
* N2 — cross-clinic SQL isolation (Phase 0/1 evidence);
* N5 / N6 — platform GUF/function authority (Phase 0.1/0.2);
* N8 — forged session row cannot be used (Phase 0.6);
* N9 — password takeover via guard flag (Phase 0.5);
* N10 — runtime cannot read password hashes (Phase 0.3);
* N17 — membership escalation boundary (Stage 2/Phase 0 programme).

Phase 1-routed negative cases (forged tenant GUC, context proof/ledger, nonce and
expiry proofs, pooled-context proof, clinic-wide patient reads, old-token proof
cutover) are the documented Phase 1 baseline and are **not** implemented here.

Review record: docs/security/SR02_PHASE0_SLICE_0_07.md and
docs/security/SR02_IMPLEMENTATION_DECISION_BRIEF.md §5 (N1–N20, P1–P15).

This phase is testing and documentation only; no application behaviour, schema,
role, grant, or policy was changed here.
"""

import json

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

OWNER = "owner@sunrise.demo"
FORBIDDEN_TOKENS = (
    "psycopg",
    "sqlalchemy",
    "dialect",
    "engine",
    "select ",
    "password_hash",
    "token_hash",
    "nonce",
    "secret",
    "postgres://",
    "clinicflow_rls_test",
)


def _assert_no_internal_leak(payload: str) -> None:
    lowered = payload.lower()
    for token in FORBIDDEN_TOKENS:
        assert token not in lowered, f"error response leaked internal material: {token!r}"


def _clinic_id(db: Session, slug: str) -> str:
    return str(
        db.execute(
            text("SELECT id FROM clinics WHERE slug = :slug"), {"slug": slug}
        ).scalar_one()
    )


class TestErrorResponseHygiene:
    def test_failed_login_error_does_not_leak_internals(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "DefinitelyWrongPass123!"},
        )
        assert response.status_code == 401, response.text
        body = response.json()
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        _assert_no_internal_leak(json.dumps(body))

    def test_wrong_password_error_does_not_leak_internals(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": OWNER, "password": "DefinitelyWrongPass123!"},
        )
        assert response.status_code == 401, response.text
        body = response.json()
        assert body["error"]["code"] == "INVALID_CREDENTIALS"
        _assert_no_internal_leak(json.dumps(body))

    def test_denied_context_error_does_not_leak_internals(
        self, client: TestClient, lakeside_owner: dict, admin_db: Session
    ) -> None:
        # N20: a denied (context/forbidden) error response must not carry SQL,
        # DSN, hash, nonce or other internal material. A Lakeside owner denied
        # access to the Sunrise clinic is used as the denial path.
        denied = client.get(
            f"/api/v1/clinics/{_clinic_id(admin_db, 'sunrise')}/patients",
            headers=lakeside_owner["headers"],
        )
        assert denied.status_code == 403, denied.text
        body = denied.json()
        assert body["error"]["code"] == "FORBIDDEN"
        _assert_no_internal_leak(json.dumps(body))
