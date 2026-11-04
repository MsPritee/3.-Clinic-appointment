"""Regression test for the billing role guard.

``backend/app/api/v1/billing.py`` raised ``ForbiddenError`` without importing
it, so any non-billing role hit a ``NameError`` instead of a clean 403. This
test exercises the module-level dependency directly; it needs no database.
"""
from types import SimpleNamespace

import pytest

from app.api.v1 import billing
from app.core.errors import ForbiddenError
from app.models.enums import MembershipRole
from app.services.tenancy import ClinicContext


def _context(role: MembershipRole) -> ClinicContext:
    # Only ``role`` is read by the guard, so lightweight placeholders are safe.
    return SimpleNamespace(role=role)  # type: ignore[return-value]


def test_billing_guard_raises_forbidden_for_disallowed_roles() -> None:
    dependency = billing._billing_roles_with_rls(
        MembershipRole.clinic_admin, MembershipRole.receptionist
    )

    with pytest.raises(ForbiddenError) as excinfo:
        dependency(_context(MembershipRole.doctor))

    assert excinfo.value.status_code == 403
    assert excinfo.value.code == "FORBIDDEN"


@pytest.mark.parametrize(
    "role", [MembershipRole.clinic_admin, MembershipRole.receptionist]
)
def test_billing_guard_allows_billing_roles(role: MembershipRole) -> None:
    dependency = billing._billing_roles_with_rls(
        MembershipRole.clinic_admin, MembershipRole.receptionist
    )

    context = _context(role)

    assert dependency(context) is context


def test_billing_module_exports_the_project_forbidden_error() -> None:
    # Guards against the original regression: the name must resolve at module
    # scope rather than only when the dependency happens to be called.
    assert billing.ForbiddenError is ForbiddenError
