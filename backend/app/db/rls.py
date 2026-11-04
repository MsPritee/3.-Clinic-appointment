"""RLS context helpers for existing connections and sessions.

The authoritative request-scoped implementation lives in ``app.db.session``:
``RLSSession`` stores context in ``session.info`` and replays it on every
transaction begin. These helpers are thin adapters for DB-level callers.

Never use ``SET LOCAL name = :param``: PostgreSQL does not accept bind
parameters in ``SET`` statements. Use the ``set_config(name, value, true)``
function instead.
"""

from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from app.db.session import (
    CLINIC_CONTEXT_GUC,
    USER_CONTEXT_GUC,
    normalise_uuid,
    set_clinic_context,
    set_user_context,
)


def _apply(connection: Connection | Session, name: str, value: str) -> None:
    connection.execute(
        text("SELECT set_config(:name, :value, true)"),
        {"name": name, "value": value},
    )


@contextmanager
def set_rls_context(
    connection: Connection, user_id: UUID | None = None, clinic_id: UUID | None = None
):
    """Apply transaction-local RLS context to a connection.

    Context is cleared when the surrounding transaction ends. Callers that need
    context replay across commits must use a ``RLSSession`` instead.
    """
    if user_id is not None:
        _apply(connection, USER_CONTEXT_GUC, normalise_uuid(user_id))
    if clinic_id is not None:
        _apply(connection, CLINIC_CONTEXT_GUC, normalise_uuid(clinic_id))
    try:
        yield
    finally:
        # set_config(..., true) is transaction-local; explicitly clear so the
        # block does not leave context behind if the transaction continues.
        if user_id is not None:
            _apply(connection, USER_CONTEXT_GUC, "")
        if clinic_id is not None:
            _apply(connection, CLINIC_CONTEXT_GUC, "")


def set_rls_on_session(
    session: Session, user_id: UUID | None = None, clinic_id: UUID | None = None
) -> None:
    """Apply RLS context to a session using the supported helper API.

    Unlike the previous broken ``before_execute`` listener, this stores context
    in ``session.info`` so ``RLSSession`` can replay it on later transactions.
    """
    if user_id is not None:
        set_user_context(session, user_id)
    if clinic_id is not None:
        set_clinic_context(session, clinic_id)
