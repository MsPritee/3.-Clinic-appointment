from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    REFRESH_COOKIE,
    clear_context_cookie,
    clear_refresh_cookie,
    get_anonymous_request_db,
    get_current_user,
    get_request_db,
    require_trusted_origin,
    set_context_cookie,
    set_refresh_cookie,
)
from app.core.config import settings
from app.core.errors import AuthError
from app.core.security import auth_token_dedupe_key
from app.db.session import get_db
from app.models.identity import User
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.services.auth import (
    access_token_for,
    authenticate,
    build_auth_response,
    create_session,
    establish_response_context,
    issue_verification,
    me_response,
    register,
    request_password_reset,
    reset_password,
    revoke_session,
    rotate_session,
    user_by_id,
    verify_email,
)
from app.services.notifications import enqueue_auth_email

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _frontend_base() -> str:
    origins = settings.cors_origins
    return origins[0] if origins else "http://localhost:5173"


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_account(
    payload: RegisterRequest, response: Response, db: Session = Depends(get_db)
) -> AuthResponse:
    user, refresh_token, session_id, context_raw = register(db, payload)
    access_token, expires_in = access_token_for(user, session_id, context_raw)
    set_refresh_cookie(response, refresh_token)
    set_context_cookie(response, context_raw)
    response.headers["Cache-Control"] = "no-store"
    # register() already established trusted context with this session's proof.
    return build_auth_response(db, user, access_token, expires_in)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_anonymous_request_db),
) -> AuthResponse:
    identity = authenticate(db, payload.email, payload.password)
    refresh_token, session_id, context_raw = create_session(
        db,
        identity.user_id,
        identity.password_hash,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    # A2.1c: establish trusted context from the NEW proof before the User lookup.
    with establish_response_context(db, session_id, context_raw):
        user = user_by_id(db, identity.user_id)
        access_token, expires_in = access_token_for(user, session_id, context_raw)
        set_refresh_cookie(response, refresh_token)
        set_context_cookie(response, context_raw)
        response.headers["Cache-Control"] = "no-store"
        return build_auth_response(db, user, access_token, expires_in)


@router.post(
    "/refresh", response_model=AuthResponse, dependencies=[Depends(require_trusted_origin)]
)
def refresh(
    request: Request, response: Response, db: Session = Depends(get_anonymous_request_db)
) -> AuthResponse:
    raw_token = request.cookies.get(REFRESH_COOKIE)
    if not raw_token:
        raise AuthError("SESSION_MISSING", "Please sign in again.")
    user_id, new_token, session_id, new_context_raw = rotate_session(db, raw_token)
    # A2.1c: bind the NEW proof before any protected User lookup.
    with establish_response_context(db, session_id, new_context_raw):
        user = user_by_id(db, user_id)
        access_token, expires_in = access_token_for(user, session_id, new_context_raw)
        set_refresh_cookie(response, new_token)
        set_context_cookie(response, new_context_raw)
        response.headers["Cache-Control"] = "no-store"
        return build_auth_response(db, user, access_token, expires_in)


@router.post("/logout", response_model=Message, dependencies=[Depends(require_trusted_origin)])
def logout(
    request: Request, response: Response, db: Session = Depends(get_anonymous_request_db)
) -> Message:
    revoke_session(db, request.cookies.get(REFRESH_COOKIE))
    clear_refresh_cookie(response)
    clear_context_cookie(response)
    return Message(message="Signed out.")


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_request_db)) -> MeResponse:
    return me_response(db, user)


@router.post("/forgot-password", response_model=Message)
def forgot_password(payload: ForgotPasswordRequest) -> Message:
    # K-07: anonymous account resolution runs through the restricted
    # app.auth_user_for_recovery function on the dedicated auth credential.
    # The runtime session is not used here, so the public route never needs
    # anonymous visibility on ``users``.
    recovery = request_password_reset(payload.email)
    if recovery is not None:
        identity, token = recovery
        enqueue_auth_email(
            recipient_email=identity.email,
            subject="Reset your ClinicFlow password",
            body=(
                f"Hello {identity.full_name},\n\n"
                f"Reset your password using this link:\n"
                f"{_frontend_base()}/reset-password?token={token}\n\n"
                f"This link expires in 30 minutes. If you did not request it, "
                f"ignore this email."
            ),
            kind="password_reset",
            dedupe_key=auth_token_dedupe_key("password_reset", identity.user_id, token),
        )
    return Message(message="If an account exists for that email, a reset link has been sent.")


@router.post("/reset-password", response_model=Message)
def reset_password_route(payload: ResetPasswordRequest, db: Session = Depends(get_db)) -> Message:
    reset_password(db, payload.token, payload.password)
    return Message(message="Your password has been updated. Sign in with your new password.")


@router.post("/verify-email", response_model=Message)
def verify_email_route(payload: VerifyEmailRequest, db: Session = Depends(get_db)) -> Message:
    verify_email(db, payload.token)
    return Message(message="Your email is verified.")


@router.post("/resend-verification", response_model=Message)
def resend_verification(
    user: User = Depends(get_current_user), db: Session = Depends(get_request_db)
) -> Message:
    if user.is_verified:
        return Message(message="Your email is already verified.")
    token = issue_verification(db, user)
    enqueue_auth_email(
        recipient_email=user.email,
        subject="Verify your ClinicFlow email",
        body=(
            f"Hello {user.full_name},\n\n"
            f"Verify your email using this link:\n"
            f"{_frontend_base()}/verify-email?token={token}\n\n"
            f"This link expires in 30 minutes."
        ),
        kind="email_verification",
        dedupe_key=auth_token_dedupe_key("email_verification", user.id, token),
    )
    db.commit()
    return Message(message="Verification email sent.")
