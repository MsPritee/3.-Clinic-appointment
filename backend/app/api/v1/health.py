import logging
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_auth_engine, get_db, get_platform_engine
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])
logger = logging.getLogger("clinicflow.readiness")

# IR-09 / D-11: readiness must verify the runtime identity, the schema revision,
# the auth and platform credentials, the public credential, the request-context
# ledger and the declared pooling mode. ``/health`` stays a liveness signal.
_ALEMBIC_DIR = Path(__file__).resolve().parents[3] / "alembic"

# F1 and F9 are the auth-role functions the password/session path depends on.
# The check is by function name so it survives the F9 v2 signature change that
# is owned by IR-01/O3.
_AUTH_FUNCTIONS = ("auth_credential_for_login", "auth_create_session")
_AUTH_PRIVILEGE_SQL = text(
    "SELECT count(DISTINCT p.proname) "
    "FROM pg_catalog.pg_proc AS p "
    "JOIN pg_catalog.pg_namespace AS n ON n.oid = p.pronamespace "
    "WHERE n.nspname = 'app' "
    "AND p.proname IN ('auth_credential_for_login', 'auth_create_session') "
    "AND has_function_privilege(current_user, p.oid, 'EXECUTE')"
)
_OWNED_TABLES_SQL = text(
    "SELECT count(*) "
    "FROM pg_catalog.pg_class AS c "
    "JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace "
    "WHERE c.relkind IN ('r', 'p') "
    "AND n.nspname IN ('public', 'app') "
    "AND c.relowner = (SELECT oid FROM pg_catalog.pg_roles WHERE rolname = current_user)"
)

# Static, bounded readiness states. They never include a DSN, role name, SQL,
# revision identifier, exception message or other runtime value.
_OK = "ok"
_UNAVAILABLE = "unavailable"
_UNKNOWN = "unknown"
_IDENTITY_MISMATCH = "identity_mismatch"
_ELEVATED_PRIVILEGE = "elevated_privilege"
_REVISION_MISMATCH = "revision_mismatch"
_PRIVILEGE_MISSING = "privilege_missing"
_POOLING_INVALID = "pooling_mode_invalid"
_POOL_AFFINITY_PROBE_VERSION = "1.0"


@router.get("/health/pool-affinity")
def pool_affinity(db: Session = Depends(get_db)) -> dict:
    """Read-only diagnostic for backend connection affinity (OD-8).

    Records the PostgreSQL backend PID at several points within a single
    request/session and reports whether the same physical backend remained
    assigned. This is a *diagnostic*, not production evidence: a PASS here only
    proves in-process affinity on the current environment. Production closure
    requires an authorized operator to run this against the real deployment and
    confirm identical backend PIDs across a complete protected session.

    No data, roles, grants or configuration are modified. No credentials or
    connection strings are returned.
    """
    evidence: dict = {
        "probe_version": _POOL_AFFINITY_PROBE_VERSION,
        "timestamp": datetime.now(UTC).isoformat(),
        "environment": settings.environment,
        "pooling_mode": (settings.database_pooling_mode or "").strip().lower() or "undeclared",
        "pooling_mode_valid": (settings.database_pooling_mode or "").strip().lower()
        in {"", "session"},
    }
    try:
        pid_start = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
        # A real, cheap query on the same session.
        db.execute(text("SELECT 1")).scalar_one()
        pid_mid = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
        # Force a transaction boundary to ensure the same backend is still pinned.
        db.commit()
        pid_after_commit = db.execute(text("SELECT pg_backend_pid()")).scalar_one()
        pids = [pid_start, pid_mid, pid_after_commit]
        same_backend = len(set(pids)) == 1
        declared = (settings.database_pooling_mode or "").strip().lower()
        if not same_backend:
            verdict = "FAIL"
        elif settings.is_production and declared == "session" and same_backend:
            verdict = "PASS"
        else:
            verdict = "INCONCLUSIVE"
        evidence.update(
            {
                "backend_pid_start": pid_start,
                "backend_pid_mid": pid_mid,
                "backend_pid_after_commit": pid_after_commit,
                "same_backend_throughout": same_backend,
                "verdict": verdict,
                "note": (
                    "Diagnostic only. A PASS verdict requires an authorized "
                    "production run (ENVIRONMENT=production) with "
                    "DATABASE_POOLING_MODE=session and identical backend PIDs "
                    "across the complete protected request. Local/test runs are "
                    "always INCONCLUSIVE and are never production evidence."
                ),
            }
        )
    except Exception:  # noqa: BLE001
        evidence.update(
            {
                "verdict": "INCONCLUSIVE",
                "note": "Could not determine backend identity; evidence is missing.",
            }
        )
    return evidence


