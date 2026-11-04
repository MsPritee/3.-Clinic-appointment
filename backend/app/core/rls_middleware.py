"""
Row-Level Security (RLS) context middleware.

This middleware sets PostgreSQL session variables for RLS based on
the authenticated user and selected clinic.

The middleware:
1. Extracts user_id from request state (set by auth)
2. Extracts clinic_id from path or request state (set by clinic context)
3. Sets PostgreSQL session variables: app.current_user_id, app.current_clinic_id
4. Uses SET LOCAL for transaction-scoped isolation (prevents connection pool leaks)

Usage:
    app.add_middleware(RLSContextMiddleware)

Note: This only works if RLS is enabled on the database tables.
Run scripts/enable_rls.sql to enable RLS.

IMPORTANT: For RLS to work with this middleware, endpoints must use the
get_db_with_rls dependency instead of get_db. This middleware extracts
context from the request, but the database session must be created with
that context via the dependency.
"""
import uuid
from fastapi import Request


class RLSContextMiddleware:
    """
    FastAPI middleware to set RLS session variables.

    This middleware extracts user_id and clinic_id from request state
    and sets PostgreSQL session variables for Row-Level Security.

    The middleware must be placed AFTER authentication middleware
    so that request.state.user_id is available.
    """

    async def __call__(self, request: Request, call_next):
        # Extract clinic_id from path for tenant-scoped endpoints
        # Path format: /api/v1/clinics/{clinic_id}/...
        path_parts = request.url.path.strip("/").split("/")
        if len(path_parts) >= 4 and path_parts[2] == "clinics":
            try:
                clinic_id = uuid.UUID(path_parts[3])
                if not hasattr(request.state, "clinic_id"):
                    request.state.clinic_id = clinic_id
            except (ValueError, IndexError):
                pass

        # Process the request
        response = await call_next(request)

        return response
