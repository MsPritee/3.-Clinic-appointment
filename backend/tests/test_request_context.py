"""Stage 3 -- request-scoped session and tenant-context tests.

These tests run against the disposable PostgreSQL cluster with the restricted
runtime role (``clinicflow_rls_runtime``, no SUPERUSER/BYPASSRLS). They prove:

* tenant dependencies receive a real ``Session``, not a generator;
* identity comes from a verified access token and fails closed when absent,
  malformed, or unknown;
* clinic context is only applied after active membership validation;
* a URL clinic id cannot be swapped to reach another clinic's records;
* context survives commits/rollbacks and is replayed on every new transaction;
* savepoint failures do not leave a different clinic context behind;
* a pooled connection used for one clinic cannot expose that context to the
  next request.

Authentication (login) and platform-admin data access remain Stage 4 work, so
tokens here are minted directly with the application's ``create_access_token``.
"""

import os
import re
import secrets
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import (
    get_clinic_context,
    get_db_with_rls_context,
    get_request_db,
)
from app.core.config import settings
from app.core.security import create_access_token, hash_token, utcnow
from app.db.session import (
    CLINIC_CONTEXT_GUC,
    USER_CONTEXT_GUC,
    RLSSession,
    SessionLocal,
    create_auth_session,
    create_request_session,
    set_clinic_context,
    set_user_context,
)
from app.services.tenancy import ClinicContext

