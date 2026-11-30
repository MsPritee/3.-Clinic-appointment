import argparse
import logging
import time

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import (
    SessionLocal,
    clear_rls_context,
    create_auth_worker_session,
    engine,
    get_auth_worker_engine,
)
from app.services.notifications import process_outbox, schedule_reminders

logger = logging.getLogger("clinicflow.worker")
LOCK_KEY = 741_852_963
AUTH_LOCK_KEY = 741_852_964


class WorkerContextUnavailable(RuntimeError):
    """AF-15: the worker tick cannot establish a validated tenant context.

    The message is static and never contains a DSN, role or credential.
    """


def _context_is_established(user_id: str | None, clinic_id: str | None) -> bool:
    """Return whether a validated tenant context component is present."""
    return bool(str(user_id or "").strip()) or bool(str(clinic_id or "").strip())


def _require_valid_context(db: Session) -> None:
    """AF-15 fail-closed tenant context gate (design 0.9E §7.5 Control D).

    Tenant-scoped worker work may only run on a session that carries a
    validated context; a missing context fails closed before any tenant query.
    """
    context = db.info.get("rls_context") or {}
    user_id = context.get("user_id") or ""
    clinic_id = context.get("clinic_id") or ""
    if not _context_is_established(user_id, clinic_id):
        raise WorkerContextUnavailable(
            "worker tenant context is not established; refusing tenant-scoped work"
        )


def _run_tenant_tick(db: Session) -> tuple[int, int]:
    """Run one tenant-scoped worker tick; fail closed before any tenant query."""
    _require_valid_context(db)
    reminders = schedule_reminders(db)
    sent = process_outbox(db)
    return sent, reminders


def run_once() -> tuple[int, int]:
    """Drain the tenant outbox and queue reminders with the tenant worker lock.

    This remains tenant-only. Central authentication delivery runs under a
    separate credential and lock in :func:`run_auth_once`.
    """
    sent = 0
    reminders = 0
    with engine.connect() as lock_connection:
        with lock_connection.begin():
            locked = lock_connection.execute(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": LOCK_KEY}
            ).scalar()
            if not locked:
                logger.info("worker tick skipped; another worker holds the lock")
                return sent, reminders
            with SessionLocal() as db:
                try:
                    sent, reminders = _run_tenant_tick(db)
                finally:
                    clear_rls_context(db)
    logger.info("worker tick complete", extra={"sent": sent, "reminders": reminders})
    return sent, reminders


def _run_auth_tick(db: Session) -> int:
    """Run one central authentication outbox tick.

    The session carries no tenant context: row-level security on the dedicated
    ``clinicflow_auth_worker`` credential restricts it to
    ``password_reset`` / ``email_verification`` rows with ``clinic_id IS NULL``.
    """
    return process_outbox(db)


def run_auth_once() -> int:
    """Deliver central authentication messages under a dedicated worker lock."""
    delivered = 0
    with get_auth_worker_engine().connect() as lock_connection:
        with lock_connection.begin():
            locked = lock_connection.execute(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": AUTH_LOCK_KEY}
            ).scalar()
            if not locked:
                logger.info("auth worker tick skipped; another worker holds the lock")
                return delivered
            db = create_auth_worker_session()
            try:
                delivered = _run_auth_tick(db)
            finally:
                db.close()
    logger.info("auth worker tick complete", extra={"sent": delivered})
    return delivered


def _auth_worker_configured() -> bool:
    """Return whether a dedicated central authentication worker URL is present."""
    return bool((settings.database_auth_worker_url or "").strip())


def run_forever(interval_seconds: int) -> None:
    logger.info("worker started", extra={"interval_seconds": interval_seconds})
    auth_enabled = _auth_worker_configured()
    if not auth_enabled:
        logger.warning(
            "central authentication delivery disabled; DATABASE_AUTH_WORKER_URL is not configured"
        )
    while True:
        try:
            run_once()
        except Exception:
            logger.exception("tenant worker tick failed")
        if auth_enabled:
            try:
                run_auth_once()
            except Exception:
                logger.exception("auth worker tick failed")
        time.sleep(interval_seconds)


def _require_worker_security_configuration(database_url: str | None = None) -> None:
    """AF-15: worker startup fails closed without a required security configuration."""
    url = (database_url if database_url is not None else (settings.database_url or "")).strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured; refusing to start the worker")


def _require_auth_worker_security_configuration(database_url: str | None = None) -> None:
    """AF-14: central delivery fails closed without a dedicated worker URL."""
    url = (
        database_url if database_url is not None else (settings.database_auth_worker_url or "")
    ).strip()
    if not url:
        raise RuntimeError(
            "DATABASE_AUTH_WORKER_URL is not configured; refusing central authentication delivery"
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClinicFlow notification worker")
    parser.add_argument("--once", action="store_true", help="Run one tick and exit")
    parser.add_argument(
        "--auth",
        action="store_true",
        help="Process only the central authentication outbox",
    )
    parser.add_argument("--interval", type=int, default=30, help="Seconds between ticks")
    args = parser.parse_args(argv)
    configure_logging(settings.environment)

    if args.auth:
        _require_auth_worker_security_configuration()
        if args.once:
            print(f"auth_sent={run_auth_once()}")
            return
        logger.info("worker started (auth only)", extra={"interval_seconds": args.interval})
        while True:
            try:
                run_auth_once()
            except Exception:
                logger.exception("auth worker tick failed")
            time.sleep(args.interval)

    _require_worker_security_configuration()
    if args.once:
        sent, reminders = run_once()
        auth_sent = run_auth_once() if _auth_worker_configured() else 0
        print(f"sent={sent} reminders={reminders} auth_sent={auth_sent}")
        return
    run_forever(args.interval)


if __name__ == "__main__":
    main()
