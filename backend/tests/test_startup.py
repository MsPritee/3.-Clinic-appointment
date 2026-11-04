"""Startup, middleware and database-identity tests.

These tests guard the Stage 1 regressions:

* ``CorrelationMiddleware`` must follow the ASGI middleware contract so the
  application can start.
* Test/security sessions must run as the restricted runtime role while the
  privileged migration role stays separate.
* All test database traffic must target the disposable cluster on port 55432.
"""
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.correlation import CorrelationMiddleware
from app.db.session import engine
from app.main import app

DISPOSABLE_PORT = 55432


def test_correlation_middleware_registered() -> None:
    assert any(
        middleware.cls is CorrelationMiddleware for middleware in app.user_middleware
    ), "CorrelationMiddleware should be registered on the application"


def test_application_starts_and_health_is_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "ok"


def test_valid_correlation_id_is_echoed(client: TestClient) -> None:
    correlation_id = "stage1-correlation-id_123"
    response = client.get("/", headers={"X-Correlation-ID": correlation_id})
    assert response.status_code == 200
    assert response.headers["X-Correlation-ID"] == correlation_id


def test_invalid_correlation_id_is_replaced(client: TestClient) -> None:
    response = client.get("/", headers={"X-Correlation-ID": "bad id <script>"})
    assert response.status_code == 200
    returned = response.headers["X-Correlation-ID"]
    assert returned != "bad id <script>"
    uuid.UUID(returned)


def test_correlation_id_is_generated_when_absent(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    uuid.UUID(response.headers["X-Correlation-ID"])


def test_application_engine_uses_runtime_role(runtime_role: str) -> None:
    assert engine.url.port == DISPOSABLE_PORT
    assert engine.url.username == runtime_role


def test_admin_engine_is_separate_and_disposable(admin_db_engine, migration_role: str) -> None:
    assert admin_db_engine.url.port == DISPOSABLE_PORT
    assert admin_db_engine.url.username == migration_role
    assert admin_db_engine.url.username != engine.url.username


def test_runtime_session_uses_restricted_role(
    db: Session, runtime_role: str, migration_role: str
) -> None:
    current_user = db.execute(text("SELECT current_user")).scalar_one()
    assert current_user == runtime_role
    assert current_user != migration_role

    role = db.execute(
        text(
            """
            SELECT rolsuper, rolbypassrls
            FROM pg_roles
            WHERE rolname = current_user
            """
        )
    ).one()
    assert role.rolsuper is False, "Runtime role must not be a superuser"
    assert role.rolbypassrls is False, "Runtime role must not have BYPASSRLS"

    owned_tables = db.execute(
        text(
            """
            SELECT COUNT(*) FROM pg_tables
            WHERE schemaname = 'public' AND tableowner = current_user
            """
        )
    ).scalar_one()
    assert owned_tables == 0, "Runtime role must not own application tables"

    is_policy_member = db.execute(
        text(
            """
            SELECT pg_has_role(current_user, 'clinicflow_app', 'MEMBER')
            """
        )
    ).scalar_one()
    assert is_policy_member is True, "Runtime role must be a member of clinicflow_app"


def test_runtime_session_fails_closed_without_context(db: Session) -> None:
    assert db.execute(text("SELECT COUNT(*) FROM patients")).scalar_one() == 0
    assert db.execute(text("SELECT COUNT(*) FROM clinics")).scalar_one() == 0


def test_disposable_guard_rejects_port_5432(disposable_url_guard) -> None:
    bad_url = (
        "postgresql+psycopg://clinicflow:clinicflow@127.0.0.1:5432/clinicflow_rls_test"
    )
    try:
        disposable_url_guard(bad_url, "TEST_DATABASE_URL")
    except RuntimeError as exc:
        assert "55432" in str(exc)
    else:
        raise AssertionError("guard must reject port 5432")


def test_disposable_guard_rejects_non_disposable_database(disposable_url_guard) -> None:
    bad_url = (
        "postgresql+psycopg://clinicflow:clinicflow@127.0.0.1:55432/clinicflow"
    )
    try:
        disposable_url_guard(bad_url, "TEST_DATABASE_URL")
    except RuntimeError as exc:
        assert "clinicflow_rls" in str(exc)
    else:
        raise AssertionError("guard must reject non-disposable database names")
