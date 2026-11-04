import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_clinic_context_with_rls, get_db_with_rls_context
from app.core.time import local_date
from app.schemas.scheduling import AvailabilityResponse
from app.services.availability import generate_slots
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Availability"])


@router.get("/availability", response_model=AvailabilityResponse)
def availability(
    doctor_id: uuid.UUID,
    service_id: uuid.UUID,
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    branch_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> AvailabilityResponse:
    slots, _ = generate_slots(
        db,
        context.clinic,
        doctor_id,
        service_id,
        from_date=from_date,
        to_date=to_date,
        branch_id=branch_id,
        public=False,
    )
    days = sorted({local_date(slot.start_at, context.timezone) for slot in slots})
    return AvailabilityResponse(
        timezone=context.timezone,
        currency=context.clinic.currency,
        slots=slots,
        days=days,
    )
