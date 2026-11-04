"""Stage 4a H-layer: auth, platform and public HTTP flows under the runtime role.

Every request in this module is served by ``clinicflow_rls_runtime`` (a member of
``clinicflow_app``), so a passing test is evidence that the rewired routes work
through the privileged functions rather than through direct table access.
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient

from tests.conftest import PASSWORD, login

REFRESH_COOKIE = "clinicflow_refresh"


def _login_payload(client: TestClient, email: str, password: str = PASSWORD):
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )


class TestStage4aAuthHttp:
    def test_login_and_me(self, client: TestClient) -> None:
        payload = login(client, "owner@sunrise.demo")
        assert payload["is_platform_admin"] is False
        assert {clinic["clinic_slug"] for clinic in payload["clinics"]} == {"sunrise"}

        me = client.get("/api/v1/auth/me", headers=payload["headers"])
        assert me.status_code == 200, me.text
        body = me.json()
        assert body["user"]["email"] == "owner@sunrise.demo"
        assert body["is_platform_admin"] is False

    def test_unknown_email_and_wrong_password_are_indistinguishable(
        self, client: TestClient
    ) -> None:
        unknown = _login_payload(client, "nobody@example.com")
        wrong = _login_payload(client, "owner@sunrise.demo", "NotThePassword1!")

        assert unknown.status_code == 401
        assert wrong.status_code == 401
        assert unknown.json() == wrong.json()
        assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_platform_admin_login_reaches_platform_routes(self, client: TestClient) -> None:
        payload = login(client, "platform@clinicflow.dev")
        assert payload["is_platform_admin"] is True

        clinics = client.get("/api/v1/platform/clinics", headers=payload["headers"])
        assert clinics.status_code == 200, clinics.text
        assert {"sunrise", "lakeside"} <= {row["slug"] for row in clinics.json()}

        stats = client.get("/api/v1/platform/stats", headers=payload["headers"])
        assert stats.status_code == 200, stats.text
        assert stats.json()["clinics_total"] >= 2

    def test_non_admin_is_forbidden_from_platform_routes(self, client: TestClient) -> None:
        owner = login(client, "owner@sunrise.demo")
        for path in ("/api/v1/platform/clinics", "/api/v1/platform/stats"):
            response = client.get(path, headers=owner["headers"])
            assert response.status_code == 403, (path, response.text)
            assert response.json()["error"]["code"] == "FORBIDDEN"

    def test_refresh_rotates_and_reuse_revokes_the_family(self, client: TestClient) -> None:
        login(client, "owner@sunrise.demo")
        original = client.cookies.get(REFRESH_COOKIE)
        assert original

        refreshed = client.post("/api/v1/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        replacement = client.cookies.get(REFRESH_COOKIE)
        assert replacement and replacement != original

        client.cookies.set(REFRESH_COOKIE, original)
        reuse = client.post("/api/v1/auth/refresh")
        assert reuse.status_code == 401, reuse.text
        assert reuse.json()["error"]["code"] == "SESSION_REUSED"

        # F7 revoked the whole family on reuse, including the replacement.
        client.cookies.set(REFRESH_COOKIE, replacement)
        after = client.post("/api/v1/auth/refresh")
        assert after.status_code == 401, after.text
        assert after.json()["error"]["code"] == "SESSION_REUSED"

    def test_logout_revokes_the_refresh_session(self, client: TestClient) -> None:
        login(client, "owner@sunrise.demo")
        token = client.cookies.get(REFRESH_COOKIE)
        assert token

        logout = client.post("/api/v1/auth/logout")
        assert logout.status_code == 200, logout.text
        assert REFRESH_COOKIE not in client.cookies

        client.cookies.set(REFRESH_COOKIE, token)
        replay = client.post("/api/v1/auth/refresh")
        assert replay.status_code == 401
        assert replay.json()["error"]["code"] == "SESSION_REUSED"


class TestStage4aPublicHttp:
    def test_directory_and_detail_without_authentication(self, client: TestClient) -> None:
        listing = client.get("/api/v1/public/clinics")
        assert listing.status_code == 200, listing.text
        rows = listing.json()
        assert {"sunrise", "lakeside"} <= {row["slug"] for row in rows}
        assert all(row["doctors_count"] >= 1 for row in rows)

        detail = client.get("/api/v1/public/clinics/sunrise")
        assert detail.status_code == 200, detail.text
        payload = detail.json()
        assert payload["currency"] == "INR"
        assert payload["doctors"] and payload["services"]
        assert client.get("/api/v1/public/clinics/missing").status_code == 404

    def test_public_availability(self, client: TestClient) -> None:
        detail = client.get("/api/v1/public/clinics/sunrise").json()
        doctor = detail["doctors"][0]
        service_id = doctor["service_ids"][0]
        start = date.today() + timedelta(days=20)

        availability = client.get(
            "/api/v1/public/clinics/sunrise/availability",
            params={
                "doctor_id": doctor["id"],
                "service_id": service_id,
                "from_date": start.isoformat(),
                "to_date": (start + timedelta(days=5)).isoformat(),
            },
        )
        assert availability.status_code == 200, availability.text
        slots = availability.json()["slots"]
        assert slots, "seeded schedules should expose public slots"

    # NOTE (Stage 4a): anonymous booking used to write a ``booking:<clinic>``
    # scope that the ``idempotency_scope`` policy rejects. The application-only
    # fix (``clinic:<clinic-id>`` scope + ``booking:<sha256>`` key) is covered
    # end-to-end by ``tests/test_booking_idempotency.py``; this test stays
    # focused on public read surfaces.

    def test_public_detail_does_not_expose_other_tenants(self, client: TestClient) -> None:
        sunrise = client.get("/api/v1/public/clinics/sunrise").json()
        lakeside = client.get("/api/v1/public/clinics/lakeside").json()
        assert {branch["id"] for branch in sunrise["branches"]}.isdisjoint(
            {branch["id"] for branch in lakeside["branches"]}
        )
        assert {doctor["id"] for doctor in sunrise["doctors"]}.isdisjoint(
            {doctor["id"] for doctor in lakeside["doctors"]}
        )
