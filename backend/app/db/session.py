import logging
import secrets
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
    # IR-10 / O7: never emit bound values (tokens, hashes, proofs, passwords)
    # in SQLAlchemy statement logs or exception messages.
    hide_parameters=True,
    # Enable statement-level RLS variable isolation
    isolation_level="READ COMMITTED",
)

USER_CONTEXT_GUC = "app.current_user_id"
CLINIC_CONTEXT_GUC = "app.current_clinic_id"

logger = logging.getLogger(__name__)

# A2.3-prep: memory-only proof artifacts cached on the request-scoped Session.
# Never logged, serialized or persisted. The raw proof stays only in this dict.
TRUSTED_CONTEXT_KEY = "trusted_context"
TRUSTED_PIDS_KEY = "trusted_pids"
# B-3: exact (backend_pid, nonce) pairs this Session established. These are the
# only values ever passed to the nonce-bound cleanup definer; they are generated
# in-process and never come from client input.
TRUSTED_LEDGER_KEYS_KEY = "trusted_ledger_keys"
TRUSTED_CLEANUP_OVERFLOW_KEY = "trusted_cleanup_overflow"
# Retained when a cleanup attempt fails, so a later call can retry with the same
# server-side identifiers instead of silently losing them.
TRUSTED_CLEANUP_PENDING_KEY = "trusted_cleanup_pending"
MAX_CLEANUP_KEYS = 64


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


def _record_backend_pid(session: Session) -> None:
    """Remember every PostgreSQL backend on which this session cached context."""
    pid = session.execute(text("SELECT pg_backend_pid()")).scalar_one()
    session.info.setdefault(TRUSTED_PIDS_KEY, set()).add(int(pid))


def record_cleanup_identity(
    session: Session, connection: Connection | Session, nonce: str
) -> None:
    """Track a successfully established ledger identity for scoped cleanup.

    ``nonce`` must be generated in-process by the caller of
    ``app.begin_request_context``; it is never accepted from HTTP headers,
    cookies, request bodies, JWTs or any other client-controlled source. Only the
    exact ``(backend_pid, nonce)`` pairs recorded here are passed to
    ``app.end_request_contexts``, so a concurrent request sharing the same session
    id cannot be affected by this request's teardown.

    The set is capped at ``MAX_CLEANUP_KEYS``. On overflow the additional ledger
    row is left to its bounded TTL (<= 5 minutes); the overflow is recorded and an
    explicit sanitized warning is emitted. No identifier value is logged and no
    cleanup result is ever overstated. Authorization remains fail-closed because
    the trusted getters are independent of this tracking set.
    """
    keys = session.info.setdefault(TRUSTED_LEDGER_KEYS_KEY, set())
    pid = int(connection.execute(text("SELECT pg_backend_pid()")).scalar_one())
    key = (pid, nonce)
    if key in keys:
        return
    if len(keys) >= MAX_CLEANUP_KEYS:
        session.info[TRUSTED_CLEANUP_OVERFLOW_KEY] = True
        logger.warning(
            "trusted context cleanup key limit reached (%d); additional context "
            "will rely on bounded TTL (no identifiers logged)",
            MAX_CLEANUP_KEYS,
        )
        return
    keys.add(key)


def set_trusted_user_context(
    session: Session, session_id: uuid.UUID | str, proof: str, nonce: str
) -> None:
    """Cache the validated proof artifacts for re-establishment on new backends.

    Call only AFTER ``app.begin_request_context`` has successfully validated the
    proof. The proof and nonce live exclusively in memory on this Session.
    """
    _record_backend_pid(session)  # before caching, so the first transaction is not re-entered
    # B-3: the caller has just completed begin_request_context successfully, so
    # this nonce identifies a real ledger row that must be cleanable at teardown.
    record_cleanup_identity(session, session, nonce)
    session.info[TRUSTED_CONTEXT_KEY] = {
        "session_id": str(session_id),
        "proof": proof,
        "nonce": nonce,
        "clinic_id": None,
    }


def set_trusted_clinic_context(
    session: Session, clinic_id: uuid.UUID | str, nonce: str
) -> None:
    """Cache a validated clinic binding on an already trusted user context."""
    context = session.info.get(TRUSTED_CONTEXT_KEY)
    if context is None:
        raise RuntimeError("clinic context requires an established user context")
    context["clinic_id"] = str(clinic_id)
    context["nonce"] = nonce


