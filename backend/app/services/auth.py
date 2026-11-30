import secrets
import uuid
from contextlib import contextmanager
from datetime import timedelta
from typing import NamedTuple

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import (
    AppError,
    AuthError,
    ConflictError,
    ValidationError,
)
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    utcnow,
    verify_password,
)
from app.db.session import (
    AuthDatabaseNotConfigured,
    create_auth_session,
    set_trusted_user_context,
    set_user_context,
)
from app.models.enums import ClinicStatus
from app.models.identity import User
from app.schemas.auth import AuthResponse, MeResponse, RegisterRequest, UserOut
from app.services.patients import find_or_create_patient
from app.services.tenancy import accesses_for_user, get_clinic_by_slug, is_platform_admin


def normalize_email(email: str) -> str:
    return email.strip().lower()


class AuthenticatedIdentity(NamedTuple):
    """Minimal identity returned by credential verification (no User row read)."""

    user_id: uuid.UUID
    password_hash: str


class RecoveryIdentity(NamedTuple):
    """Minimum account identity required to start a password reset (K-07)."""

    user_id: uuid.UUID
    email: str
    full_name: str
    is_active: bool


def recovery_identity(email: str) -> RecoveryIdentity | None:
    """Resolve one account for anonymous password recovery (K-07).

    The runtime credential has no anonymous visibility on ``public.users``
    (``users_read_self`` requires ``app.current_user_id()``), so the lookup runs
    through the narrowly scoped ``app.auth_user_for_recovery`` function on the
    dedicated authentication credential. That function returns only the fields
    this workflow needs; no password hash or token material crosses the
    boundary, and the runtime never gains access to ``users``.

    A missing authentication configuration fails closed as ``AUTH_UNAVAILABLE``
    so the route cannot claim a message was queued.
    """
    normalized = normalize_email(email)
    try:
        auth_db = create_auth_session()
    except AuthDatabaseNotConfigured:
        raise AppError(
            503,
            "AUTH_UNAVAILABLE",
            "Password recovery is temporarily unavailable. Please try again later.",
        ) from None
    try:
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, email, full_name, is_active "
                    "FROM app.auth_user_for_recovery(:email)"
                ),
                {"email": normalized},
            )
            .mappings()
            .first()
        )
    finally:
        auth_db.close()
    if row is None:
        return None
    return RecoveryIdentity(
        user_id=uuid.UUID(str(row["user_id"])),
        email=row["email"],
        full_name=row["full_name"],
        is_active=bool(row["is_active"]),
    )


def user_out(user: User) -> UserOut:
    return UserOut.model_validate(user)


def build_auth_response(
    db: Session, user: User, access_token: str, expires_in: int
) -> AuthResponse:
    return AuthResponse(
        access_token=access_token,
        expires_in=expires_in,
        user=user_out(user),
        clinics=accesses_for_user(db, user),
        is_platform_admin=is_platform_admin(db, user.id),
    )


def me_response(db: Session, user: User) -> MeResponse:
    return MeResponse(
        user=user_out(user),
        clinics=accesses_for_user(db, user),
        is_platform_admin=is_platform_admin(db, user.id),
    )


@contextmanager
def establish_response_context(db: Session, session_id: uuid.UUID, context_raw: str):
    """Validate a freshly persisted session proof and bind trusted context to ``db``.

    A2.1c: call this BEFORE any protected ``User`` lookup. The definer function
    re-validates the session/proof/expiry; no cached state is treated as proof.
    Cleanup is owned by the request dependency (get_db / create_request_session)
    so the context remains available for the whole response, including commits.
    """
    nonce = secrets.token_urlsafe(16)
    try:
        db.execute(
            text("SELECT app.begin_request_context(:sid, :raw, :nonce)"),
            {"sid": session_id, "raw": context_raw, "nonce": nonce},
        )
        set_trusted_user_context(db, session_id, context_raw, nonce)
        user_id = db.execute(text("SELECT app.trusted_user_id()")).scalar_one()
        if user_id is None:
            raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.")
        set_user_context(db, user_id)
    except Exception as exc:
        db.rollback()
        raise AuthError("AUTH_CONTEXT_REQUIRED", "Authentication context is required.") from exc
    yield


