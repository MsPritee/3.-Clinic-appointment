import logging
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path

logger = logging.getLogger(__name__)


class EmailSender:
    def send(self, to: str, subject: str, body: str) -> None:
        raise NotImplementedError


class FileEmailSender(EmailSender):
    """Development sink: writes .eml files instead of delivering real email."""

    def __init__(self, directory: Path | None = None) -> None:
        self.directory = directory or Path("var/dev_mail")

    def send(self, to: str, subject: str, body: str) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        message = EmailMessage()
        message["From"] = "ClinicFlow <no-reply@clinicflow.local>"
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        safe_to = "".join(ch if ch.isalnum() or ch in "@.-" else "_" for ch in to)[:80]
        path = self.directory / f"{stamp}-{safe_to}.eml"
        path.write_text(message.as_string(), encoding="utf-8")
        logger.info("Development email written to %s for %s: %s", path, to, subject)


class ConsoleEmailSender(EmailSender):
    def send(self, to: str, subject: str, body: str) -> None:
        # AF-14: never log the delivery body, which can carry raw auth tokens.
        logger.info("EMAIL to=%s subject=%s", to, subject)


def get_email_sender() -> EmailSender:
    return FileEmailSender()