def clear_trusted_clinic_context(session: Session) -> None:
    context = session.info.get(TRUSTED_CONTEXT_KEY)
    if context is not None:
        context["clinic_id"] = None


def end_trusted_context(session: Session) -> None:
    """Delete only the ledger rows this Session itself established.

    B-3: cleanup is a nonce-bound bearer capability. ``app.end_request_contexts``
    receives the session id plus the exact ``(backend_pid, nonce)`` pairs recorded
    by :func:`record_cleanup_identity`; rows belonging to a concurrent request on
    the same session have different nonces and are never matched. The legacy
    session-wide ``app.end_session_contexts`` is intentionally not called here.

    Failure policy: the cached context is removed before cleanup so the cleanup
    statement cannot re-trigger the ``after_begin`` establishment hook. The
    tracked key set is retained when cleanup fails and an explicit diagnostic is
    emitted; callers may retry before closing the Session. If they do not, the
    bounded ledger TTL (<= 5 minutes) is the documented fallback. Authorization
    is unaffected and remains fail-closed. Cleanup errors never mask the original
    request outcome and never name a nonce or other identifier.
    """
    context = session.info.get(TRUSTED_CONTEXT_KEY)
    pending = session.info.get(TRUSTED_CLEANUP_PENDING_KEY)
    if context is None and not pending:
        session.info.pop(TRUSTED_LEDGER_KEYS_KEY, None)
        session.info.pop(TRUSTED_CLEANUP_OVERFLOW_KEY, None)
        return

    if context is not None:
        session_id = context["session_id"]
        keys = set(session.info.get(TRUSTED_LEDGER_KEYS_KEY) or ())
        overflow = bool(session.info.get(TRUSTED_CLEANUP_OVERFLOW_KEY))
        # Remove the cached artifacts first so the cleanup statement's transaction
        # cannot trigger a fresh re-establishment via the after_begin hook.
        session.info.pop(TRUSTED_CONTEXT_KEY, None)
        session.info.pop(TRUSTED_PIDS_KEY, None)
    else:
        # A previous attempt failed; retry with the retained identifiers.
        session_id = pending["session_id"]
        keys = set(pending["keys"])
        overflow = bool(pending["overflow"])

    if not keys:
        logger.warning(
            "trusted context cleanup skipped: no tracked ledger keys; "
            "bounded TTL fallback applies"
        )
        return

    ordered = sorted(keys)  # deterministic (pid, nonce) ordering
    nonces = [nonce for _, nonce in ordered]
    pids = [pid for pid, _ in ordered]
    params = {"s": session_id, "n": nonces, "p": pids}
    try:
        # Constructed inside try so even a transient driver/statement failure is
        # handled by the retry policy below.
        statement = text("SELECT app.end_request_contexts(:s, :n, :p)")
        bind = session.get_bind()
        if isinstance(bind, Engine):
            # Independent autocommit connection: cleanup must persist even when
            # the request transaction is later rolled back, and it must never
            # commit the request's own business writes.
            with bind.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
                deleted = conn.execute(statement, params).scalar_one()
        else:  # pragma: no cover - sessions in this app are Engine-bound
            deleted = session.execute(statement, params).scalar_one()
        # Tracking is cleared only after a confirmed successful cleanup.
        session.info.pop(TRUSTED_LEDGER_KEYS_KEY, None)
        session.info.pop(TRUSTED_CLEANUP_OVERFLOW_KEY, None)
        session.info.pop(TRUSTED_CLEANUP_PENDING_KEY, None)
        if overflow:
            logger.warning(
                "trusted context cleanup completed, but the tracked key limit "
                "was reached; some context may rely on bounded TTL"
            )
        logger.debug("trusted context cleanup removed %d ledger row(s)", deleted)
    except Exception as exc:  # cleanup must not mask the original request outcome
        # Retain a retryable record; never discard or misreport these identifiers.
        session.info[TRUSTED_CLEANUP_PENDING_KEY] = {
            "session_id": session_id,
            "keys": sorted(keys),
            "overflow": overflow,
        }
        sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
        if sqlstate == "42883":  # undefined_function — new app against old DB
            logger.error(
                "trusted context cleanup function unavailable; tracked keys "
                "retained; bounded TTL fallback applies"
            )
        else:
            logger.warning(
                "trusted context cleanup failed: %s; tracked keys retained; "
                "bounded TTL fallback applies",
                type(exc).__name__,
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


@event.listens_for(RLSSession, "after_begin")
def _reestablish_trusted_context(
    session: Session, transaction: Any, connection: Connection
) -> None:
    """Revalidate and re-establish trusted ledger context on each new backend.

    Uses the supplied raw Connection so no recursive Session transaction is
    started. Nested transactions (savepoints) are skipped. Both definer calls
    re-validate the session proof, expiry, revocation, user status and (for
    clinic context) active membership; no old ledger state is copied.
    """
    if getattr(transaction, "nested", False):
        return
    context = session.info.get(TRUSTED_CONTEXT_KEY)
    if context is None:
        return
    nonce = secrets.token_urlsafe(16)
    connection.execute(
        text("SELECT app.begin_request_context(:s, :c, :n)"),
        {"s": context["session_id"], "c": context["proof"], "n": nonce},
    )
    # Track this backend's nonce immediately after successful revalidation, before
    # any clinic binding can fail, so every established user row remains cleanable.
    record_cleanup_identity(session, connection, nonce)
    clinic_id = context.get("clinic_id")
    if clinic_id is not None:
        connection.execute(
            text("SELECT app.begin_clinic_context(:c, :n)"),
            {"c": clinic_id, "n": nonce},
        )
    context["nonce"] = nonce
    pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
    session.info.setdefault(TRUSTED_PIDS_KEY, set()).add(int(pid))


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
                hide_parameters=True,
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
                hide_parameters=True,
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


class AuthWorkerDatabaseNotConfigured(RuntimeError):
    """Raised when central authentication delivery runs without a worker URL.

    The message deliberately contains neither the DSN nor any credential.
    """


_auth_worker_engine: Engine | None = None
_auth_worker_engine_url: str | None = None
_auth_worker_session_factory: sessionmaker | None = None
_auth_worker_lock = threading.Lock()


def get_auth_worker_engine() -> Engine:
    """Return the lazily built central authentication outbox worker engine.

    The DSN comes only from ``settings.database_auth_worker_url`` and must use
    the dedicated ``clinicflow_auth_worker`` role. A missing value fails closed;
    it never falls back to the tenant runtime engine, because that credential
    must not see central authentication messages. The URL is never logged or
    included in an exception message.
    """
    global _auth_worker_engine, _auth_worker_engine_url, _auth_worker_session_factory
    url = (settings.database_auth_worker_url or "").strip()
    if not url:
        raise AuthWorkerDatabaseNotConfigured(
            "DATABASE_AUTH_WORKER_URL is not configured; central authentication "
            "delivery is disabled."
        )
    with _auth_worker_lock:
        if _auth_worker_engine is None or _auth_worker_engine_url != url:
            if _auth_worker_engine is not None:
                _auth_worker_engine.dispose()
            _auth_worker_engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_size=2,
                max_overflow=3,
                future=True,
                hide_parameters=True,
                isolation_level="READ COMMITTED",
            )
            _auth_worker_engine_url = url
            _auth_worker_session_factory = sessionmaker(
                bind=_auth_worker_engine,
                class_=RLSSession,
                autoflush=False,
                expire_on_commit=False,
                future=True,
            )
        return _auth_worker_engine


