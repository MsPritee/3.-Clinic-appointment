import os
import uuid
from pathlib import Path

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import Session, sessionmaker

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# Disposable database guard
#
# Security tests must never run against a shared/production cluster. These
# values are deliberately explicit and validated before any connection is
# opened. All test DB traffic is restricted to the disposable PostgreSQL
# cluster published on 127.0.0.1:55432.
# ---------------------------------------------------------------------------
DISPOSABLE_HOSTS = {"127.0.0.1", "localhost"}
DISPOSABLE_PORT = 55432
DISPOSABLE_DB_PREFIX = "clinicflow_rls"

ADMIN_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://clinicflow_test_admin:test@127.0.0.1:55432/clinicflow_rls_test",
)
RUNTIME_DATABASE_URL = os.environ.get(
    "TEST_RUNTIME_DATABASE_URL",
    "postgresql+psycopg://clinicflow_rls_runtime:test@127.0.0.1:55432/clinicflow_rls_test",
)
PLATFORM_DATABASE_URL = os.environ.get(
    "TEST_PLATFORM_DATABASE_URL",
    "postgresql+psycopg://clinicflow_platform:test-platform-password@127.0.0.1:55432/clinicflow_rls_test",
)
PLATFORM_ROLE_NAME = "clinicflow_platform"
AUTH_DATABASE_URL = os.environ.get(
    "TEST_AUTH_DATABASE_URL",
    "postgresql+psycopg://clinicflow_auth:test-auth-password@127.0.0.1:55432/clinicflow_rls_test",
)
AUTH_ROLE_NAME = "clinicflow_auth"
AUTH_WORKER_DATABASE_URL = os.environ.get(
    "TEST_AUTH_WORKER_DATABASE_URL",
    "postgresql+psycopg://clinicflow_auth_worker:test-auth-worker-password@127.0.0.1:55432/clinicflow_rls_test",
)
AUTH_WORKER_ROLE_NAME = "clinicflow_auth_worker"
# A1.1: zero-grant public principal used only by privilege-boundary tests.
PUBLIC_DATABASE_URL = os.environ.get(
    "TEST_PUBLIC_DATABASE_URL",
    "postgresql+psycopg://clinicflow_public:test-public-password-2026@127.0.0.1:55432/clinicflow_rls_test",
)
PUBLIC_ROLE_NAME = "clinicflow_public"


def _assert_disposable(url_string: str, env_name: str) -> URL:
    """Reject any URL that is not the confirmed disposable test database."""
    url = make_url(url_string)
    if url.get_backend_name() != "postgresql":
        raise RuntimeError(f"{env_name} must use PostgreSQL, got {url.get_backend_name()!r}")
    if not url.host or url.host not in DISPOSABLE_HOSTS:
        raise RuntimeError(
            f"{env_name} must target {sorted(DISPOSABLE_HOSTS)}, got host {url.host!r}"
        )
    if url.port != DISPOSABLE_PORT:
        raise RuntimeError(
            f"{env_name} must target disposable port {DISPOSABLE_PORT}, got {url.port!r}"
        )
    if not url.database or not url.database.startswith(DISPOSABLE_DB_PREFIX):
        raise RuntimeError(
            f"{env_name} must target a {DISPOSABLE_DB_PREFIX}* database, got {url.database!r}"
        )
    if not url.username:
        raise RuntimeError(f"{env_name} must include a username")
    return url


_admin_url = _assert_disposable(ADMIN_DATABASE_URL, "TEST_DATABASE_URL")
_runtime_url = _assert_disposable(RUNTIME_DATABASE_URL, "TEST_RUNTIME_DATABASE_URL")
_platform_url = _assert_disposable(PLATFORM_DATABASE_URL, "TEST_PLATFORM_DATABASE_URL")
_auth_url = _assert_disposable(AUTH_DATABASE_URL, "TEST_AUTH_DATABASE_URL")
_auth_worker_url = _assert_disposable(AUTH_WORKER_DATABASE_URL, "TEST_AUTH_WORKER_DATABASE_URL")
_public_url = _assert_disposable(PUBLIC_DATABASE_URL, "TEST_PUBLIC_DATABASE_URL")

