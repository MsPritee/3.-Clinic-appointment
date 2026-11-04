from fastapi import APIRouter

from app.api.v1 import (
    appointments,
    auth,
    availability,
    billing,
    catalog,
    clinic,
    health,
    platform,
    public,
    queue,
    reports,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(public.router)
api_router.include_router(clinic.router)
api_router.include_router(catalog.router)
api_router.include_router(availability.router)
api_router.include_router(appointments.router)
api_router.include_router(queue.router)
api_router.include_router(billing.router)
api_router.include_router(reports.router)
api_router.include_router(platform.router)
