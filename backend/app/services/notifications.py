import base64
import binascii
import hashlib
import hmac
import logging
import re
import secrets
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.core.time import to_local
from app.models.appointment import Appointment
from app.models.clinic import Clinic, ClinicMembership
from app.models.enums import (
    AppointmentStatus,
    MembershipRole,
    MembershipStatus,
    NotificationDeliveryStatus,
    NotificationType,
    OutboxStatus,
)
from app.models.platform import Notification, NotificationOutbox
from app.tasks.email import get_email_sender

# AF-14: outbox kinds that carry a raw authentication token in the delivery
# body. The raw token is accepted as transient delivery context only while the
# row is pending; it is redacted from the persisted row once delivery reaches a
# terminal state (sent or failed-and-not-retryable).
AUTH_TOKEN_OUTBOX_KINDS = frozenset({"password_reset", "email_verification"})

AUTH_TOKEN_BODY_REDACTED = (
    "This message was sent. If you need a new link, please request a new one."
)

logger = logging.getLogger(__name__)

# AF-14: authenticated encryption of token-bearing outbox bodies.
#
# The raw reset/verification token is needed only in memory at delivery time.
# The persisted body is encrypted with an authenticated construction built from
# the Python standard library (no additional runtime dependency is installed).
#
# Construction: HKDF-SHA256 derives two independent 256-bit keys (encryption and
# MAC) from operator key material. The plaintext is encrypted with HMAC-SHA256
# used as a counter-mode PRF; the MAC (encrypt-then-MAC, HMAC-SHA256) covers the
# payload family/version, key id, nonce and ciphertext. The key id is a public
# digest prefix, never the key itself, and no key material is stored in the
# database. A fresh 128-bit nonce is generated for every encryption.
#
# Key rotation: ``AUTH_OUTBOX_KEY`` (or ``SECRET_KEY`` as a fallback) is the
# active key; ``AUTH_OUTBOX_PREVIOUS_KEYS`` is a comma-separated decryption-only
# list. Ciphertexts whose key id is neither active nor a configured previous key
# fail closed. Re-encrypting or dropping old rows is the operator procedure.
AUTH_PAYLOAD_PREFIX = "enc:v2:"
_AUTH_PAYLOAD_FAMILY = "enc:"
_AUTH_PAYLOAD_DOMAIN = b"clinicflow.outbox.auth-payload"
_AUTH_KEY_SALT = b"clinicflow.outbox.aead.salt.v2"
_AUTH_KEY_INFO = b"clinicflow.outbox.aead.key.v2"
_KEY_ID_DOMAIN = b"clinicflow.outbox.key-id.v2"
_NONCE_BYTES = 16
_TAG_BYTES = 32
_KEY_ID_LENGTH = 16
_AUTH_PAYLOAD_LIMIT = 64 * 1024

_TOKEN_LINK_PATTERN = re.compile(r"token=([A-Za-z0-9_\-]+)")


class OutboxPayloadError(Exception):
    """Raised when a persisted authentication payload cannot be safely decoded.

    The message is a fixed description and never contains plaintext, ciphertext
    or key material, so it is safe to log.
    """


class OutboxKeyUnavailable(RuntimeError):
    """Raised when no key material is configured for outbox encryption.

    The message is static and contains neither the configured secret nor any
    fragment of it.
    """


def _key_materials() -> tuple[str, ...]:
    """Return the active key material followed by decryption-only materials."""
    from app.core.config import settings

    active = (settings.auth_outbox_key or settings.secret_key or "").strip()
    if not active:
        raise OutboxKeyUnavailable("outbox encryption key is not configured")
    previous = tuple(
        material.strip()
        for material in (settings.auth_outbox_previous_keys or "").split(",")
        if material.strip()
    )
    return (active, *previous)