if (
    len(
        {
            _admin_url.database,
            _runtime_url.database,
            _platform_url.database,
            _auth_url.database,
            _auth_worker_url.database,
            _public_url.database,
        }
    )
    != 1
):
    raise RuntimeError(
        "TEST_DATABASE_URL, TEST_RUNTIME_DATABASE_URL, TEST_PLATFORM_DATABASE_URL, "
        "TEST_AUTH_DATABASE_URL, TEST_AUTH_WORKER_DATABASE_URL and "
        "TEST_PUBLIC_DATABASE_URL must point at the same database"
    )
if _admin_url.username == _runtime_url.username:
    raise RuntimeError(
        "TEST_RUNTIME_DATABASE_URL must use a different (restricted) role than "
        "TEST_DATABASE_URL; refusing to run security tests as the migration admin"
    )
if _platform_url.username != PLATFORM_ROLE_NAME:
    raise RuntimeError(
        "TEST_PLATFORM_DATABASE_URL must use the dedicated "
        f"{PLATFORM_ROLE_NAME!r} role created by the 0.2 migration"
    )
if _platform_url.username in {_admin_url.username, _runtime_url.username}:
    raise RuntimeError(
        "The platform credential must be distinct from the migration and runtime roles"
    )
if not _platform_url.password:
    raise RuntimeError("TEST_PLATFORM_DATABASE_URL must include a password")
if _auth_url.username != AUTH_ROLE_NAME:
    raise RuntimeError(
        "TEST_AUTH_DATABASE_URL must use the dedicated "
        f"{AUTH_ROLE_NAME!r} role created by the 0.3 migration"
    )
if _auth_url.username in {
    _admin_url.username,
    _runtime_url.username,
    _platform_url.username,
}:
    raise RuntimeError(
        "The authentication credential must be distinct from the migration, "
        "runtime and platform roles"
    )
if not _auth_url.password:
    raise RuntimeError("TEST_AUTH_DATABASE_URL must include a password")
if _auth_worker_url.username != AUTH_WORKER_ROLE_NAME:
    raise RuntimeError(
        "TEST_AUTH_WORKER_DATABASE_URL must use the dedicated "
        f"{AUTH_WORKER_ROLE_NAME!r} role created by the AF-14 central outbox migration"
    )
if _auth_worker_url.username in {
    _admin_url.username,
    _runtime_url.username,
    _platform_url.username,
    _auth_url.username,
}:
    raise RuntimeError(
        "The central authentication worker credential must be distinct from the "
        "migration, runtime, platform and auth roles"
    )
if not _auth_worker_url.password:
    raise RuntimeError("TEST_AUTH_WORKER_DATABASE_URL must include a password")
if _public_url.username != PUBLIC_ROLE_NAME:
    raise RuntimeError(
        "TEST_PUBLIC_DATABASE_URL must use the dedicated "
        f"{PUBLIC_ROLE_NAME!r} role created by the A1.1 migration"
    )
if _public_url.username in {
    _admin_url.username,
    _runtime_url.username,
    _platform_url.username,
    _auth_url.username,
    _auth_worker_url.username,
}:
    raise RuntimeError("The public credential must be distinct from all other roles")
if not _public_url.password:
    raise RuntimeError("TEST_PUBLIC_DATABASE_URL must include a password")

ADMIN_ROLE = _admin_url.username or ""
RUNTIME_ROLE = _runtime_url.username or ""
PLATFORM_ROLE = _platform_url.username or ""
AUTH_ROLE = _auth_url.username or ""
AUTH_WORKER_ROLE = _auth_worker_url.username or ""

