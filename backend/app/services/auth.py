import uuid
from datetime import timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import (
    AppError,
    AuthError,
    ConflictError,
    NotFoundError,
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
    allow_user_security_updates,
    create_auth_session,
    set_user_context,
)
from app.models.enums import AuthTokenPurpose, ClinicStatus
from app.models.identity import AuthSession, AuthToken, User
from app.schemas.auth import AuthResponse, MeResponse, RegisterRequest, UserOut
from app.services.patients import find_or_create_patient
from app.services.tenancy import accesses_for_user, get_clinic_by_slug, is_platform_admin


def normalize_email(email: str) -> str:
    return email.strip().lower()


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


def create_session(
    db: Session, user: User, user_agent: str | None = None, ip_address: str | None = None
) -> str:
    """Issue a refresh token and create its session through the auth function.

    SR-02 Phase 0.6: refresh-token session creation is the account-takeover
    primitive, so it must not be reachable through ordinary table DML. The insert
    therefore runs through ``app.auth_create_session`` — a ``SECURITY DEFINER``
    function owned by ``clinicflow_definer`` with a pinned ``search_path``, whose
    ``EXECUTE`` grant is exclusive to the dedicated ``clinicflow_auth`` credential.
    The runtime credential no longer holds any ``auth_sessions`` privilege, so the
    insert must not go through the caller's session here.
    """
    raw_token = generate_refresh_token()
    auth_db = create_auth_session()
    try:
        auth_db.execute(
            text(
                "SELECT app.auth_create_session("
                ":user_id, :token_hash, :expires_at, :user_agent, :ip)"
            ),
            {
                "user_id": user.id,
                "token_hash": hash_token(raw_token),
                "expires_at": utcnow() + timedelta(days=settings.refresh_token_days),
                "user_agent": (user_agent or "")[:512] or None,
                "ip": ip_address,
            },
        )
        auth_db.commit()
    finally:
        auth_db.close()
    return raw_token


def authenticate(db: Session, email: str, password: str) -> User:
    """Verify one password through ``app.auth_credential_for_login`` (F1).

    F1 runs on a short-lived session bound to the dedicated authentication
    credential (SR-02 Phase 0.3). That credential is the only one allowed to
    read password hashes, and the session is closed before password
    verification so the high-value connection is not held for the rest of the
    request. The remaining lifecycle (F2, ``user_by_id``, session creation and
    the login response) stays on the caller's runtime session because it needs
    the tenant policies.

    The function returns only the material needed for the check. The identity
    used for the response is derived from the returned row, never from the
    request, and the user RLS context is set only after a successful check.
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

    set_user_context(db, credential["user_id"])
    db.execute(
        text("SELECT app.auth_record_login(:user_id)"), {"user_id": credential["user_id"]}
    )
    return user_by_id(db, credential["user_id"])


def register(db: Session, payload: RegisterRequest) -> tuple[User, str]:
    email = normalize_email(payload.email)
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("EMAIL_TAKEN", "An account with this email already exists.")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        is_verified=False,
    )
    db.add(user)
    db.flush()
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
    refresh_token = create_session(db, user)
    db.commit()
    return user, refresh_token


def rotate_session(db: Session, raw_token: str) -> tuple[User, str]:
    """Rotate a refresh token through ``app.auth_rotate_session`` (F7).

    The function locks the token row, distinguishes reuse from expiry, revokes
    the whole family on reuse, and inserts the replacement session. The app
    never reads or writes ``auth_sessions`` for this transition.
    """
    new_token = generate_refresh_token()
    row = (
        db.execute(
            text(
                "SELECT user_id, status FROM app.auth_rotate_session("
                ":old_hash, :new_hash, :expires_at, :user_agent, :ip)"
            ),
            {
                "old_hash": hash_token(raw_token),
                "new_hash": hash_token(new_token),
                "expires_at": utcnow() + timedelta(days=settings.refresh_token_days),
                "user_agent": None,
                "ip": None,
            },
        )
        .mappings()
        .first()
    )
    status = row["status"] if row is not None else "invalid"

    if status == "reused":
        # F7 revoked every live session of this user; persist before raising.
        db.commit()
        raise AuthError("SESSION_REUSED", "Your session is no longer valid. Please sign in again.")
    if status == "expired":
        raise AuthError("SESSION_EXPIRED", "Your session has expired. Please sign in again.")
    if status == "disabled":
        raise AuthError("ACCOUNT_DISABLED", "This account is disabled.")
    if status != "ok" or row is None or row["user_id"] is None:
        raise AuthError("SESSION_INVALID", "Your session has expired. Please sign in again.")

    set_user_context(db, row["user_id"])
    user = user_by_id(db, row["user_id"])
    db.commit()
    return user, new_token


def revoke_session(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    db.execute(
        text("SELECT app.auth_revoke_session(:token_hash)"),
        {"token_hash": hash_token(raw_token)},
    )
    db.commit()


def create_auth_token(db: Session, user: User, purpose: AuthTokenPurpose) -> str:
    raw = generate_refresh_token()
    db.execute(
        AuthToken.__table__.update()
        .where(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=utcnow())
    )
    token = AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=hash_token(raw),
        expires_at=utcnow() + timedelta(minutes=30),
    )
    db.add(token)
    db.flush()
    return raw


def request_password_reset(db: Session, email: str) -> str | None:
    user = db.execute(select(User).where(User.email == normalize_email(email))).scalar_one_or_none()
    if user is None or not user.is_active:
        return None
    return create_auth_token(db, user, AuthTokenPurpose.password_reset)


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    token = db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.purpose == AuthTokenPurpose.password_reset,
        )
    ).scalar_one_or_none()
    if token is None or token.used_at is not None or token.expires_at <= utcnow():
        raise ValidationError("This reset link is invalid or has expired.")
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise NotFoundError("Account not found.")
    with allow_user_security_updates(db):
        user.password_hash = hash_password(new_password)
    token.used_at = utcnow()
    db.execute(
        AuthSession.__table__.update()
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    db.commit()


def verify_email(db: Session, raw_token: str) -> None:
    token = db.execute(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.purpose == AuthTokenPurpose.email_verification,
        )
    ).scalar_one_or_none()
    if token is None or token.used_at is not None or token.expires_at <= utcnow():
        raise ValidationError("This verification link is invalid or has expired.")
    user = db.get(User, token.user_id)
    if user is None:
        raise NotFoundError("Account not found.")
    with allow_user_security_updates(db):
        user.is_verified = True
    token.used_at = utcnow()
    db.commit()


def issue_verification(db: Session, user: User) -> str:
    raw = create_auth_token(db, user, AuthTokenPurpose.email_verification)
    db.commit()
    return raw


def access_token_for(user: User) -> tuple[str, int]:
    return create_access_token(user.id)


def user_by_id(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AuthError("ACCOUNT_DISABLED", "This account is disabled.")
    return user
