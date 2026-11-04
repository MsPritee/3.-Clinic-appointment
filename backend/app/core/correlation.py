"""
Request correlation ID middleware for distributed tracing.

This middleware assigns a unique correlation ID to each request,
which can be used to trace requests across services and logs.

Usage:
    app.add_middleware(CorrelationMiddleware)

The correlation ID is:
1. Generated if not present in request headers
2. Added to response headers
3. Available in request.state.correlation_id
4. Included in structured logs

The middleware follows the ASGI middleware contract (``__init__(app)`` plus
``async __call__(scope, receive, send)``) rather than the older
``BaseHTTPMiddleware`` dispatch signature. This keeps it compatible with
Starlette/FastAPI versions that instantiate middleware with the wrapped app.
"""
import re
import uuid

from fastapi import Request
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Correlation IDs are reflected in a response header, so only accept a
# conservative character set and bounded length. Anything else is replaced
# with a server-generated UUID to avoid header injection.
_VALID_CORRELATION_ID = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class CorrelationMiddleware:
    """
    ASGI middleware for request correlation IDs.

    This middleware:
    1. Checks for X-Correlation-ID header (validated, otherwise replaced)
    2. Generates a new UUID if not present
    3. Stores it in request.state.correlation_id
    4. Adds it to response headers
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = Headers(scope=scope).get("X-Correlation-ID", "")
        if not _VALID_CORRELATION_ID.fullmatch(correlation_id):
            correlation_id = str(uuid.uuid4())

        scope.setdefault("state", {})["correlation_id"] = correlation_id

        async def send_with_correlation_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["X-Correlation-ID"] = correlation_id
            await send(message)

        await self.app(scope, receive, send_with_correlation_id)


def get_correlation_id(request: Request) -> str:
    """
    Get the correlation ID from the request, creating one if absent.

    This can be used in endpoints to include the correlation ID in logs.

    Example:
        @router.get("/appointments")
        async def get_appointments(request: Request):
            correlation_id = get_correlation_id(request)
            logger.info("Processing request", correlation_id=correlation_id)
            ...
    """
    correlation_id = getattr(request.state, "correlation_id", None)
    if not correlation_id:
        correlation_id = str(uuid.uuid4())
        request.state.correlation_id = correlation_id
    return correlation_id