def _rollback(db: Session) -> None:
    """Return a probe session to a usable state after a failed statement."""
    rollback = getattr(db, "rollback", None)
    if not callable(rollback):
        return
    try:
        rollback()
    except Exception:  # noqa: BLE001 - the connection may already be gone
        pass


def _probe_runtime(db: Session) -> str:
    """Verify the runtime database answers a trivial query."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness runtime check failed: %s", type(exc).__name__)
        _rollback(db)
        return _UNAVAILABLE
    return _OK


def _expected_runtime_role(db: Session) -> str:
    """Return the role the runtime connection is expected to authenticate as.

    The explicit ``DATABASE_RUNTIME_ROLE`` setting is authoritative when set.
    Otherwise the username in the runtime DSN is used, which still detects a
    pooler or proxy that silently switches identities.
    """
    configured = (settings.database_runtime_role or "").strip()
    if configured:
        return configured
    try:
        bind = db.get_bind()
    except Exception:  # noqa: BLE001 - a fake/limited session has no bind
        return ""
    return (getattr(getattr(bind, "url", None), "username", None) or "").strip()


def _probe_identity(db: Session) -> str:
    """Verify the connection is the intended runtime role."""
    expected = _expected_runtime_role(db)
    if not expected:
        return _UNAVAILABLE
    try:
        actual = db.execute(text("SELECT current_user")).scalar_one()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness identity check failed: %s", type(exc).__name__)
        _rollback(db)
        return _UNAVAILABLE
    if str(actual) != expected:
        logger.warning("readiness identity check failed: role mismatch")
        return _IDENTITY_MISMATCH
    return _OK


def _probe_privileges(db: Session) -> str:
    """Reject elevated runtime privileges or runtime ownership of tenant tables."""
    try:
        superuser, bypass_rls = db.execute(
            text(
                "SELECT r.rolsuper, r.rolbypassrls "
                "FROM pg_catalog.pg_roles AS r "
                "WHERE r.rolname = current_user"
            )
        ).one()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness privilege check failed: %s", type(exc).__name__)
        _rollback(db)
        return _UNAVAILABLE
    if superuser or bypass_rls:
        logger.warning("readiness privilege check failed: elevated role attribute")
        return _ELEVATED_PRIVILEGE

    try:
        owned = db.execute(_OWNED_TABLES_SQL).scalar_one()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness ownership check failed: %s", type(exc).__name__)
        _rollback(db)
        return _UNAVAILABLE
    if int(owned) > 0:
        logger.warning("readiness privilege check failed: runtime owns tables")
        return _ELEVATED_PRIVILEGE
    return _OK


@lru_cache(maxsize=1)
def _expected_revision() -> str | None:
    """Return the single Alembic head, or ``None`` when it cannot be resolved."""
    try:
        config = AlembicConfig()
        config.set_main_option("script_location", str(_ALEMBIC_DIR))
        heads = ScriptDirectory.from_config(config).get_heads()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness revision lookup failed: %s", type(exc).__name__)
        return None
    if len(heads) != 1:
        return None
    return heads[0]


def _probe_schema(db: Session) -> str:
    """Verify the applied migration equals the expected revision."""
    expected = _expected_revision()
    if not expected:
        return _UNAVAILABLE
    try:
        version = db.execute(text("SELECT version_num FROM alembic_version")).scalar_one_or_none()
    except Exception as exc:  # noqa: BLE001 - table may not exist yet
        logger.warning("readiness schema check failed: %s", type(exc).__name__)
        _rollback(db)
        return _UNAVAILABLE
    if not version:
        return _UNAVAILABLE
    if str(version) != expected:
        logger.warning("readiness schema check failed: revision mismatch")
        return _REVISION_MISMATCH
    return _OK


def _probe_engine(engine) -> str:
    """Verify a dedicated engine answers and authenticates as its DSN role."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1")).scalar_one()
            actual = connection.execute(text("SELECT current_user")).scalar_one()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness engine check failed: %s", type(exc).__name__)
        return _UNAVAILABLE
    expected = (getattr(getattr(engine, "url", None), "username", None) or "").strip()
    if expected and str(actual) != expected:
        logger.warning("readiness engine check failed: role mismatch")
        return _IDENTITY_MISMATCH
    return _OK


