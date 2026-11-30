"""Patient creation idempotency regression tests.

The endpoint reads the ``Idempotency-Key`` header, validates it, and reserves a
``user:<user-id>`` scoped row with a namespaced ``patient:<clinic-id>:<sha256>``
key. The reservation, patient row, audit row and cached response commit in one
transaction. These tests exercise the real disposable database and the
restricted runtime role; nothing is mocked.
"""
import threading
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.errors import ValidationError
from app.main import app
from app.services.idempotency import (
    MAX_KEY_LENGTH,
    normalise_idempotency_key,
    patient_key,
    user_scope,
)
from tests.conftest import clinic_base, login


def _clinic_id(identity: dict, slug: str = "sunrise") -> str:
    return next(
        clinic["clinic_id"]
        for clinic in identity["clinics"]
        if clinic["clinic_slug"] == slug
    )


def _headers(identity: dict, key: str | None = None) -> dict:
    headers = dict(identity["headers"])
    if key is not None:
        headers["Idempotency-Key"] = key
    return headers


def _patient_payload(
    *,
    name: str = "Idempotent Patient",
    phone: str | None = None,
    email: str | None = None,
) -> dict:
    token = uuid.uuid4()
    return {
        "full_name": name,
        "phone": phone or f"+9198{token.int % 10**8:08d}",
        "email": email or f"idem-{token}@example.com",
    }


def _patient_count(admin_db, clinic_id: str, phone: str) -> int:
    return admin_db.execute(
        text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id AND phone = :phone"),
        {"clinic_id": clinic_id, "phone": phone},
    ).scalar_one()


def test_same_key_and_payload_replays_without_creating_a_second_patient(
    client: TestClient, owner: dict, admin_db
):
    base = clinic_base(owner)
    clinic_id = _clinic_id(owner)
    caller_key = "k" * MAX_KEY_LENGTH
    payload = _patient_payload()

    first = client.post(f"{base}/patients", headers=_headers(owner, caller_key), json=payload)
    assert first.status_code == 201, first.text

    replay = client.post(f"{base}/patients", headers=_headers(owner, caller_key), json=payload)
    assert replay.status_code == 201, replay.text
    assert replay.json() == first.json(), "a replay must return the cached response"

    assert _patient_count(admin_db, clinic_id, payload["phone"]) == 1

    stored = admin_db.execute(
        text(
            "SELECT scope, key, status_code, response_json FROM idempotency_keys "
            "WHERE scope = :scope AND key = :key"
        ),
        {
            "scope": user_scope(uuid.UUID(owner["user"]["id"])),
            "key": patient_key(uuid.UUID(clinic_id), caller_key),
        },
    ).one()
    assert stored.scope == f"user:{owner['user']['id']}"
    assert stored.key.startswith("patient:")
    assert len(stored.key) <= 120
    assert stored.status_code == 201
    assert stored.response_json["clinic_id"] == clinic_id
    assert stored.response_json["patient"]["id"] == first.json()["id"]


def test_same_key_with_different_payload_returns_409(client: TestClient, owner: dict, admin_db):
    base = clinic_base(owner)
    caller_key = f"mismatch-{uuid.uuid4()}"
    original = _patient_payload()
    different = _patient_payload()

    first = client.post(f"{base}/patients", headers=_headers(owner, caller_key), json=original)
    assert first.status_code == 201, first.text

    conflict = client.post(
        f"{base}/patients", headers=_headers(owner, caller_key), json=different
    )
    assert conflict.status_code == 409, conflict.text
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"
    assert _patient_count(admin_db, _clinic_id(owner), different["phone"]) == 0


def test_different_keys_create_independent_patients(client: TestClient, owner: dict, admin_db):
    base = clinic_base(owner)
    first_payload = _patient_payload(name="Key One")
    second_payload = _patient_payload(name="Key Two")

    first = client.post(
        f"{base}/patients", headers=_headers(owner, f"one-{uuid.uuid4()}"), json=first_payload
    )
    second = client.post(
        f"{base}/patients", headers=_headers(owner, f"two-{uuid.uuid4()}"), json=second_payload
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] != second.json()["id"]
    assert _patient_count(admin_db, _clinic_id(owner), first_payload["phone"]) == 1
    assert _patient_count(admin_db, _clinic_id(owner), second_payload["phone"]) == 1


