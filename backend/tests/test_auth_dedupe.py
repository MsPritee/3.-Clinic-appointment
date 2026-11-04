"""B3 partial: authentication tokens are digested before entering dedupe keys.

These are pure unit tests for the key helper; the outbox body still contains
the raw token and worker visibility/expiry are explicitly out of scope.
"""
import hashlib
import re
import uuid

import pytest

from app.core.security import auth_token_dedupe_key

USER_ID = uuid.UUID("11111111-2222-3333-4444-555555555555")
TOKEN = "raw-reset-token-abc123"
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]*:[0-9a-f]{64}$")


def _expected(purpose: str, user_id: uuid.UUID, token: str) -> str:
    digest = hashlib.sha256(f"{purpose}:{user_id}:{token}".encode()).hexdigest()
    return f"{purpose}:{digest}"


def test_documented_format_and_digest() -> None:
    key = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)

    assert KEY_PATTERN.fullmatch(key)
    assert key == _expected("password_reset", USER_ID, TOKEN)
    assert key == (
        "password_reset:"
        "5221cbe645970064093963b18fae96e9e06660108753e02d50e47c5bcb6e0408"
    )


def test_deterministic_for_identical_inputs() -> None:
    first = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)
    second = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)

    assert first == second
    assert first == _expected("password_reset", USER_ID, TOKEN)


def test_different_tokens_produce_different_keys() -> None:
    first = auth_token_dedupe_key("password_reset", USER_ID, "token-one")
    second = auth_token_dedupe_key("password_reset", USER_ID, "token-two")

    assert first != second


def test_different_purposes_produce_different_keys() -> None:
    reset = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)
    verify = auth_token_dedupe_key("email_verification", USER_ID, TOKEN)

    assert reset != verify
    assert reset.startswith("password_reset:")
    assert verify.startswith("email_verification:")


def test_different_users_produce_different_keys() -> None:
    other_user = uuid.UUID("99999999-8888-7777-6666-555555555555")
    first = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)
    second = auth_token_dedupe_key("password_reset", other_user, TOKEN)

    assert first != second


def test_raw_token_absent_and_not_human_readable() -> None:
    key = auth_token_dedupe_key("email_verification", USER_ID, TOKEN)
    purpose, digest = key.split(":", 1)

    assert purpose == "email_verification"
    assert TOKEN not in key
    assert TOKEN not in digest
    # Guard against a helper regression that only hashes part of the token.
    assert all(fragment not in key for fragment in ("raw", "reset", "abc123"))


def test_string_and_uuid_user_ids_are_equivalent() -> None:
    from_uuid = auth_token_dedupe_key("password_reset", USER_ID, TOKEN)
    from_string = auth_token_dedupe_key("password_reset", str(USER_ID).upper(), TOKEN)

    assert from_uuid == from_string


@pytest.mark.parametrize("purpose", ["", "Password_Reset", "password reset", "password:reset", 1])
def test_invalid_purpose_is_rejected(purpose: object) -> None:
    with pytest.raises(ValueError, match="purpose"):
        auth_token_dedupe_key(purpose, USER_ID, TOKEN)  # type: ignore[arg-type]


@pytest.mark.parametrize("token", ["", "   ", " token", "token ", None, 123])
def test_invalid_token_is_rejected(token: object) -> None:
    with pytest.raises(ValueError, match="token"):
        auth_token_dedupe_key("password_reset", USER_ID, token)  # type: ignore[arg-type]


@pytest.mark.parametrize("user_id", ["not-a-uuid", "", None, 123])
def test_invalid_user_id_is_rejected(user_id: object) -> None:
    with pytest.raises(ValueError, match="user_id"):
        auth_token_dedupe_key("password_reset", user_id, TOKEN)  # type: ignore[arg-type]