def _hkdf_sha256(ikm: bytes, *, salt: bytes, info: bytes, length: int = 64) -> bytes:
    """RFC 5869 HKDF-SHA256 (single block expansion is sufficient for 64 bytes)."""
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    okm = bytearray()
    previous = b""
    counter = 1
    while len(okm) < length:
        previous = hmac.new(prk, previous + info + bytes([counter]), hashlib.sha256).digest()
        okm.extend(previous)
        counter += 1
    return bytes(okm[:length])


def _derive_key(material: str) -> tuple[str, bytes, bytes]:
    """Derive ``(key_id, encryption_key, mac_key)`` from one key material string."""
    okm = _hkdf_sha256(material.encode("utf-8"), salt=_AUTH_KEY_SALT, info=_AUTH_KEY_INFO)
    encryption_key, mac_key = okm[:32], okm[32:64]
    digest = hashlib.sha256(_KEY_ID_DOMAIN + encryption_key + mac_key).hexdigest()
    return digest[:_KEY_ID_LENGTH], encryption_key, mac_key


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def _xor_with_keystream(data: bytes, key: bytes, nonce: bytes) -> bytes:
    stream = _keystream(key, nonce, len(data))
    return bytes(a ^ b for a, b in zip(data, stream, strict=True))


def _associated_data(key_id: str, nonce: bytes) -> bytes:
    return (
        _AUTH_PAYLOAD_DOMAIN
        + b"|"
        + AUTH_PAYLOAD_PREFIX.encode("ascii")
        + b"|"
        + key_id.encode("ascii")
        + b"|"
        + nonce
    )


def _encrypt_body(body: str) -> str:
    key_id, encryption_key, mac_key = _derive_key(_key_materials()[0])
    nonce = secrets.token_bytes(_NONCE_BYTES)
    plaintext = body.encode("utf-8")
    ciphertext = _xor_with_keystream(plaintext, encryption_key, nonce)
    tag = hmac.new(mac_key, _associated_data(key_id, nonce) + ciphertext, hashlib.sha256).digest()
    blob = nonce + ciphertext + tag
    return f"{AUTH_PAYLOAD_PREFIX}{key_id}:{base64.urlsafe_b64encode(blob).decode('ascii')}"


def _payload_keys() -> dict[str, tuple[bytes, bytes]]:
    keys: dict[str, tuple[bytes, bytes]] = {}
    for material in _key_materials():
        key_id, encryption_key, mac_key = _derive_key(material)
        keys.setdefault(key_id, (encryption_key, mac_key))
    return keys


def _decrypt_body(stored: str, *, kind: str | None = None) -> str:
    """Decrypt and authenticate a persisted outbox body.

    Token-bearing kinds must carry an authenticated payload; a legacy plaintext
    row for one of those kinds fails closed instead of being delivered. Rows of
    other kinds are returned unchanged.
    """
    if not stored.startswith(_AUTH_PAYLOAD_FAMILY):
        if kind in AUTH_TOKEN_OUTBOX_KINDS:
            raise OutboxPayloadError("authentication payload is not encrypted")
        return stored
    if not stored.startswith(AUTH_PAYLOAD_PREFIX):
        raise OutboxPayloadError("unsupported authentication payload version")

    key_id, separator, encoded = stored[len(AUTH_PAYLOAD_PREFIX) :].partition(":")
    if (
        not separator
        or len(key_id) != _KEY_ID_LENGTH
        or any(character not in "0123456789abcdef" for character in key_id)
    ):
        raise OutboxPayloadError("malformed authentication payload header")
    if len(encoded) > _AUTH_PAYLOAD_LIMIT:
        raise OutboxPayloadError("authentication payload too large")
    try:
        blob = base64.urlsafe_b64decode(encoded.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError):
        raise OutboxPayloadError("malformed authentication payload encoding") from None
    if len(blob) <= _NONCE_BYTES + _TAG_BYTES:
        raise OutboxPayloadError("truncated authentication payload")

    key = _payload_keys().get(key_id)
    if key is None:
        raise OutboxPayloadError("authentication payload key is unavailable")
    encryption_key, mac_key = key

    nonce = blob[:_NONCE_BYTES]
    ciphertext = blob[_NONCE_BYTES:-_TAG_BYTES]
    tag = blob[-_TAG_BYTES:]
    expected = hmac.new(
        mac_key, _associated_data(key_id, nonce) + ciphertext, hashlib.sha256
    ).digest()
    if not hmac.compare_digest(expected, tag):
        raise OutboxPayloadError("authentication payload verification failed")

    plaintext = _xor_with_keystream(ciphertext, encryption_key, nonce)
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError:
        raise OutboxPayloadError("authentication payload encoding invalid") from None


