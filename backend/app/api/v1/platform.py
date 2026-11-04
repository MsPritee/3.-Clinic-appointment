import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_platform_admin, get_platform_db
from app.core.errors import NotFoundError
from app.core.security import utcnow
from app.models.identity import User
from app.schemas.platform import (
    PlatformClinicOut,
    PlatformClinicStatusUpdate,
    PlatformStatsOut,
)

router = APIRouter(prefix="/platform", tags=["Platform"])


def _since():
    return utcnow() - timedelta(days=30)


@router.get("/clinics", response_model=list[PlatformClinicOut])
def list_clinics(
    admin: User = Depends(get_platform_admin), db: Session = Depends(get_platform_db)
) -> list[PlatformClinicOut]:
    rows = (
        db.execute(
            text("SELECT * FROM app.platform_clinic_overview(:since)"),
            {"since": _since()},
        )
        .mappings()
        .all()
    )
    return [PlatformClinicOut(**dict(row)) for row in rows]


@router.get("/stats", response_model=PlatformStatsOut)
def stats(
    admin: User = Depends(get_platform_admin), db: Session = Depends(get_platform_db)
) -> PlatformStatsOut:
    row = (
        db.execute(
            text("SELECT * FROM app.platform_stats(:since)"), {"since": _since()}
        )
        .mappings()
        .one()
    )
    return PlatformStatsOut(**dict(row))


@router.patch("/clinics/{clinic_id}/status", response_model=PlatformClinicOut)
def update_clinic_status(
    clinic_id: uuid.UUID,
    payload: PlatformClinicStatusUpdate,
    admin: User = Depends(get_platform_admin),
    db: Session = Depends(get_platform_db),
) -> PlatformClinicOut:
    row = (
        db.execute(
            text(
                "SELECT * FROM app.platform_set_clinic_status("
                ":clinic_id, :status, :reason)"
            ),
            {
                "clinic_id": clinic_id,
                "status": payload.status,
                "reason": payload.reason,
            },
        )
        .mappings()
        .first()
    )
    if row is None:
        raise NotFoundError("Clinic not found.")
    db.commit()
    return PlatformClinicOut(**dict(row))
