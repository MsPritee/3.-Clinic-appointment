"""Version 2 public API for independently branded clinic websites.

The only changed contract is the booking confirmation projection. The booking
itself is performed by the same authoritative services used by v1 and the staff
API; no booking logic is duplicated here.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_anonymous_request_db
from app.schemas.appointment import PublicBookingConfirmation, PublicBookingRequest
from app.services.public_bookings import (
    create_public_booking,
    public_booking_confirmation,
)

router = APIRouter(prefix="/public", tags=["Public v2"])


@router.post(
    "/clinics/{slug}/book",
    response_model=PublicBookingConfirmation,
    status_code=status.HTTP_201_CREATED,
)
def book_minimal(
    slug: str,
    payload: PublicBookingRequest,
    db: Session = Depends(get_anonymous_request_db),
) -> PublicBookingConfirmation:
    """Create a public booking and return only patient-facing confirmation data."""
    result, clinic = create_public_booking(db, slug, payload)
    return PublicBookingConfirmation.model_validate(
        public_booking_confirmation(result, clinic)
    )
