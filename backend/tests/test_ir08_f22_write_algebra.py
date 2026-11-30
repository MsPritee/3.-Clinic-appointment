"""IR-08 focused tests: F22 write algebra and SECURITY DEFINER grant remediation.

Scope (IR-08 / D-05, design §7.6-§7.9, §14.4-§14.5):

* the F22 booking idempotency hash covers stable request fields only;
* the booking idempotency path takes a transaction-scoped advisory lock;
* idempotency insertion uses ``ON CONFLICT DO NOTHING`` with a single retry;
* the outbox enqueue failure is swallowed inside a savepoint (booking commits);
* the definer write grant set for the F22 booking writes exists.

These tests are static/unit level and do not need the disposable PostgreSQL
fixture, so they can run while that cluster is unavailable (pytest still triggers
the autouse session fixture in this repo). The file can also be executed directly:
``python tests/test_ir08_f22_write_algebra.py``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.services.booking import _booking_request_hash

BACKEND_DIR = Path(__file__).resolve().parents[1]
BOOKING_SOURCE = BACKEND_DIR / "app" / "services" / "booking.py"
MIGRATION_SOURCE = (
    BACKEND_DIR / "alembic" / "versions" / "d9c2e4b17f60_stage4a_privileged_functions.py"
)
NOTIFICATIONS_SOURCE = BACKEND_DIR / "app" / "services" / "notifications.py"


_CLINIC_ID = UUID("11111111-1111-1111-1111-111111111111")
_DOCTOR_ID = UUID("22222222-2222-2222-2222-222222222222")
_SERVICE_ID = UUID("33333333-3333-3333-3333-333333333333")
_START_AT = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)


def _hash_for(start_at: datetime = _START_AT, name: str = "Patient One") -> str:
    return _booking_request_hash(
        _CLINIC_ID,
        _DOCTOR_ID,
        _SERVICE_ID,
        start_at,
        name,
        "+15550001111",
        "patient@example.com",
    )


def test_booking_request_hash_is_stable_for_stable_fields() -> None:
    # The same stable booking fields always produce the same hash.
    assert _hash_for() == _hash_for()
    # A different start time changes the hash.
    assert _hash_for(start_at=_START_AT.replace(hour=10)) != _hash_for()
    # A different patient field changes the hash.
    assert _hash_for(name="Patient Two") != _hash_for()


def test_booking_idempotency_hash_uses_stable_fields_not_patient_identity() -> None:
    source = (BACKEND_DIR / "app" / "services" / "booking.py").read_text(encoding="utf-8")
    assert "request_hash = _booking_request_hash(" in source
    hash_body = source.split("def _booking_request_hash", 1)[1].split("\ndef ", 1)[0]
    assert "patient.id" not in hash_body


def test_booking_acquires_transaction_scoped_advisory_lock() -> None:
    source = BOOKING_SOURCE.read_text(encoding="utf-8")
    assert "pg_advisory_xact_lock" in source
    assert "hashtextextended" in source
    assert "def _acquire_booking_lock" in source


def test_booking_idempotency_uses_on_conflict_do_nothing() -> None:
    source = BOOKING_SOURCE.read_text(encoding="utf-8")
    assert "on_conflict_do_nothing" in source
    assert "def _store_idempotency" in source


def test_outbox_enqueue_failure_is_swallowed_in_savepoint() -> None:
    source = NOTIFICATIONS_SOURCE.read_text(encoding="utf-8")
    assert "begin_nested" in source
    assert "on_conflict_do_nothing" in source
    assert "except Exception" in source


def test_migration_grants_definer_f22_booking_write_set() -> None:
    source = MIGRATION_SOURCE.read_text(encoding="utf-8")
    # F22 write set: patients (SELECT+INSERT), appointments (SELECT+INSERT),
    # appointment_status_history (INSERT); all column-scoped and definer-only.
    assert (
        "GRANT SELECT (id, clinic_id, patient_number, full_name, phone, email, is_active, "
        in source
    )
    assert "INSERT (id, clinic_id, patient_number, full_name, phone, email, is_active, " in source
    assert (
        "GRANT SELECT (clinic_id, doctor_id, occupied_start_at, occupied_end_at, status, source) "
        in source
    )
    assert (
        "GRANT INSERT (id, clinic_id, branch_id, patient_id, doctor_id, service_id, reference, "
        in source
    )
    assert (
        "GRANT INSERT (id, clinic_id, appointment_id, from_status, to_status, actor_user_id, "
        in source
    )
    assert "ON appointment_status_history TO {DEFINER};" in source
    # The migration downgrade revokes the definer write set again, keeping it reversible.
    assert "REVOKE ALL ON appointments FROM clinicflow_definer;" in source
    assert "REVOKE ALL ON patients FROM clinicflow_definer;" in source


if __name__ == "__main__":  # pragma: no cover - direct, DB-free execution
    failures: list[str] = []
    for name, candidate in sorted(globals().items()):
        if name.startswith("test_") and callable(candidate):
            try:
                candidate()
            except Exception as exc:  # noqa: BLE001 - report every failure
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    if failures:
        raise SystemExit(f"{len(failures)} IR-08 test(s) failed")
    print("All IR-08 tests passed")
