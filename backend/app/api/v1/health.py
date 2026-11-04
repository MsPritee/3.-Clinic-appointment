import logging

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.common import HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])
logger = logging.getLogger("clinicflow.readiness")


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    database = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        database = "unavailable"
    return HealthResponse(
        status="ok" if database == "ok" else "degraded",
        database=database,
        environment=settings.environment,
    )


@router.get("/ready", response_model=ReadinessResponse)
def ready(response: Response, db: Session = Depends(get_db)) -> ReadinessResponse:
    """Report whether required dependencies are usable for traffic.

    ``/health`` stays a liveness signal that only proves the process answers.
    Readiness additionally requires database connectivity and an initialised
    schema (a populated ``alembic_version``), because the application cannot
    serve tenant traffic before migrations have run.

    The response deliberately contains no migration identifier, DSN, SQL, or
    exception text; failures are logged server-side at warning level using only
    the exception type.
    """
    database = "ok"
    schema = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001 - readiness must fail closed
        logger.warning("readiness database check failed: %s", type(exc).__name__)
        database = "unavailable"
        schema = "unknown"
    else:
        try:
            version = db.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
        except Exception as exc:  # noqa: BLE001 - table may not exist yet
            logger.warning("readiness schema check failed: %s", type(exc).__name__)
            schema = "unavailable"
        else:
            if not version:
                schema = "unavailable"

    if database != "ok" or schema != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="not_ready",
            checks={"database": database, "schema": schema},
        )
    return ReadinessResponse(
        status="ready",
        checks={"database": "ok", "schema": "ok"},
    )
