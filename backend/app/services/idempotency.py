"""Tenant-scoped idempotency support for HTTP write endpoints.

This module is the reviewed replacement for the legacy
``app.core.idempotency`` decorator, which is not used by any route: that
decorator wraps synchronous callables, derives its scope from request data
rather than the verified RLS context, and decodes JSONB responses itself.

Concurrency contract
--------------------
A request reserves ``(scope, key)`` with ``INSERT ... ON CONFLICT DO NOTHING``.
The reservation, the business write, the audit row and the cached response are
committed in the same transaction. Consequences:

* Two concurrent requests with the same key cannot both create the business
  row: the loser blocks on the unique constraint until the winner commits, then
  observes the winner's cached response (replay) or receives ``409``.
* A reservation can never be left "in progress" by an application failure,
  because the transaction rollback removes it as well.
* A caller that observes an existing row without a cached response can only be
  racing a transaction that has not committed yet. It receives ``409
  IDEMPOTENCY_IN_PROGRESS`` and may retry.

Scope and key format
--------------------
The ``idempotency_scope`` RLS policy accepts only ``user:``, ``clinic:`` and
``global`` prefixes. Patient creation uses ``user:<user-id>`` (41 characters)
so records are isolated per authenticated user, and a namespaced key of
``patient:<clinic-id>:<sha256(caller-key)>`` (109 characters). Both fit the
existing ``String(80)``/``String(120)`` columns. No policy, role, grant, or
schema change is required.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ValidationError
from app.core.security import utcnow
from app.models.platform import IdempotencyKey
from app.schemas.catalog import PatientCreate, PatientOut
from app.services.patients import normalize_phone

MAX_KEY_LENGTH = 120
IDEMPOTENCY_TTL = timedelta(days=1)


def normalise_idempotency_key(raw: str | None) -> str | None:
    """Validate and normalise an ``Idempotency-Key`` header value.

    Returns ``None`` when the header is absent so callers keep the existing
    non-idempotent behaviour. Blank, over-long and control-character values are
    rejected with the project's ``422 VALIDATION_ERROR`` shape.
    """
    if raw is None:
        return None
    key = raw.strip()
    if not key:
        raise ValidationError(
            "Idempotency-Key must not be empty.",
            {"field": "Idempotency-Key"},
        )
    if len(key) > MAX_KEY_LENGTH:
        raise ValidationError(
            f"Idempotency-Key must be at most {MAX_KEY_LENGTH} characters.",
            {"field": "Idempotency-Key", "max_length": MAX_KEY_LENGTH},
        )
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in key):
        raise ValidationError(
            "Idempotency-Key contains invalid characters.",
            {"field": "Idempotency-Key"},
        )
    return key


def user_scope(user_id: uuid.UUID) -> str:
    """Return the RLS-compatible scope for a user-owned idempotency record."""
    return f"user:{user_id}"


def patient_key(clinic_id: uuid.UUID, caller_key: str) -> str:
    """Return the stored key for a patient creation request.

    The clinic id is part of the hashed key so the same caller key cannot
    address another clinic's cached response, even for a user who belongs to
    both clinics.
    """
    digest = hashlib.sha256(caller_key.encode("utf-8")).hexdigest()
    return f"patient:{clinic_id}:{digest}"


def patient_request_hash(payload: PatientCreate) -> str:
    """Fingerprint the patient fields that determine the created record.

    Values are normalised the same way ``create_patient`` persists them, so a
    retry with cosmetically different whitespace/case still replays instead of
    creating a duplicate.
    """
    canonical = {
        "full_name": payload.full_name.strip(),
        "phone": normalize_phone(payload.phone),
        "email": str(payload.email).strip().lower() if payload.email else None,
        "date_of_birth": payload.date_of_birth.isoformat() if payload.date_of_birth else None,
        "gender": payload.gender,
        "address": payload.address.strip() if payload.address else None,
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Reservation:
    """Outcome of attempting to reserve a ``(scope, key)`` slot."""

    acquired: bool
    record: IdempotencyKey | None = None


def reserve_idempotency(
    db: Session,
    *,
    scope: str,
    key: str,
    request_hash: str,
    ttl: timedelta = IDEMPOTENCY_TTL,
) -> Reservation:
    """Reserve ``(scope, key)`` or return the existing record.

    Expired rows are removed first so a long-lived key slot can be reused. The
    delete only sees rows this user's RLS context is allowed to see.
    """
    now = utcnow()
    db.execute(
        delete(IdempotencyKey).where(
            IdempotencyKey.scope == scope,
            IdempotencyKey.key == key,
            IdempotencyKey.expires_at <= now,
        )
    )
    statement = (
        insert(IdempotencyKey)
        # ``response_json``/``status_code`` are deliberately omitted so the
        # database stores SQL NULL. Assigning Python ``None`` to a JSONB column
        # would store the JSON value ``null`` and make ``IS NULL`` false.
        .values(
            id=uuid.uuid4(),
            scope=scope,
            key=key,
            request_hash=request_hash,
            expires_at=now + ttl,
        )
        .on_conflict_do_nothing(index_elements=["scope", "key"])
        .returning(IdempotencyKey.id)
    )
    inserted = db.execute(statement).scalar_one_or_none()
    if inserted is not None:
        return Reservation(acquired=True)

    record = db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.scope == scope,
            IdempotencyKey.key == key,
        )
    ).scalar_one_or_none()
    if record is None:
        # A conflicting row exists but is not visible under the current RLS
        # context. Fail closed instead of risking a duplicate business write.
        raise ConflictError(
            "IDEMPOTENCY_CONFLICT",
            "This Idempotency-Key cannot be reused right now. Retry shortly.",
        )
    return Reservation(acquired=False, record=record)


def complete_idempotency(
    db: Session,
    *,
    scope: str,
    key: str,
    status_code: int,
    response_json: dict,
) -> None:
    """Attach the committed response to the reservation owned by this request."""
    result = db.execute(
        update(IdempotencyKey)
        .where(
            IdempotencyKey.scope == scope,
            IdempotencyKey.key == key,
            IdempotencyKey.response_json.is_(None),
        )
        .values(status_code=status_code, response_json=response_json)
    )
    if result.rowcount != 1:
        # Rolling back here also discards the business write, so a lost
        # reservation can never produce an uncached duplicate.
        raise RuntimeError("Idempotency reservation was not owned by this request")


def replay_patient(
    record: IdempotencyKey,
    *,
    clinic_id: uuid.UUID,
    request_hash: str,
) -> PatientOut:
    """Return the cached patient response for a matching retry.

    Raises ``409 IDEMPOTENCY_MISMATCH`` when the key was used with a different
    payload, and ``409 IDEMPOTENCY_IN_PROGRESS`` when the winning request has
    not committed its response yet.
    """
    if record.request_hash != request_hash:
        raise ConflictError(
            "IDEMPOTENCY_MISMATCH",
            "This Idempotency-Key was already used with a different patient request.",
        )
    cached = record.response_json or {}
    if cached.get("clinic_id") != str(clinic_id):
        raise ConflictError(
            "IDEMPOTENCY_MISMATCH",
            "This Idempotency-Key is not valid for this clinic.",
        )
    patient = cached.get("patient")
    if not isinstance(patient, dict) or not patient:
        raise ConflictError(
            "IDEMPOTENCY_IN_PROGRESS",
            "A request with this Idempotency-Key is still in progress. Retry shortly.",
        )
    return PatientOut.model_validate(patient)