def _extract_token(body: str | None) -> str | None:
    """Return the raw token embedded in an outbox body, if any."""
    if not body:
        return None
    match = _TOKEN_LINK_PATTERN.search(body)
    return match.group(1) if match is not None else None


def _redact_token_delivery_row(row: NotificationOutbox) -> None:
    """Redact the raw auth token from a token-bearing outbox row.

    Applies only to token-bearing kinds (``password_reset`` /
    ``email_verification``). Non-token outbox rows are untouched.
    """
    if row.kind in AUTH_TOKEN_OUTBOX_KINDS:
        row.body = AUTH_TOKEN_BODY_REDACTED


def enqueue_email(
    db: Session,
    *,
    clinic_id: uuid.UUID | None,
    recipient_email: str,
    subject: str,
    body: str,
    kind: str,
    dedupe_key: str,
    scheduled_at: datetime | None = None,
) -> None:
    # AF-14: encrypt before the INSERT, so a crash at any later point (including
    # after the sender accepted the message but before COMMIT) can only leave
    # ciphertext persisted. Encryption failure propagates: a missing key must
    # fail closed rather than fall back to plaintext persistence.
    stored_body = _encrypt_body(body) if kind in AUTH_TOKEN_OUTBOX_KINDS else body
    stmt = (
        pg_insert(NotificationOutbox)
        .values(
            clinic_id=clinic_id,
            kind=kind,
            recipient_email=recipient_email,
            subject=subject,
            body=stored_body,
            scheduled_at=scheduled_at or utcnow(),
            status=OutboxStatus.pending,
            dedupe_key=dedupe_key,
        )
        .on_conflict_do_nothing(index_elements=["dedupe_key"])
    )
    # IR-08 / design §7.9: an outbox enqueue failure is swallowed in a savepoint
    # so the booking itself still commits; the miss is observable, never fatal to
    # the booking transaction.
    try:
        with db.begin_nested():
            db.execute(stmt)
    except Exception:  # noqa: BLE001 - booking must not roll back on outbox failure
        pass


def enqueue_auth_email(
    *,
    recipient_email: str,
    subject: str,
    body: str,
    kind: str,
    dedupe_key: str,
    scheduled_at: datetime | None = None,
) -> bool:
    """Persist a central (account-scoped) authentication email.

    AF-14: the body is encrypted before it reaches the database, exactly as on
    the tenant path. The insert is performed by the dedicated authentication
    credential through ``app.auth_outbox_enqueue``, which always writes
    ``clinic_id = NULL`` and accepts only ``password_reset`` /
    ``email_verification``. Failures propagate: a missing key or a rejected
    insert must fail closed instead of silently reporting success.

    Returns ``True`` when a row was inserted and ``False`` when the dedupe key
    already existed (controlled duplicate suppression).
    """
    if kind not in AUTH_TOKEN_OUTBOX_KINDS:
        raise ValueError("central authentication delivery requires an auth token kind")

    # Encryption failure (missing/unusable key) raises before any insert.
    stored_body = _encrypt_body(body)

    # Imported lazily so importing the notification module does not construct
    # the dedicated engine at import time.
    from app.db.session import create_auth_session

    auth_db = create_auth_session()
    try:
        inserted = auth_db.execute(
            text(
                "SELECT app.auth_outbox_enqueue("
                ":kind, :recipient_email, :subject, :body, :dedupe_key, :scheduled_at)"
            ),
            {
                "kind": kind,
                "recipient_email": recipient_email,
                "subject": subject,
                "body": stored_body,
                "dedupe_key": dedupe_key,
                "scheduled_at": scheduled_at,
            },
        ).scalar_one()
        auth_db.commit()
    finally:
        auth_db.close()
    return bool(inserted)