def create_session(
    db: Session,
    user_id: uuid.UUID,
    password_hash: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> str:
    """Issue a refresh token and create its session through the auth function.

    SR-02 Phase 0.6 / O3 v2: refresh-token session creation is the account-takeover
    primitive, so it must not be reachable through ordinary table DML. The insert
    therefore runs through ``app.auth_create_session`` (F9 v2) — a ``SECURITY
    DEFINER`` function owned by ``clinicflow_definer`` with a pinned
    ``search_path``, whose ``EXECUTE`` grant is exclusive to the dedicated
    ``clinicflow_auth`` credential. F9 v2 also writes the ``app_private``
    context row atomically and binds the session to the verified password hash.
    The runtime credential no longer holds any ``auth_sessions`` privilege, so the
    insert must not go through the caller's session here.

    The raw context proof is generated here with a CSPRNG and echoed back by F9;
    it is never persisted (only its domain-separated hash is stored).
    """
    raw_token = generate_refresh_token()
    context_raw = secrets.token_urlsafe(32)
    auth_db = create_auth_session()
    try:
        row = (
            auth_db.execute(
                text(
                    "SELECT session_id, context_raw FROM app.auth_create_session("
                    ":user_id, :token_hash, :context_raw, :password_hash, "
                    ":expires_at, :user_agent, :ip)"
                ),
                {
                    "user_id": user_id,
                    "token_hash": hash_token(raw_token),
                    "context_raw": context_raw,
                    "password_hash": password_hash,
                    "expires_at": utcnow() + timedelta(days=settings.refresh_token_days),
                    "user_agent": (user_agent or "")[:512] or None,
                    "ip": ip_address,
                },
            )
            .mappings()
            .one()
        )
        auth_db.commit()
    finally:
        auth_db.close()

    if row["context_raw"] != context_raw:
        # Bootstrap failure: revoke the half-created session and fail closed.
        revoke_session(db, raw_token)
        raise AppError(503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable.")
    return raw_token, row["session_id"], context_raw


def authenticate(
    db: Session, email: str, password: str
) -> AuthenticatedIdentity:
    """Verify credentials through F1 without any protected ``User`` row read.

    Identity and password hash come from the dedicated auth credential only.
    The runtime session is not used for a user lookup until a session proof has
    been created and ``establish_response_context`` has been entered.
    """
    normalized_email = normalize_email(email)

    try:
        auth_db = create_auth_session()
    except AuthDatabaseNotConfigured:
        # Fail closed without revealing configuration details. The login route
        # maps this to 503 AUTH_UNAVAILABLE.
        raise AppError(
            503,
            "AUTH_UNAVAILABLE",
            "Sign-in is temporarily unavailable. Please try again later.",
        ) from None

    try:
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, password_hash, is_active, is_verified "
                    "FROM app.auth_credential_for_login(:email)"
                ),
                {"email": normalized_email},
            )
            .mappings()
            .first()
        )
        credential = dict(row) if row is not None else None
    finally:
        auth_db.close()

    if credential is None:
        # Constant-time dummy verification so a missing account and a wrong
        # password take the same path.
        verify_password(password, DUMMY_PASSWORD_HASH)
        raise AuthError("INVALID_CREDENTIALS", "Invalid email or password.")

    if not verify_password(password, credential["password_hash"]):
        raise AuthError("INVALID_CREDENTIALS", "Invalid email or password.")

    if not credential["is_active"]:
        raise AuthError("ACCOUNT_DISABLED", "This account is disabled.")

    # Phase 1 N7c: F2 (record last login) executes on the dedicated authentication
    # credential; the runtime principal no longer holds EXECUTE on the function.
    auth_db = create_auth_session()
    try:
        auth_db.execute(
            text("SELECT app.auth_record_login(:user_id)"), {"user_id": credential["user_id"]}
        )
        auth_db.commit()
    finally:
        auth_db.close()

    return AuthenticatedIdentity(
        user_id=uuid.UUID(str(credential["user_id"])),
        password_hash=credential["password_hash"],
    )


