"""A2.1b — trusted platform-admin identity and auth-flow context evidence."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.session import TRUSTED_CONTEXT_KEY, end_trusted_context
from tests import conftest
from tests.conftest import login

PLATFORM = "platform@clinicflow.dev"
OWNER = "owner@sunrise.demo"


def _user_id(admin_db: Session, email: str) -> uuid.UUID:
    value = admin_db.execute(
        text("SELECT id FROM users WHERE email = :e"), {"e": email}
    ).scalar_one()
    return uuid.UUID(str(value))


def test_login_preserves_platform_admin_flag(client) -> None:
    payload = login(client, PLATFORM)
    assert payload["is_platform_admin"] is True


def test_refresh_preserves_platform_admin_flag(client) -> None:
    login(client, PLATFORM)
    response = client.post("/api/v1/auth/refresh")
    assert response.status_code == 200, response.text
    assert response.json()["is_platform_admin"] is True


def test_me_preserves_platform_admin_flag(client) -> None:
    identity = login(client, PLATFORM)
    response = client.get("/api/v1/auth/me", headers=identity["headers"])
    assert response.status_code == 200, response.text
    assert response.json()["is_platform_admin"] is True


def test_platform_http_routes_still_work(client) -> None:
    identity = login(client, PLATFORM)
    response = client.get("/api/v1/platform/stats", headers=identity["headers"])
    assert response.status_code == 200, response.text


def test_ordinary_user_login_flag_is_false(client) -> None:
    payload = login(client, OWNER)
    assert payload["is_platform_admin"] is False


def test_forged_guc_cannot_grant_platform_admin(db: Session, admin_db: Session) -> None:
    platform_id = _user_id(admin_db, PLATFORM)
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    db.execute(
        text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(platform_id)}
    )
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False
    db.rollback()


def test_missing_context_fails_closed(db: Session, admin_db: Session) -> None:
    platform_id = _user_id(admin_db, PLATFORM)
    conftest.establish_trusted_context(db, admin_db, platform_id)
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is True
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()
    end_trusted_context(db)  # A2.3-prep: clear cached artifacts and all backend rows
    db.execute(
        text("SELECT set_config('app.current_user_id', :v, true)"), {"v": str(platform_id)}
    )
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False
    db.rollback()


def test_expired_context_fails_closed(db: Session, admin_db: Session) -> None:
    platform_id = _user_id(admin_db, PLATFORM)
    conftest.establish_trusted_context(db, admin_db, platform_id)
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is True
    # A2.3-prep re-establishes a ledger row from the persisted proof on every
    # new backend. Expire the PROOF so re-establishment itself must fail closed.
    cached = db.info[TRUSTED_CONTEXT_KEY]
    admin_db.execute(
        text("UPDATE auth_sessions SET expires_at = now() - interval '1 minute' WHERE id = :s"),
        {"s": cached["session_id"]},
    )
    admin_db.commit()
    with pytest.raises(DBAPIError) as exc:
        db.execute(
            text("SELECT app.begin_request_context(:s, :c, :n)"),
            {
                "s": cached["session_id"],
                "c": cached["proof"],
                "n": uuid.uuid4().hex,
            },
        )
    assert getattr(exc.value.orig, "sqlstate", None) == "42501"
    db.rollback()
    end_trusted_context(db)


def test_public_context_cannot_be_used_as_user_identity(
    db: Session, admin_db: Session
) -> None:
    clinic_id = admin_db.execute(
        text("SELECT id FROM clinics WHERE slug = 'sunrise'")
    ).scalar_one()
    db.execute(
        text("SELECT app.begin_public_context(:c, :n)"),
        {"c": clinic_id, "n": uuid.uuid4().hex},
    )
    db.commit()
    db.execute(
        text("SELECT app.begin_public_context(:c, :n)"),
        {"c": clinic_id, "n": uuid.uuid4().hex},
    )
    db.commit()
    assert db.execute(text("SELECT app.is_platform_admin()")).scalar_one() is False
    db.execute(text("SELECT app.end_request_context()"))
    db.commit()


def test_platform_role_cannot_execute_f11_directly(platform_db: Session) -> None:
    with pytest.raises(DBAPIError) as exc:
        platform_db.execute(text("SELECT app.is_platform_admin()"))
    assert "permission denied" in str(exc.value).lower()
    platform_db.rollback()
