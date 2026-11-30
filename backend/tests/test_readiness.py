"""Readiness endpoint integration tests (IR-09 / D-11).

``/api/v1/ready`` is a dependency-readiness probe, distinct from the liveness
``/api/v1/health`` probe. These tests exercise the real disposable database and
simulate database failure through a dependency override.

The public credential and request-context ledger do not exist in this tree yet
(they are owned by IR-01/IR-05-IR-08), so a real deployment must remain
``not_ready`` until those checks can be verified. That is the approved
fail-closed posture, not a test artefact.
"""

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app

VERIFIABLE_CHECKS = ("runtime", "identity", "privileges", "schema", "auth", "platform")
UNVERIFIABLE_CHECKS = ("public", "ledger")


class _DatabaseDownSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def _override_session(session) -> None:
    app.dependency_overrides[get_db] = lambda: session


def _clear_override() -> None:
    app.dependency_overrides.pop(get_db, None)


def test_ready_reports_the_full_contract(client: TestClient) -> None:
    response = client.get("/api/v1/ready")

    assert response.status_code == 503, response.text
    body = response.json()
    assert body["status"] == "not_ready"
    for check in VERIFIABLE_CHECKS:
        assert body["checks"][check] == "ok", (check, body)
    for check in UNVERIFIABLE_CHECKS:
        assert body["checks"][check] == "unavailable", (check, body)

    # The migration identifier, DSN, role name and SQL are not part of the contract.
    assert "version_num" not in response.text
    assert "postgresql" not in response.text.lower()
    assert "clinicflow_" not in response.text
    assert "SELECT" not in response.text


def test_health_remains_a_separate_liveness_probe(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "environment" in body
    assert "checks" not in body


def test_ready_returns_503_when_database_is_unavailable(client: TestClient) -> None:
    _override_session(_DatabaseDownSession())
    try:
        response = client.get("/api/v1/ready")
    finally:
        _clear_override()

    assert response.status_code == 503, response.text
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"]["runtime"] == "unavailable"
    assert body["checks"]["identity"] == "unknown"
    assert body["checks"]["privileges"] == "unknown"
    assert body["checks"]["schema"] == "unknown"
    assert "connection refused" not in response.text
    assert "OperationalError" not in response.text
    assert "SELECT 1" not in response.text
