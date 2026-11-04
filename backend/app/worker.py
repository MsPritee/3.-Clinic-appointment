import argparse
import logging
import time

from sqlalchemy import text

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal, engine
from app.services.notifications import process_outbox, schedule_reminders

logger = logging.getLogger("clinicflow.worker")
LOCK_KEY = 741_852_963


def run_once() -> tuple[int, int]:
    """Drain the outbox and queue reminders with a single cluster-wide worker lock."""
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
                reminders = schedule_reminders(db)
                sent = process_outbox(db)
    logger.info("worker tick complete", extra={"sent": sent, "reminders": reminders})
    return sent, reminders


def run_forever(interval_seconds: int) -> None:
    logger.info("worker started", extra={"interval_seconds": interval_seconds})
    while True:
        try:
            run_once()
        except Exception:
            logger.exception("worker tick failed")
        time.sleep(interval_seconds)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ClinicFlow notification worker")
    parser.add_argument("--once", action="store_true", help="Run one tick and exit")
    parser.add_argument("--interval", type=int, default=30, help="Seconds between ticks")
    args = parser.parse_args(argv)
    configure_logging(settings.environment)
    if args.once:
        sent, reminders = run_once()
        print(f"sent={sent} reminders={reminders}")
        return
    run_forever(args.interval)


if __name__ == "__main__":
    main()
