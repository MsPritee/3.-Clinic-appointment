import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import request_id_var
from app.models.platform import AuditLog


def write_audit(
    db: Session,
    *,
    clinic_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | uuid.UUID | None = None,
    meta: dict[str, Any] | None = None,
) -> AuditLog:
    log = AuditLog(
        clinic_id=clinic_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        meta=meta or {},
        request_id=request_id_var.get(),
    )
    db.add(log)
    return log