# The application engine is built from DATABASE_URL at import time. It must be
# the restricted runtime URL, never the migration/admin URL.
os.environ["DATABASE_URL"] = RUNTIME_DATABASE_URL
# Alembic is pointed at the privileged migration URL separately.
os.environ["DATABASE_MIGRATION_URL"] = ADMIN_DATABASE_URL
# The RLS migration grants the policy role to this runtime role.
os.environ["DATABASE_RUNTIME_ROLE"] = RUNTIME_ROLE
# Platform-administration routing uses a dedicated credential. The migration
# reads the password from the deployment-style variable to create/rotate the
# role; the application only ever sees DATABASE_PLATFORM_URL.
os.environ["DATABASE_PLATFORM_URL"] = PLATFORM_DATABASE_URL
os.environ["DATABASE_PLATFORM_PASSWORD"] = _platform_url.password or ""
# Authentication routing uses its own credential for F1 only. The migration
# reads the password from the deployment-style variable to create/rotate the
# role; the application only ever sees DATABASE_AUTH_URL.
os.environ["DATABASE_AUTH_URL"] = AUTH_DATABASE_URL
os.environ["DATABASE_AUTH_PASSWORD"] = _auth_url.password or ""
# Central authentication outbox delivery uses a dedicated least-privilege role.
# The migration reads the password to create/rotate the role; the application
# only ever sees DATABASE_AUTH_WORKER_URL.
os.environ["DATABASE_AUTH_WORKER_URL"] = AUTH_WORKER_DATABASE_URL
os.environ["DATABASE_AUTH_WORKER_PASSWORD"] = _auth_worker_url.password or ""
# A1.1: dedicated zero-grant public credential. It is used only by the privilege
# tests; public HTTP routes remain on the runtime credential until A1.2.
os.environ["DATABASE_PUBLIC_URL"] = PUBLIC_DATABASE_URL
os.environ["DATABASE_PUBLIC_PASSWORD"] = _public_url.password or ""
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-not-used-in-production")

from app.cli import seed  # noqa: E402
from app.db.session import (  # noqa: E402
    SessionLocal,
    create_auth_session,
    create_auth_worker_session,
    create_platform_session,
    engine,
    get_auth_engine,
    get_auth_worker_engine,
    get_platform_engine,
)
from app.main import app  # noqa: E402

PASSWORD = "DemoPass123!"
RLS_ENABLED = os.environ.get("RLS_ENABLED", "false").lower() == "true"

if engine.url.username != RUNTIME_ROLE:
    raise RuntimeError(
        "Application engine is not bound to the restricted runtime role: "
        f"expected {RUNTIME_ROLE!r}, got {engine.url.username!r}"
    )

_platform_engine = get_platform_engine()
if _platform_engine.url.username != PLATFORM_ROLE:
    raise RuntimeError(
        "Platform engine is not bound to the dedicated platform role: "
        f"expected {PLATFORM_ROLE!r}, got {_platform_engine.url.username!r}"
    )
if _platform_engine.url.username == RUNTIME_ROLE:
    raise RuntimeError("Platform engine must never reuse the runtime credential")

_auth_engine = get_auth_engine()
if _auth_engine.url.username != AUTH_ROLE:
    raise RuntimeError(
        "Authentication engine is not bound to the dedicated auth role: "
        f"expected {AUTH_ROLE!r}, got {_auth_engine.url.username!r}"
    )
if _auth_engine.url.username in {RUNTIME_ROLE, PLATFORM_ROLE}:
    raise RuntimeError("Authentication engine must never reuse another credential")

_auth_worker_engine = get_auth_worker_engine()
if _auth_worker_engine.url.username != AUTH_WORKER_ROLE:
    raise RuntimeError(
        "Central authentication worker engine is not bound to the dedicated role: "
        f"expected {AUTH_WORKER_ROLE!r}, got {_auth_worker_engine.url.username!r}"
    )
if _auth_worker_engine.url.username in {RUNTIME_ROLE, PLATFORM_ROLE, AUTH_ROLE}:
    raise RuntimeError("Central authentication worker engine must never reuse another credential")

admin_engine = create_engine(
    ADMIN_DATABASE_URL,
    pool_pre_ping=True,
    future=True,
    hide_parameters=True,
    isolation_level="READ COMMITTED",
)
AdminSessionLocal = sessionmaker(
    bind=admin_engine,
    autoflush=False,
    expire_on_commit=False,
    future=True,
)


def _psycopg_params(url: URL, *, database: str | None = None) -> dict:
    params = {
        "host": url.host or "127.0.0.1",
        "port": url.port or DISPOSABLE_PORT,
        "user": url.username or "",
        "dbname": database or url.database or "",
    }
    if url.password:
        params["password"] = url.password
    return params


def _recreate_database() -> None:
    """Drop and recreate the disposable test database using the admin role."""
    if not _admin_url.database:
        raise RuntimeError("TEST_DATABASE_URL must include a database name")
    with psycopg.connect(
        **_psycopg_params(_admin_url, database="postgres"), autocommit=True
    ) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{_admin_url.database}" WITH (FORCE)')
        conn.execute(f'CREATE DATABASE "{_admin_url.database}"')