def _probe_auth() -> str:
    """Verify the auth credential answers and can execute F1 and F9."""
    try:
        engine = get_auth_engine()
    except Exception as exc:  # noqa: BLE001 - unconfigured means not ready
        logger.warning("readiness auth engine unavailable: %s", type(exc).__name__)
        return _UNAVAILABLE

    identity = _probe_engine(engine)
    if identity != _OK:
        return identity

    try:
        with engine.connect() as connection:
            granted = connection.execute(_AUTH_PRIVILEGE_SQL).scalar_one()
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness auth privilege check failed: %s", type(exc).__name__)
        return _UNAVAILABLE
    if int(granted) != len(_AUTH_FUNCTIONS):
        logger.warning("readiness auth privilege check failed: missing execute")
        return _PRIVILEGE_MISSING
    return _OK


def _probe_platform() -> str:
    """Verify the platform credential answers as its intended role."""
    try:
        engine = get_platform_engine()
    except Exception as exc:  # noqa: BLE001 - unconfigured means not ready
        logger.warning("readiness platform engine unavailable: %s", type(exc).__name__)
        return _UNAVAILABLE
    return _probe_engine(engine)


def _probe_public() -> str:
    """Verify the dedicated public credential.

    No public engine or credential exists in this tree yet; adding them is owned
    by IR-01/IR-05-IR-08. Readiness therefore fails closed rather than claiming
    a public path it cannot verify.
    """
    return _UNAVAILABLE


def _probe_ledger() -> str:
    """Verify the request-context ledger round-trip.

    The ledger and its getters do not exist in this tree yet; adding them is
    owned by IR-01/IR-05-IR-08. Readiness therefore fails closed rather than
    claiming tenant isolation it cannot exercise.
    """
    return _UNAVAILABLE


def _probe_pooling() -> str | None:
    """Reject a declared pooling mode that violates the transaction contract."""
    declared = (settings.database_pooling_mode or "").strip().lower()
    if not declared:
        return None
    if declared == "session":
        return _OK
    logger.warning("readiness pooling check failed: unsupported declared mode")
    return _POOLING_INVALID


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    database = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database = "unavailable"
    return HealthResponse(
        status="ok" if database == "ok" else "degraded",
        database=database,
        environment=settings.environment,
    )


@router.get("/ready", response_model=ReadinessResponse)
def ready(response: Response, db: Session = Depends(get_db)) -> ReadinessResponse:
    """Report whether every approved dependency is usable for traffic.

    ``/health`` stays a liveness signal that only proves the process answers.
    Readiness additionally verifies the runtime identity and privileges, the
    expected schema revision, the auth and platform credentials, the public
    credential, the request-context ledger and any declared pooling mode.
    Checks that cannot be verified fail closed.

    The response deliberately contains no migration identifier, DSN, role name,
    SQL, or exception text; failures are logged server-side at warning level
    using only the exception type. ``/health`` never depends on this endpoint.
    """
    runtime = _probe_runtime(db)
    if runtime == _OK:
        identity = _probe_identity(db)
        privileges = _probe_privileges(db)
        schema = _probe_schema(db)
    else:
        identity = _UNKNOWN
        privileges = _UNKNOWN
        schema = _UNKNOWN

    checks = {
        "runtime": runtime,
        "identity": identity,
        "privileges": privileges,
        "schema": schema,
        "auth": _probe_auth(),
        "platform": _probe_platform(),
        "public": _probe_public(),
        "ledger": _probe_ledger(),
    }
    pooling = _probe_pooling()
    if pooling is not None:
        checks["pooling"] = pooling

    is_ready = all(value == _OK for value in checks.values())
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        checks=checks,
    )
