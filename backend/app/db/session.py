import threading
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    future=True,
    # Enable statement-level RLS variable isolation
    isolation_level="READ COMMITTED",
)

USER_CONTEXT_GUC = "app.current_user_id"
CLINIC_CONTEXT_GUC = "app.current_clinic_id"


def normalise_uuid(value: uuid.UUID | str | None) -> str:
    """Return the canonical string form of a UUID, or an empty string to clear it.

    An invalid value raises ``ValueError`` instead of being passed to PostgreSQL
    where it could fail later with a less precise error.
    """
    if value is None or value == "":
        return ""
    return str(uuid.UUID(str(value)))


def _fetch_context(session: Session) -> dict[str, str]:
    context = session.info.get("rls_context")
    if context is None:
        context = {"user_id": "", "clinic_id": ""}
        session.info["rls_context"] = context
    context.setdefault("user_id", "")
    context.setdefault("clinic_id", "")
    return context


def _set_local(connection: Connection | Session, name: str, value: str) -> None:
    """Set a transaction-local PostgreSQL GUC using a bind-safe API.

    ``SET LOCAL name = :value`` is not valid PostgreSQL syntax for bind
    parameters, so ``set_config(name, value, true)`` is used instead.
    """
    connection.execute(
        text("SELECT set_config(:name, :value, true)"),
        {"name": name, "value": value},
    )


