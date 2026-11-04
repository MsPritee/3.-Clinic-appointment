import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.clinic import ClinicCounter


def queue_counter_name(branch_id: uuid.UUID, doctor_id: uuid.UUID, queue_date: date) -> str:
    """Build a compact per-doctor/day queue counter key that fits the 80-char column."""
    return f"q:{branch_id.hex}:{doctor_id.hex}:{queue_date:%Y%m%d}"


def next_counter(db: Session, clinic_id: uuid.UUID, name: str) -> int:
    """Allocate the next value for a clinic-scoped counter inside the current transaction."""
    stmt = (
        insert(ClinicCounter)
        .values(clinic_id=clinic_id, name=name, next_value=2)
        .on_conflict_do_update(
            index_elements=[ClinicCounter.clinic_id, ClinicCounter.name],
            set_={"next_value": ClinicCounter.next_value + 1},
        )
        .returning(ClinicCounter.next_value)
    )
    value = db.execute(stmt).scalar_one()
    return int(value) - 1


def next_reference(
    db: Session, clinic_id: uuid.UUID, name: str, prefix: str, width: int = 6
) -> str:
    value = next_counter(db, clinic_id, name)
    return f"{prefix}-{value:0{width}d}"


def peek_counter(db: Session, clinic_id: uuid.UUID, name: str) -> int:
    value = db.execute(
        select(ClinicCounter.next_value).where(
            ClinicCounter.clinic_id == clinic_id, ClinicCounter.name == name
        )
    ).scalar_one_or_none()
    return int(value or 1)