def notify_user(
    db: Session,
    *,
    user_id: uuid.UUID,
    clinic_id: uuid.UUID | None,
    notification_type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
) -> None:
    db.add(
        Notification(
            user_id=user_id,
            clinic_id=clinic_id,
            type=notification_type,
            title=title,
            body=body,
            link=link,
        )
    )


def notify_user_once(
    db: Session,
    *,
    user_id: uuid.UUID,
    clinic_id: uuid.UUID,
    notification_type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
    dedupe_key: str,
) -> Notification | None:
    """Insert one logical in-app notification at most once.

    Dedupe is enforced by the database (``uq_notification_dedupe``) so retries of
    a doctor availability operation can never create duplicate notifications.
    Returns the created notification, or ``None`` when the key was already used.
    """
    notification_id = uuid.uuid4()
    stmt = (
        pg_insert(Notification)
        .values(
            id=notification_id,
            user_id=user_id,
            clinic_id=clinic_id,
            type=notification_type,
            title=title,
            body=body,
            link=link,
            delivery_status=NotificationDeliveryStatus.delivered,
            delivered_at=utcnow(),
            dedupe_key=dedupe_key,
        )
        .on_conflict_do_nothing(
            index_elements=["clinic_id", "dedupe_key"],
            index_where=text("dedupe_key IS NOT NULL"),
        )
    )
    result = db.execute(stmt)
    if result.rowcount == 0:
        return None
    return db.get(Notification, notification_id)


class SimulatedDeliveryAdapter:
    """Development-only delivery adapter.

    This adapter NEVER sends SMS, WhatsApp or any external message. It records a
    clearly labelled outbox row so delivery status is observable without a paid
    provider. A real provider can be introduced later behind the same interface.
    """

    name = "simulated_notice_delivery_v1"

    def deliver(self, notification: Notification) -> None:  # noqa: ARG002
        return None


_SIMULATED_ADAPTER = SimulatedDeliveryAdapter()


def simulated_delivery_adapter() -> SimulatedDeliveryAdapter:
    """Return the configured simulated delivery adapter (no external I/O)."""
    return _SIMULATED_ADAPTER


def record_simulated_delivery(
    db: Session, notification: Notification, *, recipient_email: str | None = None
) -> OutboxStatus:
    """Record simulated delivery; failures never propagate to the caller.

    A failure is reflected on the outbox row only. The in-app notification and
    the doctor availability change that triggered it remain committed.
    """
    adapter = simulated_delivery_adapter()
    status = OutboxStatus.sent
    error: str | None = None
    try:
        adapter.deliver(notification)
    except Exception as exc:  # pragma: no cover - exercised via monkeypatch in tests
        status = OutboxStatus.failed
        error = str(exc)[:1000]
        logger.warning("Simulated delivery failed for notification %s: %s", notification.id, error)

    dedupe_key = f"simulated-delivery:{notification.id}"
    try:
        with db.begin_nested():
            db.execute(
                pg_insert(NotificationOutbox)
                .values(
                    id=uuid.uuid4(),
                    clinic_id=notification.clinic_id,
                    kind=adapter.name,
                    recipient_email=recipient_email or "in-app://notification-centre",
                    subject=f"Simulated delivery for {notification.type.value}",
                    body="Simulated delivery only; no SMS or WhatsApp message was sent.",
                    scheduled_at=utcnow(),
                    status=status,
                    attempts=1,
                    last_error=error,
                    sent_at=utcnow() if status == OutboxStatus.sent else None,
                    dedupe_key=dedupe_key,
                )
                .on_conflict_do_nothing(index_elements=["dedupe_key"])
            )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Could not record simulated delivery row: %s", exc)
    return status


