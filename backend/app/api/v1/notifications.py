"""Tenant-scoped in-app notification centre.

Note: UPDATE on ``notifications`` is revoked from the tenant runtime role by an
owner-approved security remediation. Read state is therefore stored in the
INSERT-only ``notification_reads`` table and projected onto responses.
"""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.api.deps import get_clinic_context_with_rls, get_db_with_rls_context
from app.core.errors import NotFoundError
from app.models.platform import Notification, NotificationRead
from app.schemas.notifications import NotificationOut, NotificationPage, UnreadCount
from app.services.tenancy import ClinicContext

router = APIRouter(prefix="/clinics/{clinic_id}", tags=["Notifications"])


def _notification_out(notification: Notification, read_at) -> NotificationOut:
    payload = NotificationOut.model_validate(notification)
    payload.read_at = read_at
    return payload


def _read_map(db: Session, context: ClinicContext, ids: list[uuid.UUID]) -> dict[uuid.UUID, object]:
    if not ids:
        return {}
    rows = db.execute(
        select(NotificationRead.notification_id, NotificationRead.read_at).where(
            NotificationRead.clinic_id == context.clinic_id,
            NotificationRead.user_id == context.user_id,
            NotificationRead.notification_id.in_(ids),
        )
    ).all()
    return {row.notification_id: row.read_at for row in rows}


@router.get("/notifications", response_model=NotificationPage)
def list_notifications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> NotificationPage:
    base = select(Notification).where(
        Notification.clinic_id == context.clinic_id,
        Notification.user_id == context.user_id,
    )
    total = db.execute(
        select(func.count()).select_from(base.subquery())
    ).scalar_one()
    rows = (
        db.execute(
            base.order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .scalars()
        .all()
    )
    read_map = _read_map(db, context, [row.id for row in rows])
    unread = db.execute(
        select(func.count())
        .select_from(Notification)
        .outerjoin(
            NotificationRead,
            (NotificationRead.notification_id == Notification.id)
            & (NotificationRead.user_id == context.user_id),
        )
        .where(
            Notification.clinic_id == context.clinic_id,
            Notification.user_id == context.user_id,
            NotificationRead.id.is_(None),
        )
    ).scalar_one()
    return NotificationPage(
        items=[_notification_out(row, read_map.get(row.id)) for row in rows],
        total=total,
        unread=unread,
        page=page,
        page_size=page_size,
    )


@router.get("/notifications/unread-count", response_model=UnreadCount)
def unread_count(
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> UnreadCount:
    count = db.execute(
        select(func.count())
        .select_from(Notification)
        .outerjoin(
            NotificationRead,
            (NotificationRead.notification_id == Notification.id)
            & (NotificationRead.user_id == context.user_id),
        )
        .where(
            Notification.clinic_id == context.clinic_id,
            Notification.user_id == context.user_id,
            NotificationRead.id.is_(None),
        )
    ).scalar_one()
    return UnreadCount(unread=count)


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: uuid.UUID,
    context: ClinicContext = Depends(get_clinic_context_with_rls),
    db: Session = Depends(get_db_with_rls_context),
) -> NotificationOut:
    notification = db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.clinic_id == context.clinic_id,
            Notification.user_id == context.user_id,
        )
    ).scalar_one_or_none()
    if notification is None:
        raise NotFoundError()
    read_at = db.execute(
        select(NotificationRead.read_at).where(
            NotificationRead.notification_id == notification_id,
            NotificationRead.user_id == context.user_id,
            NotificationRead.clinic_id == context.clinic_id,
        )
    ).scalars().first()
    if read_at is None:
        from app.core.security import utcnow

        db.execute(
            pg_insert(NotificationRead)
            .values(
                id=uuid.uuid4(),
                user_id=context.user_id,
                clinic_id=context.clinic_id,
                notification_id=notification_id,
                read_at=utcnow(),
            )
            .on_conflict_do_nothing(index_elements=["user_id", "notification_id"])
        )
        db.commit()
        read_at = db.execute(
            select(NotificationRead.read_at).where(
                NotificationRead.notification_id == notification_id,
                NotificationRead.user_id == context.user_id,
            )
        ).scalars().first()
    return _notification_out(notification, read_at)
