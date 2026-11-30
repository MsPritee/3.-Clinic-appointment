import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

from app.core.redaction import add_redaction_filter, redact_value

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        if record.exc_info and not record.exc_text:
            record.exc_text = self.formatException(record.exc_info)
        if record.exc_text:
            payload["exception"] = record.exc_text
        for key in (
            "method",
            "path",
            "status_code",
            "duration_ms",
            "user_id",
            "clinic_id",
            "correlation_id",
            "error_type",
            "code",
        ):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        # Defence in depth: the handler filter already sanitizes the record, but
        # the structured payload is redacted again so a formatter added without
        # the filter cannot emit a secret.
        return json.dumps(redact_value(payload), default=str)


def configure_logging(environment: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    if environment in {"production", "staging"}:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    # IR-10 / O7: no secret may reach a log handler in any environment,
    # including verbose development output.
    add_redaction_filter(handler)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").disabled = True
