"""IR-09 focused tests: fail-closed readiness across the approved contract.

Scope (IR-09 / D-11 / §16.4):

* ``/ready`` verifies the runtime identity and privileges, the expected schema
  revision, the auth and platform credentials, the public credential, the
  request-context ledger and a declared pooling mode;
* every unverifiable or failed prerequisite produces ``503`` and static states;
* failures never disclose a DSN, role name, revision, SQL or exception text;
* ``/health`` remains an independent liveness probe;
* readiness uses read-only, catalog-level checks and never elevated access.

These tests use fakes and dependency overrides only. They do not need the
disposable PostgreSQL fixture, so they can run while that cluster is unavailable
(pytest still triggers the autouse session fixture in this repo). The file can
also be executed directly: ``python tests/test_ir09_readiness.py``.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.v1 import health
from app.core.config import settings
from app.db.session import get_db
from app.main import app

BACKEND_DIR = Path(__file__).resolve().parents[1]
HEALTH_MODULE = BACKEND_DIR / "app" / "api" / "v1" / "health.py"

_OK = "ok"
_UNAVAILABLE = "unavailable"
_UNKNOWN = "unknown"


class _Result:
    def __init__(self, *, scalar=None, row=None) -> None:
        self._scalar = scalar
        self._row = row

    def scalar_one(self):
        return self._scalar

    def scalar_one_or_none(self):
        return self._scalar

    def one(self):
        return self._row


class _FakeSession:
    """Minimal runtime session that scripts the readiness catalog queries."""

    def __init__(
        self,
        *,
        role: str = "clinicflow_rls_runtime",
        dsn_role: str | None = None,
        superuser: bool = False,
        bypass_rls: bool = False,
        owned: int = 0,
        revision: str | None = "head",
        fail_on: str | None = None,
        error: Exception | None = None,
    ) -> None:
        self.role = role
        self.dsn_role = role if dsn_role is None else dsn_role
        self.superuser = superuser
        self.bypass_rls = bypass_rls
        self.owned = owned
        self.revision = revision
        self.fail_on = fail_on
        self.error = error or RuntimeError("secret postgresql://user:password@host/db")
        self.rollbacks = 0

    def get_bind(self):
        return SimpleNamespace(url=SimpleNamespace(username=self.dsn_role))

    def rollback(self) -> None:
        self.rollbacks += 1

    def execute(self, statement, *args, **kwargs):
        sql = str(statement).lower()
        if self.fail_on and self.fail_on in sql:
            raise self.error
        if "rolsuper" in sql:
            return _Result(row=(self.superuser, self.bypass_rls))
        if "relowner" in sql:
            return _Result(scalar=self.owned)
        if "alembic_version" in sql:
            return _Result(scalar=self.revision)
        if "current_user" in sql:
            return _Result(scalar=self.role)
        return _Result(scalar=1)


class _FakeConnection:
    def __init__(self, engine: _FakeEngine) -> None:
        self.engine = engine

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def execute(self, statement, *args, **kwargs):
        sql = str(statement).lower()
        if self.engine.fail:
            raise RuntimeError("connection refused: postgresql://user:password@host/db")
        if "pg_proc" in sql or "has_function_privilege" in sql:
            return _Result(scalar=self.engine.granted)
        if "current_user" in sql:
            return _Result(scalar=self.engine.role)
        return _Result(scalar=1)


class _FakeEngine:
    def __init__(
        self,
        *,
        role: str = "clinicflow_auth",
        dsn_role: str | None = None,
        granted: int = 2,
        fail: bool = False,
    ) -> None:
        self.role = role
        self.url = SimpleNamespace(username=role if dsn_role is None else dsn_role)
        self.granted = granted
        self.fail = fail

    def connect(self):
        if self.fail:
            raise RuntimeError("connection refused: postgresql://user:password@host/db")
        return _FakeConnection(self)


class _LivenessSession:
    def execute(self, statement, *args, **kwargs):
        return _Result(scalar=1)


@contextmanager
def _patched(target, **values):
    originals = {name: getattr(target, name) for name in values}
    try:
        for name, value in values.items():
            setattr(target, name, value)
        yield
    finally:
        for name, value in originals.items():
            setattr(target, name, value)


@contextmanager
def _client(session=None):
    sentinel = object() if session is None else session
    app.dependency_overrides[get_db] = lambda: sentinel
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def _healthy_probes() -> dict:
    return {
        "_probe_runtime": lambda db: _OK,
        "_probe_identity": lambda db: _OK,
        "_probe_privileges": lambda db: _OK,
        "_probe_schema": lambda db: _OK,
        "_probe_auth": lambda: _OK,
        "_probe_platform": lambda: _OK,
        "_probe_public": lambda: _OK,
        "_probe_ledger": lambda: _OK,
        "_probe_pooling": lambda: None,
    }


def _expect_not_ready(response, key: str, value: str) -> None:
    assert response.status_code == 503, response.text
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["checks"][key] == value


# ---------------------------------------------------------------------------
# Endpoint contract
# ---------------------------------------------------------------------------


def test_ready_reports_healthy_when_every_approved_check_passes() -> None:
    with _patched(health, **_healthy_probes()), _client() as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert set(body["checks"]) == {
        "runtime",
        "identity",
        "privileges",
        "schema",
        "auth",
        "platform",
        "public",
        "ledger",
    }
    assert all(value == "ok" for value in body["checks"].values())


def test_ready_fails_closed_when_runtime_database_is_unavailable() -> None:
    probes = _healthy_probes()
    probes["_probe_runtime"] = lambda db: _UNAVAILABLE
    probes["_probe_identity"] = lambda db: _UNKNOWN
    probes["_probe_privileges"] = lambda db: _UNKNOWN
    probes["_probe_schema"] = lambda db: _UNKNOWN
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "runtime", _UNAVAILABLE)
    body = response.json()
    assert body["checks"]["identity"] == _UNKNOWN
    assert body["checks"]["schema"] == _UNKNOWN


def test_ready_fails_closed_on_unexpected_runtime_identity() -> None:
    probes = _healthy_probes()
    probes["_probe_identity"] = lambda db: "identity_mismatch"
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "identity", "identity_mismatch")


def test_ready_fails_closed_on_elevated_runtime_privileges() -> None:
    probes = _healthy_probes()
    probes["_probe_privileges"] = lambda db: "elevated_privilege"
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "privileges", "elevated_privilege")


def test_ready_fails_closed_when_schema_revision_is_unexpected() -> None:
    probes = _healthy_probes()
    probes["_probe_schema"] = lambda db: "revision_mismatch"
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "schema", "revision_mismatch")


def test_ready_fails_closed_when_security_configuration_is_missing() -> None:
    probes = _healthy_probes()
    probes["_probe_auth"] = lambda: _UNAVAILABLE
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "auth", _UNAVAILABLE)


def test_ready_fails_closed_when_public_credential_cannot_be_verified() -> None:
    probes = _healthy_probes()
    probes["_probe_public"] = health._probe_public
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "public", _UNAVAILABLE)


def test_ready_fails_closed_when_ledger_cannot_be_verified() -> None:
    probes = _healthy_probes()
    probes["_probe_ledger"] = health._probe_ledger
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "ledger", _UNAVAILABLE)


def test_ready_rejects_declared_statement_pooling() -> None:
    probes = _healthy_probes()
    probes["_probe_pooling"] = lambda: "pooling_mode_invalid"
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    _expect_not_ready(response, "pooling", "pooling_mode_invalid")


def test_ready_omits_pooling_when_it_is_not_declared() -> None:
    with _patched(health, **_healthy_probes()), _client() as client:
        response = client.get("/api/v1/ready")

    assert "pooling" not in response.json()["checks"]


def test_failure_body_is_static_and_does_not_disclose_configuration() -> None:
    probes = _healthy_probes()
    probes["_probe_auth"] = lambda: _UNAVAILABLE
    with _patched(health, **probes), _client() as client:
        response = client.get("/api/v1/ready")

    body = response.text.lower()
    for forbidden in (
        "postgresql",
        "clinicflow_auth",
        "secret",
        "password",
        "select ",
        "alembic_version",
        "traceback",
        "runtimeerror",
    ):
        assert forbidden not in body, f"readiness leaked {forbidden!r}"


# ---------------------------------------------------------------------------
# Liveness isolation
# ---------------------------------------------------------------------------


def test_health_liveness_is_independent_of_readiness() -> None:
    probes = _healthy_probes()
    probes["_probe_public"] = health._probe_public  # real, fail-closed state
    with _patched(health, **probes), _client(_LivenessSession()) as client:
        live = client.get("/api/v1/health")
        ready = client.get("/api/v1/ready")

    assert live.status_code == 200, live.text
    assert live.json()["status"] == "ok"
    assert "checks" not in live.json()
    assert ready.status_code == 503, ready.text


def test_health_does_not_invoke_readiness_probes() -> None:
    def _must_not_run(*args, **kwargs):
        raise AssertionError("liveness must not call readiness probes")

    probes = {name: _must_not_run for name in _healthy_probes()}
    with _patched(health, **probes), _client(_LivenessSession()) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200, response.text


# ---------------------------------------------------------------------------
# Probe-level identity, privilege and configuration checks
# ---------------------------------------------------------------------------


def test_runtime_identity_must_match_the_configured_role() -> None:
    session = _FakeSession(role="clinicflow_app")
    with _patched(settings, database_runtime_role="clinicflow_rls_runtime"):
        status = health._probe_identity(session)

    assert status == "identity_mismatch"


def test_runtime_identity_falls_back_to_the_dsn_role() -> None:
    session = _FakeSession(role="clinicflow_rls_runtime")
    with _patched(settings, database_runtime_role=""):
        assert health._probe_identity(session) == _OK

    mismatch = _FakeSession(role="someone_else", dsn_role="clinicflow_rls_runtime")
    with _patched(settings, database_runtime_role=""):
        assert health._probe_identity(mismatch) == "identity_mismatch"


def test_runtime_identity_requires_a_resolvable_expected_role() -> None:
    session = _FakeSession(role="")
    with _patched(settings, database_runtime_role=""):
        assert health._probe_identity(session) == _UNAVAILABLE


def test_runtime_privileges_reject_superuser_and_bypass_rls() -> None:
    with _patched(settings, database_runtime_role="clinicflow_rls_runtime"):
        assert health._probe_privileges(_FakeSession(superuser=True)) == "elevated_privilege"
        assert health._probe_privileges(_FakeSession(bypass_rls=True)) == "elevated_privilege"
        assert health._probe_privileges(_FakeSession()) == _OK


def test_runtime_privileges_reject_table_ownership() -> None:
    with _patched(settings, database_runtime_role="clinicflow_rls_runtime"):
        assert health._probe_privileges(_FakeSession(owned=3)) == "elevated_privilege"


def test_runtime_probe_rolls_back_after_failure() -> None:
    session = _FakeSession(fail_on="select 1", error=RuntimeError("connection refused"))

    assert health._probe_runtime(session) == _UNAVAILABLE
    assert session.rollbacks == 1


def test_schema_probe_requires_the_expected_revision() -> None:
    with _patched(health, _expected_revision=lambda: "head"):
        assert health._probe_schema(_FakeSession(revision="head")) == _OK
        assert health._probe_schema(_FakeSession(revision="old")) == "revision_mismatch"
        assert health._probe_schema(_FakeSession(revision=None)) == _UNAVAILABLE

    with _patched(health, _expected_revision=lambda: None):
        assert health._probe_schema(_FakeSession(revision="head")) == _UNAVAILABLE


def test_auth_probe_requires_execute_on_f1_and_f9() -> None:
    with _patched(health, get_auth_engine=lambda: _FakeEngine(granted=2)):
        assert health._probe_auth() == _OK

    with _patched(health, get_auth_engine=lambda: _FakeEngine(granted=1)):
        assert health._probe_auth() == "privilege_missing"


def test_auth_probe_requires_its_intended_identity() -> None:
    with _patched(
        health,
        get_auth_engine=lambda: _FakeEngine(role="wrong_role", dsn_role="clinicflow_auth"),
    ):
        assert health._probe_auth() == "identity_mismatch"


def test_platform_probe_requires_connectivity_and_identity() -> None:
    with _patched(health, get_platform_engine=lambda: _FakeEngine(role="clinicflow_platform")):
        assert health._probe_platform() == _OK

    with _patched(
        health,
        get_platform_engine=lambda: _FakeEngine(
            role="clinicflow_auth", dsn_role="clinicflow_platform"
        ),
    ):
        assert health._probe_platform() == "identity_mismatch"


def test_unconfigured_dedicated_credentials_fail_closed() -> None:
    def _not_configured():
        raise RuntimeError("DATABASE_AUTH_URL is not configured")

    with _patched(health, get_auth_engine=_not_configured):
        assert health._probe_auth() == _UNAVAILABLE

    def _platform_not_configured():
        raise RuntimeError("DATABASE_PLATFORM_URL is not configured")

    with _patched(health, get_platform_engine=_platform_not_configured):
        assert health._probe_platform() == _UNAVAILABLE


def test_connection_failures_do_not_escape_or_expose_exception_text() -> None:
    with _patched(health, get_auth_engine=lambda: _FakeEngine(fail=True)):
        status = health._probe_auth()
    assert status == _UNAVAILABLE
    assert "password" not in status

    with _patched(health, get_platform_engine=lambda: _FakeEngine(fail=True)):
        status = health._probe_platform()
    assert status == _UNAVAILABLE
    assert "postgresql" not in status


def test_declared_pooling_mode_contract() -> None:
    with _patched(settings, database_pooling_mode=""):
        assert health._probe_pooling() is None
    with _patched(settings, database_pooling_mode="session"):
        assert health._probe_pooling() == _OK
    with _patched(settings, database_pooling_mode="transaction"):
        assert health._probe_pooling() == "pooling_mode_invalid"
    with _patched(settings, database_pooling_mode="statement"):
        assert health._probe_pooling() == "pooling_mode_invalid"


# ---------------------------------------------------------------------------
# No privileged access or tenant-isolation bypass
# ---------------------------------------------------------------------------


def test_readiness_source_uses_only_read_only_catalog_checks() -> None:
    source = HEALTH_MODULE.read_text(encoding="utf-8")
    lowered = source.lower()

    for forbidden in (
        "set role",
        "reset role",
        "set session authorization",
        "alter role",
        "grant ",
        "revoke ",
        "set_config",
        "current_setting",
        "insert into",
        "update ",
        "delete from",
        "truncate ",
    ):
        assert forbidden not in lowered, f"readiness must not use {forbidden!r}"

    # The only catalog privileges read are role attributes and ownership; the
    # auth check asks whether a privilege exists rather than granting one.
    assert "rolbypassrls" in lowered
    assert "rolsuper" in lowered
    assert "has_function_privilege" in lowered
    assert re.search(r"select\s+1", lowered)


if __name__ == "__main__":  # pragma: no cover - direct, DB-free execution
    failures: list[str] = []
    for name, candidate in sorted(globals().items()):
        if name.startswith("test_") and callable(candidate):
            try:
                candidate()
            except Exception as exc:  # noqa: BLE001 - report every failure
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    if failures:
        raise SystemExit(f"{len(failures)} IR-09 test(s) failed")
    print("All IR-09 tests passed")
