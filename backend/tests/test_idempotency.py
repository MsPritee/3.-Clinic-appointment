"""Patient creation idempotency tests.

These tests verify that the ``Idempotency-Key`` header on
``POST /clinics/{clinic_id}/patients`` prevents duplicate operations on retry
while returning the documented replay response.
"""
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import text

from tests.conftest import clinic_base


def _payload(
    *,
    name: str = "Test Patient",
    phone: str | None = None,
    email: str | None = None,
) -> dict:
    token = uuid.uuid4()
    return {
        "full_name": name,
        "phone": phone or f"+9197{token.int % 10**8:08d}",
        "email": email or f"patient-{token}@example.com",
    }


def _headers(identity: dict, key: str | None = None) -> dict:
    headers = dict(identity["headers"])
    if key is not None:
        headers["Idempotency-Key"] = key
    return headers


class TestIdempotency:
    """Test idempotency key functionality."""

    def test_idempotency_key_prevents_duplicate_creation(
        self, client: TestClient, owner: dict, admin_db
    ):
        """Verify that using the same idempotency key returns the cached response."""
        base_url = clinic_base(owner)
        idempotency_key = str(uuid.uuid4())
        payload = _payload()
        headers = _headers(owner, idempotency_key)

        response1 = client.post(f"{base_url}/patients", headers=headers, json=payload)
        response2 = client.post(f"{base_url}/patients", headers=headers, json=payload)

        assert response1.status_code == 201, response1.text
        assert response2.status_code == 201, response2.text
        assert response2.json() == response1.json()

        created = admin_db.execute(
            text("SELECT COUNT(*) FROM patients WHERE phone = :phone"),
            {"phone": payload["phone"]},
        ).scalar_one()
        assert created == 1, "a replay must not create a second patient"

    def test_different_idempotency_keys_allow_different_requests(
        self, client: TestClient, owner: dict
    ):
        """Verify that different idempotency keys allow different requests."""
        base_url = clinic_base(owner)
        first_payload = _payload(name="Patient One")
        second_payload = _payload(name="Patient Two")

        response1 = client.post(
            f"{base_url}/patients",
            headers=_headers(owner, str(uuid.uuid4())),
            json=first_payload,
        )
        response2 = client.post(
            f"{base_url}/patients",
            headers=_headers(owner, str(uuid.uuid4())),
            json=second_payload,
        )

        assert response1.status_code == 201, response1.text
        assert response2.status_code == 201, response2.text
        assert response1.json()["id"] != response2.json()["id"]

    def test_idempotency_key_conflict_with_different_params(
        self, client: TestClient, owner: dict
    ):
        """Verify that using the same key with different parameters returns 409."""
        base_url = clinic_base(owner)
        idempotency_key = str(uuid.uuid4())
        headers = _headers(owner, idempotency_key)

        response1 = client.post(
            f"{base_url}/patients", headers=headers, json=_payload(name="Original Patient")
        )
        response2 = client.post(
            f"{base_url}/patients", headers=headers, json=_payload(name="Different Patient")
        )

        assert response1.status_code == 201, response1.text
        assert response2.status_code == 409, response2.text
        assert response2.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"

    def test_no_idempotency_key_works_normally(self, client: TestClient, owner: dict):
        """Verify that requests without idempotency keys keep the existing behaviour."""
        base_url = clinic_base(owner)
        payload = _payload(name="Normal Patient")

        response = client.post(
            f"{base_url}/patients", headers=_headers(owner), json=payload
        )

        assert response.status_code == 201, response.text

        duplicate = client.post(
            f"{base_url}/patients", headers=_headers(owner), json=payload
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "PATIENT_EXISTS"
