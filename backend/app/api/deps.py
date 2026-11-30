import secrets
import uuid
from collections.abc import Callable, Generator

from fastapi import Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError, AuthError, ForbiddenError
from app.core.security import decode_access_token
from app.db.session import (
    PlatformDatabaseNotConfigured,
    create_request_session,
)
from app.models.enums import MembershipRole
from app.models.identity import User
from app.services.auth import user_by_id
from app.services.tenancy import (
    ClinicContext,
    resolve_clinic,
)

bearer_scheme = HTTPBearer(auto_error=False)
REFRESH_COOKIE = "clinicflow_refresh"
CONTEXT_COOKIE = "cf_ctx"


def set_context_cookie(response: Response, value: str) -> None:
    response.set_cookie(
        key=CONTEXT_COOKIE,
        value=value,
        max_age=settings.refresh_token_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1",
    )


def clear_context_cookie(response: Response) -> None:
    response.delete_cookie(
        key=CONTEXT_COOKIE,
        path="/api/v1",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )


def get_token_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    request: Request = None,
) -> uuid.UUID:
    """Return the user id from a verified version-2 access token.

    This is the only source of request identity. URL paths, query parameters
    and client headers are never used to establish who the caller is.

    Version-1 / proof-less tokens are rejected here (N7k) so that no downstream
    code can treat a legacy token as authenticated.
    """
    if credentials is None or not credentials.credentials:
        raise AuthError()
    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        if str(exc) == "TOKEN_EXPIRED":
            raise AuthError("TOKEN_EXPIRED", "Your session has expired.") from exc
        raise AuthError("TOKEN_INVALID", "Your session is invalid. Please sign in again.") from exc
    try:
        user_id = uuid.UUID(str(payload.get("sub")))
    except (TypeError, ValueError) as exc:
        raise AuthError("TOKEN_INVALID", "Your session is invalid.") from exc
    if request is not None:
        request.state.token_payload = payload
    return user_id


def get_request_db(
    identity: uuid.UUID = Depends(get_token_identity),
    request: Request = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Generator[Session, None, None]:
    """Yield the single request-scoped Session with the authenticated user set.

    The user GUC is derived from the verified token before the first query, so
    the ``users``/``clinic_memberships`` RLS policies can see the caller. The
    clinic GUC is deliberately not set here; ``get_clinic_context`` sets it only
    after validating an active membership.

    N7d: before yielding, the approved context proof (carried in the ``cf_ctx``
    cookie) is validated through ``app.begin_request_context``. Missing or
    invalid proof fails closed with ``AUTH_CONTEXT_REQUIRED`` before any tenant
    query runs. The user GUC is set only after successful context establishment
    (dual-write S2), so a forged GUC alone cannot establish identity.

    Lifecycle: routes/services own ``commit()``; this dependency owns rollback
    and close. The transaction-local GUCs cannot leak to a pooled connection.
    """
    from app.db.session import (
        SessionLocal,
        end_trusted_context,
        set_trusted_user_context,
        set_user_context,
    )

    db = SessionLocal()
    try:
        payload = getattr(request, "state", None) and getattr(request.state, "token_payload", None)
        session_id = None
        context_hash = None
        if isinstance(payload, dict):
            try:
                session_id = uuid.UUID(str(payload.get("sid")))
            except (TypeError, ValueError):
                session_id = None
            context_hash = payload.get("ctx")
        context_raw = request.cookies.get(CONTEXT_COOKIE) if request is not None else None

        if session_id is None or not context_hash or not context_raw:
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.")

        nonce = secrets.token_urlsafe(16)
        try:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :raw, :nonce)"),
                {"sid": session_id, "raw": context_raw, "nonce": nonce},
            )
            # A2.3-prep: cache memory-only proof artifacts so every new backend
            # re-establishes (and revalidates) context after a commit/pool change.
            set_trusted_user_context(db, session_id, context_raw, nonce)
            set_user_context(db, identity)
        except DBAPIError as exc:
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.") from exc
        except Exception as exc:  # noqa: BLE001, F841
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.") from exc

        yield db
    except AuthError:
        raise
    except Exception:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        # Release the request transaction first: a new backend's ledger row may
        # be uncommitted on this connection and would block an independent delete.
        try:
            db.rollback()
        finally:
            end_trusted_context(db)
            try:
                db.close()
            except Exception:  # noqa: BLE001
                pass


