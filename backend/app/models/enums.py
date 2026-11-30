from enum import StrEnum


class ClinicStatus(StrEnum):
    active = "active"
    suspended = "suspended"


class MembershipRole(StrEnum):
    clinic_admin = "clinic_admin"
    receptionist = "receptionist"
    doctor = "doctor"
    patient = "patient"


class MembershipStatus(StrEnum):
    active = "active"
    inactive = "inactive"


class Gender(StrEnum):
    female = "female"
    male = "male"
    other = "other"
    prefer_not_to_say = "prefer_not_to_say"


class AppointmentStatus(StrEnum):
    confirmed = "confirmed"
    checked_in = "checked_in"
    in_progress = "in_progress"
    completed = "completed"
    cancelled = "cancelled"
    no_show = "no_show"


class AppointmentSource(StrEnum):
    online = "online"
    reception = "reception"
    walk_in = "walk_in"
    phone = "phone"


class ScheduleExceptionType(StrEnum):
    leave = "leave"
    closed = "closed"
    extra = "extra"
    delay = "delay"
    temporarily_unavailable = "temporarily_unavailable"


ACTIVE_DOCTOR_EXCEPTION_TYPES = (
    ScheduleExceptionType.delay,
    ScheduleExceptionType.temporarily_unavailable,
)


class AvailabilityStatus(StrEnum):
    available = "available"
    delayed = "delayed"
    temporarily_unavailable = "temporarily_unavailable"


class ExceptionStatus(StrEnum):
    active = "active"
    resolved = "resolved"


class CoordinationStatus(StrEnum):
    pending = "pending"
    contacted = "contacted"
    rescheduled = "rescheduled"
    complete = "complete"


class NotificationDeliveryStatus(StrEnum):
    pending = "pending"
    delivered = "delivered"
    failed = "failed"


class QueueStatus(StrEnum):
    waiting = "waiting"
    called = "called"
    in_progress = "in_progress"
    done = "done"
    skipped = "skipped"


class InvoiceStatus(StrEnum):
    unpaid = "unpaid"
    partial = "partial"
    paid = "paid"
    partially_refunded = "partially_refunded"
    refunded = "refunded"
    void = "void"


class PaymentMethod(StrEnum):
    cash = "cash"
    upi = "upi"
    card = "card"
    other = "other"


class PaymentStatus(StrEnum):
    succeeded = "succeeded"
    partially_refunded = "partially_refunded"
    refunded = "refunded"


class RefundStatus(StrEnum):
    completed = "completed"


class OutboxStatus(StrEnum):
    pending = "pending"
    sent = "sent"
    failed = "failed"


class NotificationType(StrEnum):
    appointment_booked = "appointment_booked"
    appointment_cancelled = "appointment_cancelled"
    appointment_rescheduled = "appointment_rescheduled"
    payment_received = "payment_received"
    queue_called = "queue_called"
    system = "system"
    doctor_delayed = "doctor_delayed"
    doctor_unavailable = "doctor_unavailable"
    availability_restored = "availability_restored"
    appointment_needs_attention = "appointment_needs_attention"


class AuthTokenPurpose(StrEnum):
    password_reset = "password_reset"
    email_verification = "email_verification"
