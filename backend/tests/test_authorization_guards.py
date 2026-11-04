"""Regression tests for the clinic and queue role guards.

``backend/app/api/v1/clinic.py`` and ``backend/app/api/v1/queue.py`` raised
``ForbiddenError`` without importing it, so a disallowed role produced a
``NameError`` and a 500 instead of the intended 403. These tests cover the
module-level dependencies directly and the two HTTP guards that exposed the
defect.
"""
from types import SimpleNamespace

import pytest

from app.api.v1 import clinic, queue
from app.core.errors import ForbiddenError
from app.models.enums import MembershipRole
from app.services.tenancy import ClinicContext
from tests.conftest import clinic_base


def _context(role: MembershipRole) -> ClinicContext:
    # Only ``role`` is read by these guards.
    return SimpleNamespace(role=role)  # type: ignore[return-value]


@pytest.mark.parametrize("module", [clinic, queue])
def test_guard_modules_export_the_project_forbidden_error(module) -> None:
    # The name must resolve at module scope, not only when a guard is called.
    assert module.ForbiddenError is ForbiddenError


def test_clinic_admin_guard_rejects_disallowed_roles() -> None:
    dependency = clinic._admin_only_with_rls()

    with pytest.raises(ForbiddenError) as excinfo:
        dependency(_context(MembershipRole.patient))

    assert excinfo.value.status_code == 403
    assert excinfo.value.code == "FORBIDDEN"


def test_clinic_staff_view_guard_rejects_disallowed_roles() -> None:
    dependency = clinic._staff_view_with_rls()

    with pytest.raises(ForbiddenError) as excinfo:
        dependency(_context(MembershipRole.patient))

    assert excinfo.value.status_code == 403
    assert excinfo.value.code == "FORBIDDEN"


@pytest.mark.parametrize(
    "role",
    [
        MembershipRole.clinic_admin,
        MembershipRole.receptionist,
        MembershipRole.doctor,
    ],
)
def test_clinic_staff_view_guard_allows_staff(role: MembershipRole) -> None:
    dependency = clinic._staff_view_with_rls()
    context = _context(role)

    assert dependency(context) is context


def test_queue_guard_rejects_patient_role() -> None:
    dependency = queue._queue_roles_with_rls(
        MembershipRole.clinic_admin,
        MembershipRole.receptionist,
        MembershipRole.doctor,
    )

    with pytest.raises(ForbiddenError) as excinfo:
        dependency(_context(MembershipRole.patient))

    assert excinfo.value.status_code == 403
    assert excinfo.value.code == "FORBIDDEN"


def test_patient_gets_403_from_clinic_admin_route(client, patient):
    base = clinic_base(patient)

    response = client.patch(f"{base}", headers=patient["headers"], json={})

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_patient_gets_403_from_queue_route(client, patient):
    base = clinic_base(patient)

    response = client.get(f"{base}/queue", headers=patient["headers"])

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_owner_can_still_use_clinic_admin_route(client, owner):
    base = clinic_base(owner)

    response = client.patch(f"{base}", headers=owner["headers"], json={})

    assert response.status_code == 200, response.text
    assert response.json()["slug"] == "sunrise"


def test_receptionist_can_still_read_queue(client, reception):
    base = clinic_base(reception)

    response = client.get(f"{base}/queue", headers=reception["headers"])

    assert response.status_code == 200, response.text
    assert "items" in response.json()
