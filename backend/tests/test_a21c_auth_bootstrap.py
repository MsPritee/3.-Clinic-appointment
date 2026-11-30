"""A2.1c — session-first trusted bootstrap before protected User lookups."""

from __future__ import annotations

import uuid
from contextlib import contextmanager

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import auth as auth_api
from app.core.errors import AuthError
from app.core.security import decode_access_token
from app.db.session import TRUSTED_CONTEXT_KEY
from app.services import auth as auth_service
from tests.conftest import login

OWNER = "owner@sunrise.demo"
OTHER = "owner@lakeside.demo"


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def test_user_lookup_happens_only_with_trusted_context(client, monkeypatch) -> None:
    original = auth_api.user_by_id
    seen = []

    def spy(db: Session, user_id: uuid.UUID):
        assert db.info.get(TRUSTED_CONTEXT_KEY) is not None, "User lookup before trusted context"
        trusted = db.execute(text("SELECT app.trusted_user_id()")).scalar_one()
        assert trusted == user_id
        seen.append(user_id)
        return original(db, user_id)

    monkeypatch.setattr(auth_api, "user_by_id", spy)
    payload = login(client, OWNER)
    assert payload["user"]["email"] == OWNER
    assert seen


def test_context_identity_comes_from_proof_not_forged_guc(db: Session, admin_db: Session) -> None:
    identity = auth_service.authenticate(db, OWNER, "DemoPass123!")
    refresh_token, session_id, context_raw = auth_service.create_session(
        db, identity.user_id, identity.password_hash
    )
    forged = _user_id(admin_db, OTHER)
    db.execute(text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(forged)})
    with auth_service.establish_response_context(db, session_id, context_raw):
        assert db.execute(text("SELECT app.trusted_user_id()")).scalar_one() == identity.user_id
        user = auth_service.user_by_id(db, identity.user_id)
        assert user.email == OWNER
    db.rollback()


def test_response_context_rejects_invalid_proof(db: Session) -> None:
    with pytest.raises(AuthError):
        with auth_service.establish_response_context(db, uuid.uuid4(), "x" * 43):
            pass
    db.rollback()


def test_refresh_binds_only_the_new_session_proof(client, monkeypatch) -> None:
    captured = []
    original = auth_api.establish_response_context

    @contextmanager
    def spy(db: Session, session_id: uuid.UUID, proof: str):
        captured.append((session_id, proof))
        with original(db, session_id, proof):
            yield

    monkeypatch.setattr(auth_api, "establish_response_context", spy)
    first = login(client, OWNER)
    old_sid = uuid.UUID(str(decode_access_token(first["access_token"])["sid"]))
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200, response.text
    new_sid = uuid.UUID(str(decode_access_token(response.json()["access_token"])["sid"]))
    assert new_sid != old_sid
    assert captured[-1][0] == new_sid
    assert captured[0][0] == old_sid