def test_same_key_is_isolated_between_clinics(
    client: TestClient, owner: dict, admin_db, db
):
    from fastapi.testclient import TestClient as _TC
    from app.main import app

    with _TC(app) as lakeside_client:
        lakeside_owner = login(lakeside_client, "owner@lakeside.demo")
        sunrise_id = _clinic_id(owner, "sunrise")
        lakeside_id = _clinic_id(lakeside_owner, "lakeside")
        caller_key = f"shared-{uuid.uuid4()}"
        sunrise_payload = _patient_payload(name="Sunrise Idempotent")
        lakeside_payload = _patient_payload(name="Lakeside Idempotent")

        sunrise = client.post(
            f"{clinic_base(owner, 'sunrise')}/patients",
            headers=_headers(owner, caller_key),
            json=sunrise_payload,
        )
        lakeside = lakeside_client.post(
            f"{clinic_base(lakeside_owner, 'lakeside')}/patients",
            headers=_headers(lakeside_owner, caller_key),
            json=lakeside_payload,
        )

        assert sunrise.status_code == 201, sunrise.text
        assert lakeside.status_code == 201, lakeside.text
        assert sunrise.json()["id"] != lakeside.json()["id"]

        # Replaying in Lakeside must return the Lakeside record, never Sunrise's.
        lakeside_replay = lakeside_client.post(
            f"{clinic_base(lakeside_owner, 'lakeside')}/patients",
            headers=_headers(lakeside_owner, caller_key),
            json=lakeside_payload,
        )
    assert lakeside_replay.status_code == 201, lakeside_replay.text
    assert lakeside_replay.json()["id"] == lakeside.json()["id"]

    sunrise_key = patient_key(uuid.UUID(sunrise_id), caller_key)
    lakeside_key = patient_key(uuid.UUID(lakeside_id), caller_key)
    assert sunrise_key != lakeside_key

    rows = admin_db.execute(
        text(
            "SELECT scope, key FROM idempotency_keys WHERE key IN (:sunrise_key, :lakeside_key) "
            "ORDER BY scope"
        ),
        {"sunrise_key": sunrise_key, "lakeside_key": lakeside_key},
    ).fetchall()
    assert {(row.scope, row.key) for row in rows} == {
        (user_scope(uuid.UUID(owner["user"]["id"])), sunrise_key),
        (user_scope(uuid.UUID(lakeside_owner["user"]["id"])), lakeside_key),
    }

    # RLS visibility follows the authenticated user, not the clinic hint alone.
    db.execute(
        text(f"SET LOCAL app.current_user_id = '{owner['user']['id']}'")
    )
    sunrise_visible = db.execute(
        text("SELECT scope FROM idempotency_keys WHERE key IN (:a, :b)"),
        {"a": sunrise_key, "b": lakeside_key},
    ).scalars().all()
    assert sunrise_visible == [user_scope(uuid.UUID(owner["user"]["id"]))]

    db.execute(
        text(f"SET LOCAL app.current_user_id = '{lakeside_owner['user']['id']}'")
    )
    lakeside_visible = db.execute(
        text("SELECT scope FROM idempotency_keys WHERE key IN (:a, :b)"),
        {"a": sunrise_key, "b": lakeside_key},
    ).scalars().all()
    assert lakeside_visible == [user_scope(uuid.UUID(lakeside_owner["user"]["id"]))]


def test_same_key_is_isolated_between_users(
    client: TestClient, owner: dict, admin_db
):
    from fastapi.testclient import TestClient as _TC
    from app.main import app

    base = clinic_base(owner)
    caller_key = f"per-user-{uuid.uuid4()}"
    owner_payload = _patient_payload(name="Owner Keyed")
    reception_payload = _patient_payload(name="Reception Keyed")

    owner_response = client.post(
        f"{base}/patients", headers=_headers(owner, caller_key), json=owner_payload
    )

    with _TC(app) as reception_client:
        reception = login(reception_client, "reception@sunrise.demo")
        reception_response = reception_client.post(
            f"{base}/patients", headers=_headers(reception, caller_key), json=reception_payload
        )

    assert owner_response.status_code == 201, owner_response.text
    assert reception_response.status_code == 201, reception_response.text
    assert owner_response.json()["id"] != reception_response.json()["id"]

    scopes = admin_db.execute(
        text(
            "SELECT scope FROM idempotency_keys WHERE scope IN (:owner, :reception) ORDER BY scope"
        ),
        {
            "owner": user_scope(uuid.UUID(owner["user"]["id"])),
            "reception": user_scope(uuid.UUID(reception["user"]["id"])),
        },
    ).scalars().all()
    assert set(scopes) == {
        user_scope(uuid.UUID(owner["user"]["id"])),
        user_scope(uuid.UUID(reception["user"]["id"])),
    }


def test_missing_key_keeps_existing_duplicate_behaviour(client: TestClient, owner: dict):
    base = clinic_base(owner)
    payload = _patient_payload()

    first = client.post(f"{base}/patients", headers=_headers(owner), json=payload)
    second = client.post(f"{base}/patients", headers=_headers(owner), json=payload)

    assert first.status_code == 201, first.text
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "PATIENT_EXISTS"


@pytest.mark.parametrize("caller_key", ["", "   ", "k" * (MAX_KEY_LENGTH + 1)])
def test_malformed_idempotency_key_is_rejected(
    client: TestClient, owner: dict, caller_key: str
):
    base = clinic_base(owner)
    response = client.post(
        f"{base}/patients", headers=_headers(owner, caller_key), json=_patient_payload()
    )
    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_key_normaliser_rejects_control_characters():
    with pytest.raises(ValidationError):
        normalise_idempotency_key("valid-prefix\x00suffix")


def test_concurrent_same_key_creates_one_patient(owner: dict, admin_db):
    base = clinic_base(owner)
    clinic_id = _clinic_id(owner)
    caller_key = f"race-{uuid.uuid4()}"
    payload = _patient_payload(name="Concurrent Patient")
    headers = _headers(owner, caller_key)
    barrier = threading.Barrier(2)
    responses: list = []
    errors: list[BaseException] = []

    def submit() -> None:
        try:
            with TestClient(app) as local_client:
                local_client.cookies.set("cf_ctx", owner["cf_ctx"])
                barrier.wait(timeout=10)
                responses.append(
                    local_client.post(f"{base}/patients", headers=headers, json=payload)
                )
        except BaseException as exc:  # noqa: BLE001 - surfaced by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=submit) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert not any(thread.is_alive() for thread in threads)
    assert errors == []
    assert len(responses) == 2
    assert all(response.status_code == 201 for response in responses), [
        response.text for response in responses
    ]
    assert responses[0].json()["id"] == responses[1].json()["id"]
    assert _patient_count(admin_db, clinic_id, payload["phone"]) == 1