class RLSSession(Session):
    """Session that replays request-scoped RLS context on every transaction.

    ``set_config(..., is_local=true)`` is cleared when a transaction ends. Routes
    commit mid-request, so the context stored in ``session.info["rls_context"]``
    is re-applied by the ``after_begin`` listener below for every new
    transaction (including nested transactions). Sessions without request
    context (for example migration/admin sessions) are unaffected.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        _fetch_context(self)


@event.listens_for(RLSSession, "after_begin")
def _replay_rls_context(session: Session, transaction: Any, connection: Connection) -> None:
    context = session.info.get("rls_context")
    if not context:
        return
    _set_local(connection, USER_CONTEXT_GUC, context.get("user_id") or "")
    _set_local(connection, CLINIC_CONTEXT_GUC, context.get("clinic_id") or "")


SessionLocal = sessionmaker(
    bind=engine,
    class_=RLSSession,
    autoflush=False,
    expire_on_commit=False,
    future=True,
)


class PlatformDatabaseNotConfigured(RuntimeError):
    """Raised when a platform route runs without ``DATABASE_PLATFORM_URL``.

    The message deliberately contains neither the DSN nor any credential.
    """


_platform_engine: Engine | None = None
_platform_engine_url: str | None = None
_platform_session_factory: sessionmaker | None = None
_platform_lock = threading.Lock()


def get_platform_engine() -> Engine:
    """Return the lazily built platform-administration engine.

    The DSN comes only from ``settings.database_platform_url``. A missing value
    fails closed; it must never fall back to the clinic runtime engine, because
    that credential can no longer execute F12-F15. The URL is never logged or
    included in an exception message.
    """
    global _platform_engine, _platform_engine_url, _platform_session_factory
    url = (settings.database_platform_url or "").strip()
    if not url:
        raise PlatformDatabaseNotConfigured(
            "DATABASE_PLATFORM_URL is not configured; platform operations are disabled."
        )
    with _platform_lock:
        if _platform_engine is None or _platform_engine_url != url:
            if _platform_engine is not None:
                _platform_engine.dispose()
            _platform_engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
                future=True,
                isolation_level="READ COMMITTED",
            )
            _platform_engine_url = url
            _platform_session_factory = sessionmaker(
                bind=_platform_engine,
                class_=RLSSession,
                autoflush=False,
                expire_on_commit=False,
                future=True,
            )
        return _platform_engine


def reset_platform_engine() -> None:
    """Dispose and forget the platform engine.

    Used by tests that exercise the missing-DSN path and by configuration
    reloads. Never call it while a request is using a platform session.
    """
    global _platform_engine, _platform_engine_url, _platform_session_factory
    with _platform_lock:
        if _platform_engine is not None:
            _platform_engine.dispose()
        _platform_engine = None
        _platform_engine_url = None
        _platform_session_factory = None


def create_platform_session() -> Session:
    """Open a session on the dedicated platform credential."""
    get_platform_engine()
    factory = _platform_session_factory
    if factory is None:  # pragma: no cover - guarded by get_platform_engine
        raise PlatformDatabaseNotConfigured(
            "DATABASE_PLATFORM_URL is not configured; platform operations are disabled."
        )
    return factory()


class AuthDatabaseNotConfigured(RuntimeError):
    """Raised when login runs without ``DATABASE_AUTH_URL``.

    The message deliberately contains neither the DSN nor any credential.
    """


_auth_engine: Engine | None = None
_auth_engine_url: str | None = None
_auth_session_factory: sessionmaker | None = None
_auth_lock = threading.Lock()


def get_auth_engine() -> Engine:
    """Return the lazily built authentication-credential engine.

    The DSN comes only from ``settings.database_auth_url``. A missing value
    fails closed; it must never fall back to the clinic runtime engine, because
    that credential is explicitly denied F1. The URL is never logged or
    included in an exception message.
    """
    global _auth_engine, _auth_engine_url, _auth_session_factory
    url = (settings.database_auth_url or "").strip()
    if not url:
        raise AuthDatabaseNotConfigured(
            "DATABASE_AUTH_URL is not configured; sign-in is disabled."
        )
    with _auth_lock:
        if _auth_engine is None or _auth_engine_url != url:
            if _auth_engine is not None:
                _auth_engine.dispose()
            _auth_engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_size=2,
                max_overflow=3,
                future=True,
                isolation_level="READ COMMITTED",
            )
            _auth_engine_url = url
            _auth_session_factory = sessionmaker(
                bind=_auth_engine,
                class_=RLSSession,
                autoflush=False,
                expire_on_commit=False,
                future=True,
            )
        return _auth_engine


def reset_auth_engine() -> None:
    """Dispose and forget the authentication engine.

    Used by tests that exercise the missing-DSN path and by configuration
    reloads. Sign-in is the only consumer, so callers must not reset it while a
    login request is in flight.
    """
    global _auth_engine, _auth_engine_url, _auth_session_factory
    with _auth_lock:
        if _auth_engine is not None:
            _auth_engine.dispose()
        _auth_engine = None
        _auth_engine_url = None
        _auth_session_factory = None


def create_auth_session() -> Session:
    """Open a short-lived session on the dedicated authentication credential.

    The caller must close it immediately after the F1 credential lookup so the
    high-value password-hash connection is not held for the rest of the login
    lifecycle, which runs on the ordinary runtime session.
    """
    get_auth_engine()
    factory = _auth_session_factory
    if factory is None:  # pragma: no cover - guarded by get_auth_engine
        raise AuthDatabaseNotConfigured(
            "DATABASE_AUTH_URL is not configured; sign-in is disabled."
        )
    return factory()


def set_user_context(db: Session, user_id: uuid.UUID | str | None) -> None:
    """Set the authenticated user for the current request on ``db``.

    The value must originate from a verified access token. It is stored in
    ``session.info`` so it survives commits and is applied transaction-locally.
    """
    context = _fetch_context(db)
    context["user_id"] = normalise_uuid(user_id)
    _set_local(db, USER_CONTEXT_GUC, context["user_id"])


def set_clinic_context(db: Session, clinic_id: uuid.UUID | str | None) -> None:
    """Set the validated clinic for the current request on ``db``.

    Callers must validate active membership first. The value is transaction-local
    and replayed by ``RLSSession.after_begin`` after commits.
    """
    context = _fetch_context(db)
    context["clinic_id"] = normalise_uuid(clinic_id)
    _set_local(db, CLINIC_CONTEXT_GUC, context["clinic_id"])


def clear_rls_context(db: Session) -> None:
    """Clear both RLS GUCs on ``db`` (both now and for subsequent transactions)."""
    context = _fetch_context(db)
    context["user_id"] = ""
    context["clinic_id"] = ""
    _set_local(db, USER_CONTEXT_GUC, "")
    _set_local(db, CLINIC_CONTEXT_GUC, "")


def get_db() -> Generator[Session, None, None]:
    """Yield a session without any RLS context (pre-login/public paths only)."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def create_request_session(
    user_id: uuid.UUID | str | None = None,
) -> Generator[Session, None, None]:
    """Yield the single request-scoped session and own its cleanup.

    Transaction boundaries (``commit``) belong to the route/service layer, as
    before. The dependency owns rollback and close: anything the route did not
    commit is discarded, and ``set_config(..., true)`` values cannot outlive the
    transaction when the connection returns to the pool.
    """
    db = SessionLocal()
    try:
        if user_id is not None:
            set_user_context(db, user_id)
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        # Close always rolls back; the explicit rollback makes the contract
        # visible and clears transaction-local GUCs before pool check-in.
        try:
            db.rollback()
        finally:
            db.close()


