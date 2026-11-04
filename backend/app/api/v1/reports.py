from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
    require_roles,
)
from app.core.errors import ForbiddenError
from app.core.time import local_now
from app.models.enums import MembershipRole
from app.schemas.reports import (
    AppointmentsReport,
    OverviewOut,
    RevenueReport,
    UtilizationReport,
)
from app.services.reports import (
    appointments_report,
    overview,
    revenue_report,
    utilization_report,
)
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Reports"])


def _report_roles_with_rls(*roles: MembershipRole):
    """Helper to create report role requirement with RLS context."""
    allowed = set(roles)
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


report_roles = _report_roles_with_rls(MembershipRole.clinic_admin, MembershipRole.receptionist)


@router.get("/reports/overview", response_model=OverviewOut)
def overview_route(
    context: ClinicContext = Depends(report_roles), db: Session = Depends(get_db_with_rls_context)
) -> OverviewOut:
    return overview(db, context)


@router.get("/reports/appointments", response_model=AppointmentsReport)
def appointments_route(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    context: ClinicContext = Depends(report_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> AppointmentsReport:
    today = local_now(context.timezone).date()
    end = to_date or today
    start = from_date or (end - timedelta(days=29))
    return appointments_report(db, context, start, end)


@router.get("/reports/revenue", response_model=RevenueReport)
def revenue_route(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    context: ClinicContext = Depends(report_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> RevenueReport:
    today = local_now(context.timezone).date()
    end = to_date or today
    start = from_date or (end - timedelta(days=29))
    return revenue_report(db, context, start, end)


@router.get("/reports/utilization", response_model=UtilizationReport)
def utilization_route(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    context: ClinicContext = Depends(report_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> UtilizationReport:
    today = local_now(context.timezone).date()
    end = to_date or today
    start = from_date or end
    return utilization_report(db, context, start, end)
