import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router, api_v2_router
from app.core.config import settings
from app.core.correlation import CorrelationMiddleware
from app.core.errors import AppError
from app.core.logging import configure_logging, request_id_var
from app.core.rate_limit import GENERAL_RATE_LIMIT, RateLimitMiddleware

logger = logging.getLogger("clinicflow.request")


def create_app() -> FastAPI:
    # Fail before any middleware, route, or listener is registered. The
    # Settings constructor already enforces this; the explicit call keeps the
    # startup contract visible and testable at the application boundary.
    settings.validate_startup_secret()
    settings.validate_pooling_mode()
    configure_logging(settings.environment)
    application = FastAPI(
        title="ClinicFlow API",
        version="1.0.0",
        description=(
            "Multi-tenant clinic appointment and operations platform. "
            "Covers scheduling, reception, live queue, payment records, and reporting."
        ),
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-ID",
            "Idempotency-Key",
            "X-Correlation-ID",
        ],
        expose_headers=["X-Request-ID", "X-Correlation-ID"],
        max_age=600,
    )
    application.add_middleware(GZipMiddleware, minimum_size=1024)

    # Add correlation ID middleware for distributed tracing
    application.add_middleware(CorrelationMiddleware)

    # Add rate limiting middleware (disabled in development)
    if settings.is_production:
        application.add_middleware(RateLimitMiddleware, default_limits=[GENERAL_RATE_LIMIT])

    @application.middleware("http")
    async def request_context(request: Request, call_next):
        # Use correlation ID if set by CorrelationMiddleware, otherwise generate
        request_id = (
            getattr(request.state, "correlation_id", None)
            or request.headers.get("x-request-id")
            or uuid.uuid4().hex
        )
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            request_id_var.reset(token)
            raise
        duration_ms = round((time.perf_counter() - started) * 1000, 1)
        request_id_var.reset(token)
        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        logger.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "correlation_id": request_id,
            },
        )
        return response

    @application.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
            headers={"Cache-Control": "no-store"},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Please check the highlighted fields.",
                    "details": {"fields": jsonable_encoder(exc.errors())},
                }
            },
        )

    @application.exception_handler(HTTPException)
    async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                    "details": {},
                }
            },
            headers=exc.headers,
        )

    @application.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        # IR-10 / O7: log diagnostics only. Database errors can embed the SQL
        # statement and driver messages, so neither ``str(exc)`` nor a
        # traceback (``exc_info``) is emitted here. The correlation id links the
        # sanitized record to the request.
        logger.error(
            "unhandled error type=%s method=%s path=%s status=%s code=%s correlation_id=%s",
            type(exc).__name__,
            request.method,
            request.url.path,
            500,
            "INTERNAL_ERROR",
            getattr(request.state, "correlation_id", None),
            extra={
                "error_type": type(exc).__name__,
                "method": request.method,
                "path": request.url.path,
                "status_code": 500,
                "code": "INTERNAL_ERROR",
                "correlation_id": getattr(request.state, "correlation_id", None),
            },
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Something went wrong. Please try again.",
                    "details": {},
                }
            },
        )

    @application.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {"name": "ClinicFlow API", "docs": "/docs", "health": "/api/v1/health"}

    application.include_router(api_router)
    application.include_router(api_v2_router)
    return application


app = create_app()
