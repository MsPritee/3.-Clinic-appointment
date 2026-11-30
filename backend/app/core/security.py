import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()

# Fixed hash used to keep the login response time constant when no user row
# exists. It is never a valid credential for any account.
DUMMY_PASSWORD_HASH = password_hash.hash("clinicflow-dummy-password-not-an-account")

ALGORITHM = "HS256"
ACCESS_TOKEN_TYPE = "access"
ACCESS_TOKEN_VERSION = 2
# A SHA-256 context hash is 64 lowercase hex characters.
_CONTEXT_HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")
# A canonical UUID string (8-4-4-4-12).
_UUID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def utcnow() -> datetime:
    return datetime.now(UTC)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        return False


def create_access_token(
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    context_raw: str,
    expires_minutes: int | None = None,
) -> tuple[str, int]:
    """Issue a version-2, proof-bound access token.

    ``session_id`` and ``context_raw`` are required: every authenticated
    access token must carry ``ver == 2`` with a valid ``sid`` and ``ctx``.
    There is no context-less or legacy (v1) issuance path. The raw context
    proof is hashed into ``ctx``; the raw proof is never placed in the JWT.
    """
    if not isinstance(user_id, uuid.UUID):
        raise ValueError("user_id must be a UUID")
    if not isinstance(session_id, uuid.UUID):
        raise ValueError("session_id must be a UUID")
    if not isinstance(context_raw, str) or not context_raw or context_raw != context_raw.strip():
        raise ValueError("context_raw must be a non-empty string without surrounding whitespace")
    expires_in = (expires_minutes or settings.access_token_minutes) * 60
    now = utcnow()
    context_hash = hashlib.sha256(("ctx:" + context_raw).encode("utf-8")).hexdigest()
    payload = {
        "sub": str(user_id),
        "type": ACCESS_TOKEN_TYPE,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=expires_in)).timestamp()),
        "jti": secrets.token_hex(8),
        "ver": ACCESS_TOKEN_VERSION,
        "sid": str(session_id),
        "ctx": context_hash,
    }
    token = jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)
    return token, expires_in


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise ValueError("TOKEN_EXPIRED") from exc
    except jwt.PyJWTError as exc:
        raise ValueError("TOKEN_INVALID") from exc
    if not isinstance(payload, dict):
        raise ValueError("TOKEN_INVALID")
    # Token type.
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise ValueError("TOKEN_INVALID")
    # Subject must be a canonical user id.
    sub = payload.get("sub")
    if not isinstance(sub, str) or _UUID_PATTERN.fullmatch(sub) is None:
        raise ValueError("TOKEN_INVALID")
    # Strict version enforcement: only v2 is supported; missing/legacy/unknown
    # versions are rejected.
    if payload.get("ver") != ACCESS_TOKEN_VERSION:
        raise ValueError("TOKEN_INVALID")
    # Session id must be a canonical UUID string.
    sid = payload.get("sid")
    if not isinstance(sid, str) or _UUID_PATTERN.fullmatch(sid) is None:
        raise ValueError("TOKEN_INVALID")
    # Context proof hash must be the SHA-256 hex digest, never the raw proof.
    ctx = payload.get("ctx")
    if not isinstance(ctx, str) or _CONTEXT_HASH_PATTERN.fullmatch(ctx) is None:
        raise ValueError("TOKEN_INVALID")
    # jti must be a non-empty string.
    jti = payload.get("jti")
    if not isinstance(jti, str) or not jti:
        raise ValueError("TOKEN_INVALID")
    # iat and exp must be integers with sane ordering.
    iat = payload.get("iat")
    exp = payload.get("exp")
    if not isinstance(iat, int) or isinstance(iat, bool):
        raise ValueError("TOKEN_INVALID")
    if not isinstance(exp, int) or isinstance(exp, bool):
        raise ValueError("TOKEN_INVALID")
    if exp <= iat:
        raise ValueError("TOKEN_INVALID")
    return payload


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# Purpose slugs are part of the dedupe-key preimage, so they must not contain
# the ``:`` separator used to join the fields.
_PURPOSE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def auth_token_dedupe_key(purpose: str, user_id: uuid.UUID | str, token: str) -> str:
    """Return ``<purpose>:<sha256(purpose:user_id:token)>``.

    The digest is deterministic and one-way, and deliberately includes the
    purpose and the canonical user id so the same token can never collide
    across purposes or accounts. Raw authentication tokens must never be
    stored in ``notification_outbox.dedupe_key``.

    Contract: ``purpose`` is a lowercase slug (letters, digits, underscore),
    ``user_id`` is a UUID, and ``token`` is a non-empty string without leading
    or trailing whitespace. Invalid input raises ``ValueError``.
    """
    if not isinstance(purpose, str) or not _PURPOSE_PATTERN.fullmatch(purpose):
        raise ValueError("purpose must be a lowercase slug")
    if not isinstance(token, str) or not token or token != token.strip():
        raise ValueError("token must be a non-empty string without surrounding whitespace")
    try:
        normalised_user_id = str(uuid.UUID(str(user_id)))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("user_id must be a UUID") from exc
    digest = hashlib.sha256(f"{purpose}:{normalised_user_id}:{token}".encode()).hexdigest()
    return f"{purpose}:{digest}"
