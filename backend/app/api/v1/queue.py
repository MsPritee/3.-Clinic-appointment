import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    get_clinic_context_with_rls,
    get_db_with_rls_context,
)
from app.core.errors import ForbiddenError
from app.core.time import local_now
from app.models.enums import MembershipRole
from app.schemas.queue import QueueEntryOut, QueueListResponse
from app.services.queue import get_queue, queue_action
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Queue"])


def _queue_roles_with_rls(*roles: MembershipRole):
    """Helper to create queue role requirement with RLS context."""
    allowed = set(roles)
    
    def dependency(context: ClinicContext = Depends(get_clinic_context_with_rls)) -> ClinicContext:
        if context.role not in allowed:
            raise ForbiddenError("Your role does not allow this action.")
        return context
    
    return dependency


queue_roles = _queue_roles_with_rls(
    MembershipRole.clinic_admin, MembershipRole.receptionist, MembershipRole.doctor
)


@router.get("/queue", response_model=QueueListResponse)
def list_queue(
    day: date | None = Query(default=None),
    doctor_id: uuid.UUID | None = Query(default=None),
    context: ClinicContext = Depends(queue_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> QueueListResponse:
    queue_date = day or local_now(context.timezone).date()
    return get_queue(db, context, queue_date, doctor_id)


@router.post("/queue/{entry_id}/{action}", response_model=QueueEntryOut)
def act_on_queue(
    entry_id: uuid.UUID,
    action: str,
    context: ClinicContext = Depends(queue_roles),
    db: Session = Depends(get_db_with_rls_context),
) -> QueueEntryOut:
    return queue_action(db, context, entry_id, action)
