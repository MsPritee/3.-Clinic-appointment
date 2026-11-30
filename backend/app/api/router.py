from fastapi import APIRouter

from app.api.v1 import (
    appointments,
    auth,
    availability,
    billing,
    catalog,
    clinic,
    health,
    notifications,
    platform,
    public,
    queue,
    reports,
)
from app.api.v2 import public as public_v2

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(public.router)
api_router.include_router(clinic.router)
api_router.include_router(catalog.router)
api_router.include_router(availability.router)
api_router.include_router(notifications.router)
api_router.include_router(appointments.router)
api_router.include_router(queue.router)
api_router.include_router(billing.router)
api_router.include_router(reports.router)
api_router.include_router(platform.router)

# Version 2 is additive: v1 contracts remain unchanged for existing consumers.
api_v2_router = APIRouter(prefix="/api/v2")
api_v2_router.include_router(public_v2.router)