def reset_auth_worker_engine() -> None:
    """Dispose and forget the central authentication worker engine."""
    global _auth_worker_engine, _auth_worker_engine_url, _auth_worker_session_factory
    with _auth_worker_lock:
        if _auth_worker_engine is not None:
            _auth_worker_engine.dispose()
        _auth_worker_engine = None
        _auth_worker_engine_url = None
        _auth_worker_session_factory = None


def create_auth_worker_session() -> Session:
    """Open a session on the dedicated central authentication worker credential.

    The session carries no tenant context and must never be used for
    clinic-scoped work. Row-level security restricts it to central
    ``password_reset`` / ``email_verification`` outbox rows.
    """
    get_auth_worker_engine()
    factory = _auth_worker_session_factory
    if factory is None:  # pragma: no cover - guarded by get_auth_worker_engine
        raise AuthWorkerDatabaseNotConfigured(
            "DATABASE_AUTH_WORKER_URL is not configured; central authentication "
            "delivery is disabled."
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
        db.rollback()
        end_trusted_context(db)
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
        # A2.3: release the request transaction before cleaning up, so a ledger
        # row written on this backend is not left uncommitted and cannot block
        # the independent autocommit delete. The login/refresh/logout flows
        # establish a proof-bound context via establish_response_context(), so
        # the same cross-backend cleanup used by authenticated requests is
        # required here on every exit path (success and exception).
        try:
            db.rollback()
        finally:
            try:
                end_trusted_context(db)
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