def create_platform_request_session(
    user_id: uuid.UUID | str | None = None,
) -> Generator[Session, None, None]:
    """Yield a request-scoped session on the platform credential.

    Only the verified token identity is applied to ``app.current_user_id``; the
    clinic GUC stays empty. F12-F15 remain ``SECURITY DEFINER`` and continue to
    derive authority from the platform-admin row, not from this session's
    table privileges (it has none).
    """
    db = create_platform_session()
    try:
        if user_id is not None:
            set_user_context(db, user_id)
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        try:
            db.rollback()
        finally:
            db.close()


def get_db_with_rls(
    user_id: str | None = None,
    clinic_id: str | None = None,
) -> Generator[Session, None, None]:
    """Yield a session with user/clinic context already applied.

    Kept for DB-level callers and tests. Request handlers should use the
    single request-scoped dependency in ``app.api.deps`` instead.
    """
    db = SessionLocal()
    try:
        if user_id or clinic_id:
            db.begin()
            if user_id:
                set_user_context(db, user_id)
            if clinic_id:
                set_clinic_context(db, clinic_id)
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        try:
            db.rollback()
        finally:
            db.close()


@contextmanager
def allow_user_security_updates(db: Session) -> Generator[None, None, None]:
    """Set the legacy authentication assertion for the current transaction.

    The ``users`` table has a BEFORE UPDATE trigger that rejects changes to
    ``email``, ``password_hash``, ``is_active``, ``is_verified`` and
    ``last_login_at`` unless the caller is the reviewed definer, bypasses RLS, or
    both sets this flag **and** is connected as the dedicated authentication
    login role (``clinicflow_auth``). The flag is transaction-local
    (``set_config(..., true)``) and is restored in ``finally``.

    Security note: since SR-02 Phase 0.5 the flag is no longer sufficient on its
    own, and the ordinary runtime credential cannot use it to update protected
    columns. It is retained only for the interim auth-principal path and will be
    replaced by a database-verified context proof in Phase 1. Never expose it to
    request-controlled code.
    """
    db.execute(text("SELECT set_config('app.allow_user_security_update', 'on', true)"))
    try:
        yield
        # autoflush is disabled on SessionLocal, so flush explicitly while the
        # flag is still active; callers keep ownership of commit/rollback.
        db.flush()
    finally:
        try:
            db.execute(
                text("SELECT set_config('app.allow_user_security_update', 'off', true)")
            )
        except Exception:  # noqa: BLE001 - transaction may already be aborted
            # A failed flush aborts the transaction; the LOCAL setting is cleared
            # when the transaction ends, so there is nothing left to restore.
            pass


class RLSContext:
    """Context manager that applies and clears RLS context on an existing session.

    Uses ``set_config(..., true)`` through ``set_user_context`` /
    ``set_clinic_context``. Prefer those helpers for request handling; this
    wrapper exists for DB-level callers that need block-scoped context.
    """

    def __init__(self, db: Session, user_id: str | None = None, clinic_id: str | None = None):
        self.db = db
        self.user_id = user_id
        self.clinic_id = clinic_id

    def __enter__(self) -> Session:
        if self.user_id is not None:
            set_user_context(self.db, self.user_id)
        if self.clinic_id is not None:
            set_clinic_context(self.db, self.clinic_id)
        return self.db

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        if exc_type is not None:
            # A failed transaction clears transaction-local settings; the next
            # transaction replays the context stored in session.info.
            return
        if self.user_id is not None:
            set_user_context(self.db, None)
        if self.clinic_id is not None:
            set_clinic_context(self.db, None)