def get_platform_db(
    identity: uuid.UUID = Depends(get_token_identity),
    request: Request = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Generator[Session, None, None]:
    """Yield the platform-administration session with the verified user set.

    N7d/S2: establish the trusted request context on the platform session too,
    so platform functions (F12-F15) run only after a validated context. The
    user GUC is set only after successful context establishment (dual-write).

    Authentication (loading the user row) still happens on the ordinary runtime
    session. Only the F12-F15 call path uses this dedicated credential, whose
    DSN is never exposed to clinic-facing requests. If the DSN is absent the
    route fails closed with 503; it never falls back to the runtime engine.
    """
    try:
        from app.db.session import (
            create_platform_session,
            end_trusted_context,
            set_trusted_user_context,
        )

        db = create_platform_session()
    except PlatformDatabaseNotConfigured as exc:
        raise AppError(
            503,
            "PLATFORM_UNAVAILABLE",
            "Platform administration is temporarily unavailable.",
        ) from exc

    try:
        payload = getattr(request, "state", None) and getattr(request.state, "token_payload", None)
        session_id = None
        context_raw = None
        if isinstance(payload, dict):
            try:
                session_id = uuid.UUID(str(payload.get("sid")))
            except (TypeError, ValueError):
                session_id = None
            # context_raw comes from the cf_ctx cookie
        context_raw = request.cookies.get(CONTEXT_COOKIE) if request is not None else None

        if session_id is None or not context_raw:
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.")

        nonce = secrets.token_urlsafe(16)
        try:
            db.execute(
                text("SELECT app.begin_request_context(:sid, :raw, :nonce)"),
                {"sid": session_id, "raw": context_raw, "nonce": nonce},
            )
            set_trusted_user_context(db, session_id, context_raw, nonce)
        except DBAPIError as exc:
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.") from exc
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            db.close()
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.") from exc

        # dual-write: set user GUC after context establishment
        if identity is not None:
            from app.db.session import set_user_context

            set_user_context(db, identity)

        yield db
    except AuthError:
        raise
    except PlatformDatabaseNotConfigured:
        raise
    except Exception:  # noqa: BLE001
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
        raise
    finally:
        try:
            db.rollback()
        finally:
            end_trusted_context(db)
            try:
                db.close()
            except Exception:  # noqa: BLE001
                pass


def get_anonymous_request_db() -> Generator[Session, None, None]:
    """Yield the request-scoped Session for pre-login routes.

    No identity is assumed. Services must call ``set_user_context`` only after a
    successful credential check, so the login/refresh handlers never depend on a
    URL or header identity.
    """
    yield from create_request_session()


def get_current_user(
    identity: uuid.UUID = Depends(get_token_identity),
    db: Session = Depends(get_request_db),
) -> User:
    """Authenticate the caller on the request session and return the user."""
    return user_by_id(db, identity)


# Backwards-compatible name for callers that previously needed request state.
get_current_user_with_request = get_current_user


def get_clinic_context(
    clinic_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_request_db),
) -> ClinicContext:
    """Validate active membership, then apply clinic context to the request session.

    ``clinic_id`` comes from the URL, so it is treated as untrusted until
    ``resolve_clinic`` confirms an active membership. Only then does
    ``resolve_clinic`` set ``app.current_clinic_id`` for the subsequent
    doctor/patient and route queries.
    """
    context = resolve_clinic(db, user, clinic_id)
    request.state.user_id = context.user_id
    request.state.clinic_id = context.clinic_id
    return context


# Tenant routes use this alias; FastAPI caches it as the same dependency.
get_clinic_context_with_rls = get_clinic_context


# The old name returned a generator object instead of a Session. It is now a
# direct alias of the single request-scoped dependency.
get_db_with_rls_context = get_request_db


def require_roles(*roles: MembershipRole) -> Callable[..., ClinicContext]:
    """Require specific roles to access an endpoint."""
    allowed = set(roles)

    def dependency(context: ClinicContext = Depends(get_clinic_context)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context

    return dependency


def get_platform_admin(
    user: User = Depends(get_current_user), db: Session = Depends(get_platform_db)
) -> User:
    """Verify platform-admin status through ``app.assert_platform_admin`` (F12).

    The assertion runs on the dedicated platform session and derives identity
    from ``app.current_user_id`` (set from the verified token). A non-admin gets
    ``403`` before any platform data query executes. The platform credential
    cannot be reached from clinic-facing dependencies.
    """
    try:
        db.execute(text("SELECT app.assert_platform_admin()"))
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == "42501":
            raise ForbiddenError("Platform administrator access is required.") from exc
        raise
    return user


def require_trusted_origin(request: Request) -> None:
    """Verify request origin is allowed."""
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        raise ForbiddenError("This request origin is not allowed.")


def set_refresh_cookie(response: Response, token: str) -> None:
    """Set refresh token cookie."""
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=settings.refresh_token_days * 24 * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/api/v1/auth",
    )


def clear_refresh_cookie(response: Response) -> None:
    """Clear refresh token cookie."""
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