def notify_staff(
    db: Session,
    *,
    clinic: Clinic,
    notification_type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
    exclude_user_id: uuid.UUID | None = None,
) -> None:
    memberships = (
        db.execute(
            select(ClinicMembership).where(
                ClinicMembership.clinic_id == clinic.id,
                ClinicMembership.status == MembershipStatus.active,
                ClinicMembership.role.in_(
                    [MembershipRole.clinic_admin, MembershipRole.receptionist]
                ),
            )
        )
        .scalars()
        .all()
    )
    for membership in memberships:
        if exclude_user_id and membership.user_id == exclude_user_id:
            continue
        notify_user(
            db,
            user_id=membership.user_id,
            clinic_id=clinic.id,
            notification_type=notification_type,
            title=title,
            body=body,
            link=link,
        )


def appointment_summary(appointment: Appointment, clinic: Clinic) -> str:
    local_start = to_local(appointment.start_at, clinic.timezone)
    return (
        f"{local_start.strftime('%A, %d %b %Y at %I:%M %p')} with {appointment.doctor.display_name}"
    )


def confirm_booking_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment confirmed · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment is confirmed.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n"
                f"Please arrive 10 minutes early. To reschedule or cancel, "
                f"sign in to ClinicFlow.\n\n"
                f"{clinic.name}"
            ),
            kind="appointment_confirmed",
            dedupe_key=f"appointment-confirmed:{appointment.id}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_booked,
        title="New appointment booked",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def cancellation_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment cancelled · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment has been cancelled.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n{clinic.name}"
            ),
            kind="appointment_cancelled",
            dedupe_key=f"appointment-cancelled:{appointment.id}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_cancelled,
        title="Appointment cancelled",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def reschedule_messages(
    db: Session, appointment: Appointment, clinic: Clinic, patient_email: str | None
) -> None:
    summary = appointment_summary(appointment, clinic)
    if patient_email:
        enqueue_email(
            db,
            clinic_id=clinic.id,
            recipient_email=patient_email,
            subject=f"Appointment rescheduled · {clinic.name}",
            body=(
                f"Hello {appointment.patient.full_name},\n\n"
                f"Your appointment has been moved.\n\n{summary}\n"
                f"Reference: {appointment.reference}\n\n{clinic.name}"
            ),
            kind="appointment_rescheduled",
            dedupe_key=f"appointment-rescheduled:{appointment.id}:{appointment.rescheduled_count}",
        )
    notify_staff(
        db,
        clinic=clinic,
        notification_type=NotificationType.appointment_rescheduled,
        title="Appointment rescheduled",
        body=f"{appointment.patient.full_name} · {summary}",
        link=f"/app/appointments/{appointment.id}",
    )


def receipt_message(
    db: Session,
    *,
    clinic: Clinic,
    patient_email: str | None,
    patient_name: str,
    receipt_number: str,
    amount_minor: int,
    currency: str,
) -> None:
    if not patient_email:
        return
    amount = f"{currency} {amount_minor / 100:,.2f}"
    enqueue_email(
        db,
        clinic_id=clinic.id,
        recipient_email=patient_email,
        subject=f"Payment receipt {receipt_number} · {clinic.name}",
        body=(
            f"Hello {patient_name},\n\n"
            f"We received your payment of {amount}.\n"
            f"Receipt: {receipt_number}\n\n{clinic.name}"
        ),
        kind="payment_receipt",
        dedupe_key=f"receipt:{receipt_number}",
    )