pytestmark = pytest.mark.skipif(
    os.environ.get("RLS_ENABLED", "false").lower() != "true",
    reason="Stage 3 tests require RLS_ENABLED=true and the restricted runtime role",
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------


def _user_id(admin_db: Session, email: str) -> str:
    return str(
        admin_db.execute(
            text("SELECT id FROM users WHERE email = :email"), {"email": email}
        ).scalar_one()
    )


def _clinic_id(admin_db: Session, slug: str) -> str:
    return str(
        admin_db.execute(
            text("SELECT id FROM clinics WHERE slug = :slug"), {"slug": slug}
        ).scalar_one()
    )


def _token(email: str, admin_db: Session) -> tuple[str, str, str]:
    user_id = _user_id(admin_db, email)
    auth_db = create_auth_session()
    try:
        password_hash = auth_db.execute(
            text("SELECT password_hash FROM app.auth_credential_for_login(:email)"),
            {"email": email},
        ).scalar_one()
        context_raw = secrets.token_urlsafe(32)
        token_hash = hash_token(secrets.token_urlsafe(48))
        expires_at = utcnow() + timedelta(days=30)
        row = (
            auth_db.execute(
                text(
                    "SELECT session_id, context_raw FROM app.auth_create_session("
                    ":user_id, :token_hash, :context_raw, :password_hash, "
                    ":expires_at, :user_agent, :ip)"
                ),
                {
                    "user_id": uuid.UUID(user_id),
                    "token_hash": token_hash,
                    "context_raw": context_raw,
                    "password_hash": password_hash,
                    "expires_at": expires_at,
                    "user_agent": "pytest",
                    "ip": None,
                },
            )
            .mappings()
            .one()
        )
        auth_db.commit()
        assert str(row["context_raw"]) == context_raw
        session_id = uuid.UUID(str(row["session_id"]))
    finally:
        auth_db.close()
    token, _ = create_access_token(uuid.UUID(user_id), session_id, context_raw)
    return token, user_id, context_raw


def _cookies(context_raw: str) -> dict[str, str]:
    return {"cf_ctx": context_raw}


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _patient_count(admin_db: Session, clinic_id: str) -> int:
    return int(
        admin_db.execute(
            text("SELECT count(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": clinic_id},
        ).scalar_one()
    )


@pytest.fixture(scope="module")
def probe_app() -> FastAPI:
    """Small app that exposes the same tenant dependencies as the real API."""
    application = FastAPI()

    @application.get("/probe/{clinic_id}")
    def probe(
        clinic_id: uuid.UUID,
        context: ClinicContext = Depends(get_clinic_context),
        db: Session = Depends(get_request_db),
    ) -> dict:
        return {
            "is_session": isinstance(db, Session),
            "user_setting": db.execute(
                text("SELECT current_setting(:name, true)"), {"name": USER_CONTEXT_GUC}
            ).scalar(),
            "clinic_setting": db.execute(
                text("SELECT current_setting(:name, true)"), {"name": CLINIC_CONTEXT_GUC}
            ).scalar(),
            "info_clinic": db.info.get("rls_context", {}).get("clinic_id"),
            "clinic_id": str(context.clinic_id),
            "in_transaction": db.in_transaction(),
        }

    with TestClient(application) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Session injection and dependency identity
# ---------------------------------------------------------------------------


class TestRequestSession:
    def test_tenant_dependencies_receive_real_session(
        self, probe_app: TestClient, admin_db: Session
    ) -> None:
        token, user_id, context_raw = _token("owner@sunrise.demo", admin_db)
        clinic_id = _clinic_id(admin_db, "sunrise")

        response = probe_app.get(
            f"/probe/{clinic_id}",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["is_session"] is True
        assert payload["user_setting"] == user_id
        assert payload["clinic_setting"] == clinic_id
        assert payload["info_clinic"] == clinic_id
        assert payload["clinic_id"] == clinic_id
        assert payload["in_transaction"] is True

    def test_old_dependency_name_is_the_same_callable(self) -> None:
        assert get_db_with_rls_context is get_request_db

    def test_request_session_owns_rollback_and_close(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        clinic_id = _clinic_id(admin_db, "sunrise")

        generator = create_request_session(user_id)
        db = next(generator)
        assert isinstance(db, Session)
        set_clinic_context(db, clinic_id)
        assert db.in_transaction() is True

        generator.close()

        assert db.in_transaction() is False

    def test_request_session_rolls_back_on_error(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        generator = create_request_session(user_id)
        db = next(generator)

        with pytest.raises(RuntimeError, match="boom"):
            generator.throw(RuntimeError("boom"))

        assert db.in_transaction() is False


# ---------------------------------------------------------------------------
# Identity: verified token only, fail closed
# ---------------------------------------------------------------------------


class TestIdentityFailsClosed:
    def test_tenant_endpoint_requires_token(self, client: TestClient, admin_db: Session) -> None:
        clinic_id = _clinic_id(admin_db, "sunrise")
        response = client.get(f"/api/v1/clinics/{clinic_id}/services")
        assert response.status_code == 401

    def test_malformed_token_is_rejected(self, client: TestClient, admin_db: Session) -> None:
        clinic_id = _clinic_id(admin_db, "sunrise")
        response = client.get(
            f"/api/v1/clinics/{clinic_id}/services",
            headers={"Authorization": "Bearer not-a-real-token"},
        )
        assert response.status_code == 401

    def test_unknown_user_token_is_rejected(self, client: TestClient, admin_db: Session) -> None:
        clinic_id = _clinic_id(admin_db, "sunrise")
        token, _ = create_access_token(uuid.uuid4(), uuid.uuid4(), secrets.token_urlsafe(32))
        response = client.get(f"/api/v1/clinics/{clinic_id}/services", headers=_headers(token))
        assert response.status_code == 401

    def test_identity_comes_from_token_subject(
        self, probe_app: TestClient, admin_db: Session
    ) -> None:
        token, user_id, context_raw = _token("owner@sunrise.demo", admin_db)
        clinic_id = _clinic_id(admin_db, "sunrise")

        response = probe_app.get(
            f"/probe/{clinic_id}",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 200
        assert response.json()["user_setting"] == user_id


# ---------------------------------------------------------------------------
# Membership and URL clinic id validation
# ---------------------------------------------------------------------------


class TestClinicContextFailsClosed:
    def test_cross_clinic_url_is_denied(self, client: TestClient, admin_db: Session) -> None:
        token, _, context_raw = _token("owner@sunrise.demo", admin_db)
        lakeside_id = _clinic_id(admin_db, "lakeside")

        response = client.get(
            f"/api/v1/clinics/{lakeside_id}/patients",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 404
        assert response.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "The requested resource was not found.",
                "details": {},
            }
        }

    def test_unknown_clinic_url_is_denied(self, client: TestClient, admin_db: Session) -> None:
        token, _, context_raw = _token("owner@sunrise.demo", admin_db)

        response = client.get(
            f"/api/v1/clinics/{uuid.uuid4()}/services",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 404
        assert response.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "The requested resource was not found.",
                "details": {},
            }
        }

    def test_platform_admin_without_membership_is_denied(
        self, client: TestClient, admin_db: Session
    ) -> None:
        token, _, context_raw = _token("platform@clinicflow.dev", admin_db)
        sunrise_id = _clinic_id(admin_db, "sunrise")

        response = client.get(
            f"/api/v1/clinics/{sunrise_id}/services",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 404
        assert response.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "The requested resource was not found.",
                "details": {},
            }
        }

    def test_member_reaches_authorized_records(self, client: TestClient, admin_db: Session) -> None:
        token, _, context_raw = _token("owner@sunrise.demo", admin_db)
        sunrise_id = _clinic_id(admin_db, "sunrise")

        services = client.get(
            f"/api/v1/clinics/{sunrise_id}/services",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )
        patients = client.get(
            f"/api/v1/clinics/{sunrise_id}/patients",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert services.status_code == 200, services.text
        assert services.json()
        assert patients.status_code == 200, patients.text
        assert patients.json()["total"] > 0

        other = client.get(
            f"/api/v1/clinics/{_clinic_id(admin_db, 'lakeside')}/patients",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )
        assert other.status_code == 404
        assert other.json() == {
            "error": {
                "code": "NOT_FOUND",
                "message": "The requested resource was not found.",
                "details": {},
            }
        }

    def test_context_survives_http_request_boundaries(
        self, client: TestClient, admin_db: Session
    ) -> None:
        sunrise_token, _, sunrise_ctx = _token("owner@sunrise.demo", admin_db)
        lakeside_token, _, lakeside_ctx = _token("owner@lakeside.demo", admin_db)
        sunrise_id = _clinic_id(admin_db, "sunrise")
        lakeside_id = _clinic_id(admin_db, "lakeside")

        for _ in range(3):
            assert (
                client.get(
                    f"/api/v1/clinics/{sunrise_id}/patients",
                    headers=_headers(sunrise_token),
                    cookies=_cookies(sunrise_ctx),
                ).status_code
                == 200
            )
            assert (
                client.get(
                    f"/api/v1/clinics/{lakeside_id}/patients",
                    headers=_headers(lakeside_token),
                    cookies=_cookies(lakeside_ctx),
                ).status_code
                == 200
            )
            assert (
                client.get(
                    f"/api/v1/clinics/{lakeside_id}/patients",
                    headers=_headers(sunrise_token),
                    cookies=_cookies(sunrise_ctx),
                ).status_code
                == 403
            )

    def test_auth_me_uses_request_session(self, client: TestClient, admin_db: Session) -> None:
        token, _, context_raw = _token("owner@sunrise.demo", admin_db)

        response = client.get(
            "/api/v1/auth/me",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["user"]["email"] == "owner@sunrise.demo"
        assert {clinic["clinic_slug"] for clinic in payload["clinics"]} == {"sunrise"}

    def test_auth_me_exposes_scoped_doctor_profile(
        self, client: TestClient, admin_db: Session
    ) -> None:
        token, user_id, context_raw = _token("dr.rao@sunrise.demo", admin_db)
        expected_doctor = str(
            admin_db.execute(
                text(
                    """
                    SELECT d.id
                    FROM doctors d
                    JOIN clinics c ON c.id = d.clinic_id
                    WHERE d.user_id = :user_id AND c.slug = 'sunrise'
                    """
                ),
                {"user_id": user_id},
            ).scalar_one()
        )

        response = client.get(
            "/api/v1/auth/me",
            headers=_headers(token),
            cookies=_cookies(context_raw),
        )

        assert response.status_code == 200, response.text
        clinics = response.json()["clinics"]
        assert [clinic["clinic_slug"] for clinic in clinics] == ["sunrise"]
        assert clinics[0]["doctor_id"] == expected_doctor
        assert clinics[0]["patient_id"] is None


# ---------------------------------------------------------------------------
# Transaction boundaries and context replay
# ---------------------------------------------------------------------------


class TestTransactionContext:
    def test_context_survives_commit(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")
        lakeside_id = _clinic_id(admin_db, "lakeside")

        with SessionLocal() as db:
            set_user_context(db, user_id)
            set_clinic_context(db, sunrise_id)

            before = db.execute(text("SELECT count(*) FROM patients")).scalar_one()
            db.commit()

            assert (
                db.execute(
                    text("SELECT current_setting(:name, true)"),
                    {"name": CLINIC_CONTEXT_GUC},
                ).scalar()
                == sunrise_id
            )
            after = db.execute(text("SELECT count(*) FROM patients")).scalar_one()
            cross = db.execute(
                text("SELECT count(*) FROM patients WHERE clinic_id = :clinic_id"),
                {"clinic_id": lakeside_id},
            ).scalar_one()

        assert before == after > 0
        assert cross == 0

    def test_context_survives_rollback(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")

        with SessionLocal() as db:
            set_user_context(db, user_id)
            set_clinic_context(db, sunrise_id)
            before = db.execute(text("SELECT count(*) FROM patients")).scalar_one()

            db.rollback()

            assert (
                db.execute(
                    text("SELECT current_setting(:name, true)"),
                    {"name": CLINIC_CONTEXT_GUC},
                ).scalar()
                == sunrise_id
            )
            assert db.execute(text("SELECT count(*) FROM patients")).scalar_one() == before > 0

    def test_savepoint_failure_does_not_change_context(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")

        with SessionLocal() as db:
            set_user_context(db, user_id)
            set_clinic_context(db, sunrise_id)
            before = db.execute(text("SELECT count(*) FROM patients")).scalar_one()

            nested = db.begin_nested()
            assert (
                db.execute(
                    text("SELECT current_setting(:name, true)"),
                    {"name": CLINIC_CONTEXT_GUC},
                ).scalar()
                == sunrise_id
            )
            with pytest.raises(DBAPIError):
                db.execute(text("SELECT 1 / 0"))
            nested.rollback()

            assert db.info["rls_context"]["clinic_id"] == sunrise_id
            assert (
                db.execute(
                    text("SELECT current_setting(:name, true)"),
                    {"name": CLINIC_CONTEXT_GUC},
                ).scalar()
                == sunrise_id
            )
            assert db.execute(text("SELECT count(*) FROM patients")).scalar_one() == before

            db.commit()
            assert (
                db.execute(
                    text("SELECT current_setting(:name, true)"),
                    {"name": CLINIC_CONTEXT_GUC},
                ).scalar()
                == sunrise_id
            )

    def test_malformed_context_is_rejected(self) -> None:
        with SessionLocal() as db:
            with pytest.raises(ValueError):
                set_clinic_context(db, "not-a-uuid")

    def test_pooled_connection_does_not_leak_context(self, admin_db: Session) -> None:
        user_id = _user_id(admin_db, "owner@sunrise.demo")
        sunrise_id = _clinic_id(admin_db, "sunrise")
        expected_sunrise = _patient_count(admin_db, sunrise_id)
        lakeside_user_id = _user_id(admin_db, "owner@lakeside.demo")
        lakeside_id = _clinic_id(admin_db, "lakeside")
        expected_lakeside = _patient_count(admin_db, lakeside_id)

        test_engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=1,
            max_overflow=0,
            future=True,
            hide_parameters=True,
            isolation_level="READ COMMITTED",
        )
        TestSession = sessionmaker(
            bind=test_engine,
            class_=RLSSession,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        try:
            with TestSession() as first:
                set_user_context(first, user_id)
                set_clinic_context(first, sunrise_id)
                pid_first = first.execute(text("SELECT pg_backend_pid()")).scalar_one()
                assert first.execute(text("SELECT count(*) FROM patients")).scalar_one() == (
                    expected_sunrise
                )

            with TestSession() as second:
                pid_second = second.execute(text("SELECT pg_backend_pid()")).scalar_one()
                user_setting = second.execute(
                    text("SELECT current_setting(:name, true)"), {"name": USER_CONTEXT_GUC}
                ).scalar()
                clinic_setting = second.execute(
                    text("SELECT current_setting(:name, true)"), {"name": CLINIC_CONTEXT_GUC}
                ).scalar()
                visible = second.execute(text("SELECT count(*) FROM patients")).scalar_one()

            with TestSession() as third:
                set_user_context(third, lakeside_user_id)
                set_clinic_context(third, lakeside_id)
                pid_third = third.execute(text("SELECT pg_backend_pid()")).scalar_one()
                lakeside_visible = third.execute(text("SELECT count(*) FROM patients")).scalar_one()
                sunrise_visible = third.execute(
                    text("SELECT count(*) FROM patients WHERE clinic_id = :clinic_id"),
                    {"clinic_id": sunrise_id},
                ).scalar_one()
        finally:
            test_engine.dispose()

        assert pid_first == pid_second == pid_third, "test requires one pooled connection"
        assert user_setting in (None, "")
        assert clinic_setting in (None, "")
        assert visible == 0
        assert lakeside_visible == expected_lakeside > 0
        assert sunrise_visible == 0

    def test_no_parameterised_set_local_remains(self) -> None:
        pattern = re.compile(r"SET\s+LOCAL\s+app\.current_(?:user|clinic)_id\s*=\s*:")
        for relative in ("app/db/session.py", "app/db/rls.py"):
            source = (BACKEND_DIR / relative).read_text(encoding="utf-8")
            assert not pattern.search(source), relative
