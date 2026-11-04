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
    create_platform_request_session,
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


def get_token_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> uuid.UUID:
    """Return the user id from a verified access token.

    This is the only source of request identity. URL paths, query parameters
    and client headers are never used to establish who the caller is.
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
        return uuid.UUID(str(payload.get("sub")))
    except (TypeError, ValueError) as exc:
        raise AuthError("TOKEN_INVALID", "Your session is invalid.") from exc


def get_request_db(
    identity: uuid.UUID = Depends(get_token_identity),
) -> Generator[Session, None, None]:
    """Yield the single request-scoped Session with the authenticated user set.

    The user GUC is derived from the verified token before the first query, so
    the ``users``/``clinic_memberships`` RLS policies can see the caller. The
    clinic GUC is deliberately not set here; ``get_clinic_context`` sets it only
    after validating an active membership.

    Lifecycle: routes/services own ``commit()``; this dependency owns rollback
    and close. The transaction-local GUCs cannot leak to a pooled connection.
    """
    yield from create_request_session(identity)


def get_platform_db(
    identity: uuid.UUID = Depends(get_token_identity),
) -> Generator[Session, None, None]:
    """Yield the platform-administration session with the verified user set.

    Authentication (loading the user row) still happens on the ordinary runtime
    session. Only the F12-F15 call path uses this dedicated credential, whose
    DSN is never exposed to clinic-facing requests. If the DSN is absent the
    route fails closed with 503; it never falls back to the runtime engine.
    """
    try:
        yield from create_platform_request_session(identity)
    except PlatformDatabaseNotConfigured as exc:
        raise AppError(
            503,
            "PLATFORM_UNAVAILABLE",
            "Platform administration is temporarily unavailable.",
        ) from exc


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
