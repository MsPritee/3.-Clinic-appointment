import uuid
from datetime import date

from pydantic import BaseModel


class OverviewOut(BaseModel):
    date: date
    timezone: str
    currency: str
    appointments_today: int
    completed_today: int
    cancelled_today: int
    no_show_today: int
    waiting_now: int
    in_progress_now: int
    collections_today_minor: int
    refunds_today_minor: int
    outstanding_minor: int
    upcoming_7_days: int
    active_doctors: int
    active_patients: int


class AppointmentTrendRow(BaseModel):
    date: date
    total: int
    completed: int
    cancelled: int
    no_show: int
    confirmed: int


class RevenueTrendRow(BaseModel):
    date: date
    collected_minor: int
    refunded_minor: int
    net_minor: int


class DoctorUtilizationRow(BaseModel):
    doctor_id: uuid.UUID
    doctor_name: str
    specialty: str
    scheduled_minutes: int
    booked_minutes: int
    completed_visits: int
    utilization_pct: float


class ReportRange(BaseModel):
    from_date: date
    to_date: date
    timezone: str
    currency: str


class AppointmentsReport(ReportRange):
    rows: list[AppointmentTrendRow]
    total: int
    completed: int
    cancelled: int
    no_show: int


class RevenueReport(ReportRange):
    rows: list[RevenueTrendRow]
    collected_minor: int
    refunded_minor: int
    net_minor: int


class UtilizationReport(ReportRange):
    rows: list[DoctorUtilizationRow]