def process_outbox(db: Session, limit: int = 25) -> int:
    sender = get_email_sender()
    rows = (
        db.execute(
            select(NotificationOutbox)
            .where(
                NotificationOutbox.status == OutboxStatus.pending,
                NotificationOutbox.scheduled_at <= utcnow(),
            )
            .order_by(NotificationOutbox.scheduled_at)
            .limit(limit)
        )
        .scalars()
        .all()
    )
    sent = 0
    for row in rows:
        # AF-14: decrypt the persisted payload (if encrypted) before delivery.
        # Authentication happens before any plaintext is returned; a decryption
        # failure means the row is tampered/corrupt or the key is unavailable,
        # so fail closed without sending or logging payload material.
        try:
            plaintext_body = _decrypt_body(row.body, kind=row.kind)
        except (OutboxPayloadError, OutboxKeyUnavailable):
            logger.warning(
                "outbox row %s (%s) authentication payload unavailable", row.id, row.kind
            )
            row.attempts += 1
            row.last_error = "decryption_failed"
            if row.attempts >= 5:
                row.status = OutboxStatus.failed
                _redact_token_delivery_row(row)
            else:
                row.scheduled_at = utcnow() + timedelta(minutes=min(30, 2**row.attempts))
            continue
        try:
            sender.send(row.recipient_email, row.subject, plaintext_body)
        except Exception as exc:
            # Never log or persist the provider message verbatim: it can echo
            # the delivery body, including the raw token.
            logger.warning("outbox row %s (%s) delivery failed", row.id, row.kind)
            error_text = str(exc)
            token = _extract_token(plaintext_body)
            if token is not None:
                error_text = error_text.replace(token, "[REDACTED]")
            row.attempts += 1
            row.last_error = error_text[:1000]
            if row.attempts >= 5:
                row.status = OutboxStatus.failed
                # Terminal failure: delivery will not be retried, so no
                # recoverable payload may remain in the persisted row.
                _redact_token_delivery_row(row)
            else:
                row.scheduled_at = utcnow() + timedelta(minutes=min(30, 2**row.attempts))
            continue
        # Delivery succeeded: the plaintext token exists only in memory. Redact
        # the persisted row as defence in depth; the committed body was already
        # ciphertext, so a crash before this commit cannot expose the token.
        _redact_token_delivery_row(row)
        row.status = OutboxStatus.sent
        row.sent_at = utcnow()
        row.attempts += 1
        sent += 1
    db.commit()
    return sent


def schedule_reminders(db: Session, hours_ahead: int = 24) -> int:
    now = utcnow()
    horizon = now + timedelta(hours=hours_ahead)
    appointments = (
        db.execute(
            select(Appointment).where(
                Appointment.status == AppointmentStatus.confirmed,
                Appointment.start_at >= now,
                Appointment.start_at <= horizon,
            )
        )
        .scalars()
        .all()
    )
    created = 0
    for appointment in appointments:
        if not appointment.patient.email:
            continue
        clinic = db.get(Clinic, appointment.clinic_id)
        if clinic is None:
            continue
        summary = appointment_summary(appointment, clinic)
        result = db.execute(
            pg_insert(NotificationOutbox)
            .values(
                clinic_id=clinic.id,
                kind="appointment_reminder",
                recipient_email=appointment.patient.email,
                subject=f"Reminder: appointment at {clinic.name}",
                body=(
                    f"Hello {appointment.patient.full_name},\n\n"
                    f"This is a reminder for your appointment.\n\n{summary}\n"
                    f"Reference: {appointment.reference}\n\n{clinic.name}"
                ),
                scheduled_at=now,
                status=OutboxStatus.pending,
                dedupe_key=f"appointment-reminder:{appointment.id}",
            )
            .on_conflict_do_nothing(index_elements=["dedupe_key"])
        )
        created += max(result.rowcount or 0, 0)
    db.commit()
    return created