def register(db: Session, payload: RegisterRequest) -> tuple[User, str, uuid.UUID, str]:
    email = normalize_email(payload.email)
    password_hash = hash_password(payload.password)

    # F25: create the central user identity through the dedicated authentication
    # principal only. No session, patient or clinic membership is created here.
    try:
        auth_db = create_auth_session()
    except AuthDatabaseNotConfigured:
        raise AppError(
            503,
            "AUTH_UNAVAILABLE",
            "Sign-in is temporarily unavailable. Please try again later.",
        ) from None
    try:
        row = (
            auth_db.execute(
                text(
                    "SELECT status, user_id FROM app.auth_register_user("
                    ":email, :password_hash, :full_name, :phone)"
                ),
                {
                    "email": email,
                    "password_hash": password_hash,
                    "full_name": payload.full_name,
                    "phone": payload.phone,
                },
            )
            .mappings()
            .one()
        )
        auth_db.commit()
    finally:
        auth_db.close()

    if row["status"] == "email_taken":
        raise ConflictError("EMAIL_TAKEN", "An account with this email already exists.")
    if row["status"] != "ok" or row["user_id"] is None:
        raise AppError(503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable.")

    user_id = uuid.UUID(str(row["user_id"]))
    refresh_token, session_id, context_raw = create_session(db, user_id, password_hash)
    # A2.1c: trusted context must exist before any protected User read/write.
    with establish_response_context(db, session_id, context_raw):
        user = user_by_id(db, user_id)
        if payload.clinic_slug:
            clinic = get_clinic_by_slug(db, payload.clinic_slug)
            if clinic.status != ClinicStatus.active:
                raise ValidationError("This clinic is not accepting registrations.")
            find_or_create_patient(
                db,
                clinic,
                full_name=payload.full_name,
                phone=payload.phone,
                email=email,
                user=user,
            )
        db.commit()
    return user, refresh_token, session_id, context_raw


def rotate_session(
    db: Session, raw_token: str
) -> tuple[uuid.UUID, str, uuid.UUID, str]:
    """Rotate a refresh token through ``app.auth_rotate_session`` (F7).

    The function locks the token row, distinguishes reuse from expiry, revokes
    the whole family on reuse, and inserts the replacement session. The app
    never reads or writes ``auth_sessions`` for this transition.

    SR-02 Phase 1 N7b: the runtime principal no longer holds ``EXECUTE`` on the
    F7 function, so the rotation itself runs on a short-lived session bound to the
    dedicated authentication credential (``clinicflow_auth``) — the same pattern the
    Phase 0.6 session-creation primitive uses. The post-rotation user context and
    tenant read continue on the caller's runtime session.
    """
    new_token = generate_refresh_token()
    new_context_raw = secrets.token_urlsafe(32)
    auth_db = create_auth_session()
    try:
        # A2.0: drop any ledger context bound to the session being rotated.
        auth_db.execute(
            text("SELECT app.invalidate_request_contexts(:token_hash)"),
            {"token_hash": hash_token(raw_token)},
        )
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, status, session_id, new_context_raw "
                    "FROM app.auth_rotate_session("
                    ":old_hash, :new_hash, :new_context_raw, :expires_at, "
                    ":user_agent, :ip)"
                ),
                {
                    "old_hash": hash_token(raw_token),
                    "new_hash": hash_token(new_token),
                    "new_context_raw": new_context_raw,
                    "expires_at": utcnow() + timedelta(days=settings.refresh_token_days),
                    "user_agent": None,
                    "ip": None,
                },
            )
            .mappings()
            .first()
        )
        auth_db.commit()
    finally:
        auth_db.close()

    status = row["status"] if row is not None else "invalid"

    if status == "reused":
        db.commit()
        raise AuthError("SESSION_REUSED", "Your session is no longer valid. Please sign in again.")
    if status == "expired":
        raise AuthError("SESSION_EXPIRED", "Your session has expired. Please sign in again.")
    if status == "disabled":
        raise AuthError("ACCOUNT_DISABLED", "This account is disabled.")
    if status != "ok" or row is None or row["user_id"] is None:
        raise AuthError("SESSION_INVALID", "Your session has expired. Please sign in again.")

    if row.get("new_context_raw") != new_context_raw:
        revoke_session(db, new_token)
        raise AppError(503, "AUTH_UNAVAILABLE", "Sign-in is temporarily unavailable.")

    # A2.1c: no protected User read here. The route establishes context with the
    # NEW proof before resolving the User row.
    return (
        uuid.UUID(str(row["user_id"])),
        new_token,
        uuid.UUID(str(row["session_id"])),
        new_context_raw,
    )