def _migrate() -> None:
    """Run Alembic with the privileged migration role."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    _recreate_database()
    _migrate()
    with AdminSessionLocal() as db:
        seed(db)


@pytest.fixture(scope="session")
def admin_db_engine():
    """Privileged engine used only for migrations and catalog/seed setup."""
    return admin_engine


@pytest.fixture(scope="session")
def disposable_url_guard():
    """Expose the disposable-database validator for negative tests."""
    return _assert_disposable


@pytest.fixture(scope="session")
def runtime_role() -> str:
    """Name of the restricted role used by the application and db fixture."""
    return RUNTIME_ROLE


@pytest.fixture(scope="session")
def migration_role() -> str:
    """Name of the privileged role used only for migrations/seeding."""
    return ADMIN_ROLE


@pytest.fixture(scope="session")
def platform_role() -> str:
    """Name of the dedicated platform-administration login role."""
    return PLATFORM_ROLE


@pytest.fixture(scope="session")
def auth_role() -> str:
    """Name of the dedicated authentication login role (F1 only)."""
    return AUTH_ROLE


@pytest.fixture(scope="session")
def auth_worker_role() -> str:
    """Name of the dedicated central authentication outbox worker role."""
    return AUTH_WORKER_ROLE


@pytest.fixture()
def rls_enabled(admin_db: Session) -> bool:
    """Check if RLS is enabled on the test database."""
    result = admin_db.execute(
        text("""
            SELECT EXISTS (
                SELECT 1 FROM pg_tables
                WHERE schemaname = 'public'
                AND tablename = 'patients'
                AND rowsecurity = true
            )
        """)
    ).scalar()
    return bool(result)


@pytest.fixture()
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_db() -> Session:
    """Privileged session for migrations, seed lookups and catalog assertions only.

    Never use this fixture to exercise tenant-facing queries or to assert RLS
    behaviour: the admin role is a superuser and bypasses RLS.
    """
    with AdminSessionLocal() as session:
        yield session


@pytest.fixture()
def db() -> Session:
    """Restricted runtime session used to exercise RLS behaviour."""
    with SessionLocal() as session:
        yield session


@pytest.fixture()
def platform_db() -> Session:
    """Session on the dedicated platform credential (F12-F15 only)."""
    session = create_platform_session()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def auth_db() -> Session:
    """Session on the dedicated authentication credential (F1 only)."""
    session = create_auth_session()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def auth_worker_db() -> Session:
    """Session on the dedicated central authentication outbox worker role."""
    session = create_auth_worker_session()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def db_owner(admin_db: Session) -> dict:
    """Provide owner credentials and user_id for DB-level security tests."""
    result = admin_db.execute(
        text("SELECT id FROM users WHERE email = 'owner@sunrise.demo'")
    ).scalar()
    if not result:
        pytest.skip("Owner user not found in database")

    # Get clinic memberships
    memberships = admin_db.execute(
        text("""
            SELECT c.id as clinic_id, c.slug as clinic_slug
            FROM clinic_memberships cm
            JOIN clinics c ON cm.clinic_id = c.id
            WHERE cm.user_id = :user_id AND cm.status = 'active'
        """),
        {"user_id": result},
    ).fetchall()

    return {
        "user_id": str(result),
        "clinics": [{"clinic_id": str(row[0]), "clinic_slug": row[1]} for row in memberships],
    }


@pytest.fixture()
def db_lakeside_owner(admin_db: Session) -> dict:
    """Provide the active Lakeside admin membership for DB-level tests.

    ``db_owner`` deliberately resolves the Sunrise owner only. Tests that
    exercise the Lakeside boundary must use this separate membership instead of
    assuming one user belongs to both tenants.
    """
    result = admin_db.execute(
        text("SELECT id FROM users WHERE email = 'owner@lakeside.demo'")
    ).scalar()
    if not result:
        pytest.skip("Lakeside owner user not found in database")

    memberships = admin_db.execute(
        text("""
            SELECT c.id as clinic_id, c.slug as clinic_slug
            FROM clinic_memberships cm
            JOIN clinics c ON cm.clinic_id = c.id
            WHERE cm.user_id = :user_id AND cm.status = 'active'
        """),
        {"user_id": result},
    ).fetchall()

    return {
        "user_id": str(result),
        "clinics": [
            {"clinic_id": str(row[0]), "clinic_slug": row[1]} for row in memberships
        ],
    }


@pytest.fixture()
def db_platform_admin(admin_db: Session) -> dict:
    """Provide platform admin credentials for DB-level security tests."""
    result = admin_db.execute(
        text("SELECT id FROM users WHERE email = 'platform@clinicflow.dev'")
    ).scalar()
    if not result:
        pytest.skip("Platform admin user not found in database")

    return {"user_id": str(result)}


def login(client: TestClient, email: str) -> dict:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    payload = response.json()
    payload["headers"] = {"Authorization": f"Bearer {payload['access_token']}"}
    payload["cf_ctx"] = client.cookies.get("cf_ctx")
    # Keep a dedicated client bound to this identity's session cookies so that
    # tests exercising multiple users/tenants do not share (and overwrite) a
    # single TestClient's cookie jar.
    payload["client"] = client
    return payload


@pytest.fixture()
def owner(client: TestClient) -> dict:
    return login(client, "owner@sunrise.demo")


@pytest.fixture()
def reception(client: TestClient) -> dict:
    return login(client, "reception@sunrise.demo")


@pytest.fixture()
def doctor(client: TestClient) -> dict:
    return login(client, "dr.rao@sunrise.demo")


@pytest.fixture()
def patient(client: TestClient) -> dict:
    return login(client, "patient@sunrise.demo")


@pytest.fixture()
def platform_admin(client: TestClient) -> dict:
    return login(client, "platform@clinicflow.dev")


@pytest.fixture()
def lakeside_owner(client: TestClient) -> dict:
    return login(client, "owner@lakeside.demo")


def clinic_base(identity: dict, slug: str = "sunrise") -> str:
    clinic_id = next(
        clinic["clinic_id"] for clinic in identity["clinics"] if clinic["clinic_slug"] == slug
    )
    return f"/api/v1/clinics/{clinic_id}"


def establish_trusted_context(db: Session, admin_db: Session, user_id) -> None:
    """Establish a real A2.0 ledger context for a user on ``db``.

    Used by tests that call trusted-identity helpers/F11-F15 directly instead of
    through HTTP routes. Two proof-bound contexts are established because a
    commit may return the connection to the pool and a subsequent query can run
    on another backend; the second establishment lands on the current backend.
    No assertion is weakened: this replaces forgeable GUC-only setup.
    """
    import secrets
    from datetime import timedelta

    from app.core.security import hash_token, utcnow
    from app.db.session import end_trusted_context, set_trusted_user_context

    # B-6: release any open transaction on this Session before cleanup. The
    # definer deletes by session id on an independent autocommit connection; if
    # the caller still holds an uncommitted ledger row (e.g. from a previous
    # re-establishment) that DELETE waits on the caller's own row lock. Rolling
    # back first makes the helper safe to call repeatedly, without changing any
    # production teardown path or weakening a security assertion.
    db.rollback()
    end_trusted_context(db)  # clear any rows left by a previous test on shared backends
    auth_db = create_auth_session()
    try:
        password_hash = admin_db.execute(
            text("SELECT password_hash FROM users WHERE id = :u"), {"u": str(user_id)}
        ).scalar_one()
        raw_token = f"a21b-{uuid.uuid4().hex}"
        context_raw = secrets.token_urlsafe(32)
        row = (
            auth_db.execute(
                text(
                    "SELECT session_id FROM app.auth_create_session("
                    ":u, :th, :ctx, :pw, :exp, :ua, :ip)"
                ),
                {
                    "u": str(user_id),
                    "th": hash_token(raw_token),
                    "ctx": context_raw,
                    "pw": password_hash,
                    "exp": utcnow() + timedelta(days=1),
                    "ua": "pytest-a21b",
                    "ip": None,
                },
            )
            .mappings()
            .one()
        )
        auth_db.commit()
    finally:
        auth_db.close()
    nonce = secrets.token_urlsafe(16)
    db.execute(
        text("SELECT app.begin_request_context(:s, :c, :n)"),
        {"s": row["session_id"], "c": context_raw, "n": nonce},
    )
    # Cache artifacts so the after_begin hook re-establishes (and revalidates)
    # context after every commit/pool change instead of leaving stale rows.
    set_trusted_user_context(db, row["session_id"], context_raw, nonce)
    db.commit()
    # Trigger a real query so the A2.3-prep after_begin hook establishes a ledger
    # row on the current backend; callers may immediately invoke definer helpers
    # that require an existing user context.
    db.execute(text("SELECT app.trusted_user_id()")).scalar_one()

