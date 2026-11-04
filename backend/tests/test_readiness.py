"""Readiness endpoint tests.

``/api/v1/ready`` is a dependency-readiness probe, distinct from the liveness
``/api/v1/health`` probe. These tests exercise the real database and simulate
database/schema failures through a dependency override.
"""
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.db.session import get_db
from app.main import app


class _DatabaseDownSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


class _SchemaMissingSession:
    def execute(self, statement, *args, **kwargs):
        if "alembic_version" in str(statement):
            raise ProgrammingError(
                "SELECT version_num FROM alembic_version",
                {},
                Exception('relation "alembic_version" does not exist'),
            )
        return None


def _override_session(session) -> None:
    app.dependency_overrides[get_db] = lambda: session


def _clear_override() -> None:
    app.dependency_overrides.pop(get_db, None)


def test_ready_reports_database_and_initialised_schema(client: TestClient) -> None:
    response = client.get("/api/v1/ready")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "schema": "ok"},
    }
    # The migration identifier, DSN, and SQL are not part of the contract.
    assert "version_num" not in response.text
    assert "postgresql" not in response.text.lower()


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
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "schema": "unknown"},
    }
    assert "connection refused" not in response.text
    assert "OperationalError" not in response.text
    assert "SELECT 1" not in response.text


def test_ready_returns_503_when_schema_is_not_initialised(client: TestClient) -> None:
    _override_session(_SchemaMissingSession())
    try:
        response = client.get("/api/v1/ready")
    finally:
        _clear_override()

    assert response.status_code == 503, response.text
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "ok", "schema": "unavailable"},
    }
    assert "relation" not in response.text
    assert "alembic_version" not in response.text