def revoke_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    # Phase 1 N7c: F8 (revoke session) executes on the dedicated authentication
    # credential; the runtime principal no longer holds EXECUTE on the function.
    auth_db = create_auth_session()
    try:
        # A2.0: invalidate ledger rows for the session being revoked before the
        # revocation itself; the session row still exists at this point.
        auth_db.execute(
            text("SELECT app.invalidate_request_contexts(:token_hash)"),
            {"token_hash": hash_token(raw_token)},
        )
        auth_db.execute(
            text("SELECT app.auth_revoke_session(:token_hash)"),
            {"token_hash": hash_token(raw_token)},
        )
        auth_db.commit()
    finally:
        auth_db.close()


def create_auth_token(user_id: uuid.UUID, purpose: str) -> str:
    raw = generate_refresh_token()
    expires_at = utcnow() + timedelta(minutes=30)
    # F24: issue the token through the dedicated authentication principal. The
    # raw token is never persisted; only its hash is stored. No runtime DML.
    auth_db = create_auth_session()
    try:
        auth_db.execute(
            text("SELECT app.auth_issue_token(:user_id, :purpose, :token_hash, :expires_at)"),
            {
                "user_id": user_id,
                "purpose": purpose,
                "token_hash": hash_token(raw),
                "expires_at": expires_at,
            },
        )
        auth_db.commit()
    finally:
        auth_db.close()
    return raw


def request_password_reset(email: str) -> tuple[RecoveryIdentity, str] | None:
    """Start a password reset for an existing, active account.

    Returns the resolved identity and the raw reset token, or ``None`` when the
    address is unknown or the account is inactive. The caller keeps the generic
    public response so both outcomes stay externally indistinguishable.
    """
    identity = recovery_identity(email)
    if identity is None or not identity.is_active:
        return None
    return identity, create_auth_token(identity.user_id, "password_reset")


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    new_password_hash = hash_password(new_password)
    auth_db = create_auth_session()
    try:
        row = (
            auth_db.execute(
                text(
                    "SELECT user_id, status FROM app.auth_consume_reset_token("
                    ":token_hash, :new_password_hash)"
                ),
                {"token_hash": hash_token(raw_token), "new_password_hash": new_password_hash},
            )
            .mappings()
            .first()
        )
        auth_db.commit()
    finally:
        auth_db.close()

    status = row["status"] if row is not None else "invalid"
    if status == "reused":
        raise ValidationError("This reset link is invalid or has expired.")
    if status == "expired":
        raise ValidationError("This reset link is invalid or has expired.")
    if status == "invalid":
        raise ValidationError("This reset link is invalid or has expired.")
    if status != "ok":
        raise ValidationError("This reset link is invalid or has expired.")


def verify_email(db: Session, raw_token: str) -> None:
    auth_db = create_auth_session()
    try:
        row = (
            auth_db.execute(
                text("SELECT user_id, status FROM app.auth_consume_verify_token(:token_hash)"),
                {"token_hash": hash_token(raw_token)},
            )
            .mappings()
            .first()
        )
        auth_db.commit()
    finally:
        auth_db.close()

    status = row["status"] if row is not None else "invalid"
    if status == "reused":
        raise ValidationError("This verification link is invalid or has expired.")
    if status == "expired":
        raise ValidationError("This verification link is invalid or has expired.")
    if status == "invalid":
        raise ValidationError("This verification link is invalid or has expired.")
    if status != "ok":
        raise ValidationError("This verification link is invalid or has expired.")


def issue_verification(db: Session, user: User) -> str:
    raw = create_auth_token(user.id, "email_verification")
    db.commit()
    return raw


def access_token_for(
    user: User, session_id: uuid.UUID, context_raw: str
) -> tuple[str, int]:
    return create_access_token(user.id, session_id, context_raw)


def user_by_id(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("ACCOUNT_DISABLED", "This account is disabled.")
    return user
