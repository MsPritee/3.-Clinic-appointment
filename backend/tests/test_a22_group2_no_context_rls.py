"""A2.2 Group 2 Batch 0 — 24-table no-context RLS enforcement matrix.

Proves a restricted runtime session with no trusted context and no clinic/user
GUC cannot read, insert, update or delete tenant rows at the current head.
These tests do NOT claim trusted-ledger enforcement (policies are still GUC
based) and do NOT depend on later Batch 1+ functions or policy cutover.

`admin_db` is used only for independent seeding/verification; the operation
under test always runs on the restricted `db` fixture.

The GUC positive controls at the end set caller-scoped clinic/user GUCs on that
same restricted role to show an authorized context can see and modify its own
tenant rows. They write no request-context ledger row and do NOT prove
trusted-ledger enforcement.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.session import (
    CLINIC_CONTEXT_GUC,
    TRUSTED_CONTEXT_KEY,
    TRUSTED_PIDS_KEY,
    USER_CONTEXT_GUC,
)

NO_DELETE = {"audit_logs", "clinics", "notification_outbox", "notifications"}
NO_INSERT = {"clinics"}
NO_UPDATE = {"audit_logs", "notifications"}
TABLES = [
    "appointment_status_history", "appointments", "audit_logs", "availability_impacts",
    "clinic_branches", "clinic_counters", "clinic_memberships", "clinic_settings",
    "clinics", "doctor_schedules", "doctor_services", "doctors", "idempotency_keys",
    "invoice_items", "invoices", "notification_outbox", "notification_reads",
    "notifications", "patients", "payments", "queue_entries", "refunds",
    "schedule_exceptions", "services",
]

# Exact identifiers of rows this module creates via admin_db. Only these rows are
# removed in teardown; shared baseline rows are never touched.
_TEST_OWNED_ROWS: list[tuple[str, uuid.UUID]] = []

# FK-safe teardown order: dependents before the rows they reference.
_CLEANUP_ORDER = (
    "availability_impacts",
    "refunds",
    "notification_reads",
    "notification_outbox",
    "idempotency_keys",
    "audit_logs",
    "schedule_exceptions",
    "services",
)


@pytest.fixture(autouse=True)
def _clean_runtime(db: Session):
    yield
    db.rollback()


def _sqlstate(exc: DBAPIError) -> str | None:
    orig = getattr(exc, "orig", None)
    return getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)


def _scalar(session: Session, sql: str, params: dict | None = None):
    return session.execute(text(sql), params or {}).scalar_one()


def _track(table: str, row_id: uuid.UUID) -> None:
    _TEST_OWNED_ROWS.append((table, row_id))


def _delete_test_rows(admin_db: Session) -> None:
    """Delete only rows tracked for this test, then prove none remain."""
    tables = [table for table, _ in _TEST_OWNED_ROWS]
    ordered = [table for table in _CLEANUP_ORDER if table in tables]
    ordered += [table for table in reversed(tables) if table not in ordered]
    for table in ordered:
        for owned_table, row_id in _TEST_OWNED_ROWS:
            if owned_table == table:
                admin_db.execute(
                    text(f"DELETE FROM {table} WHERE id = :i"), {"i": row_id}
                )
    admin_db.commit()
    for table, row_id in _TEST_OWNED_ROWS:
        remaining = int(
            _scalar(
                admin_db,
                f"SELECT count(*) FROM {table} WHERE id = :i",
                {"i": row_id},
            )
        )
        admin_db.rollback()
        assert remaining == 0, f"test-owned row left behind: {table}/{row_id}"


@pytest.fixture(autouse=True)
def _cleanup_test_rows(admin_db: Session):
    """Deterministic teardown, on success and on failure, for seeded rows only."""
    _TEST_OWNED_ROWS.clear()
    yield
    _delete_test_rows(admin_db)


def _pk_columns(admin_db: Session, table: str) -> list[str]:
    rows = admin_db.execute(
        text(
            "SELECT a.attname FROM pg_index i "
            "JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey) "
            "WHERE i.indrelid = CAST(:t AS regclass) AND i.indisprimary "
            "ORDER BY a.attname"
        ),
        {"t": f"public.{table}"},
    ).all()
    admin_db.rollback()
    return [r[0] for r in rows]


def _where(admin_db: Session, table: str) -> tuple[str, dict]:
    """Return WHERE clause + params identifying one existing row."""
    pk = _pk_columns(admin_db, table)
    cols = ", ".join(pk)
    row = admin_db.execute(
        text(f"SELECT {cols} FROM {table} ORDER BY {cols} LIMIT 1")
    ).mappings().first()
    admin_db.rollback()
    assert row is not None, f"no row in {table}"
    params = {c: row[c] for c in pk}
    where = " AND ".join(f"{c} = :{c}" for c in pk)
    return where, params


def _assert_clean_backend(db: Session, admin_db: Session, table: str) -> None:
    pid = int(_scalar(db, "SELECT pg_backend_pid()"))
    started = _scalar(db, "SELECT pg_postmaster_start_time()")
    assert _scalar(db, "SELECT current_setting('app.current_clinic_id', true)") in (None, "")
    assert _scalar(db, "SELECT current_setting('app.current_user_id', true)") in (None, "")
    assert TRUSTED_CONTEXT_KEY not in db.info
    assert TRUSTED_PIDS_KEY not in db.info
    rows = _scalar(
        admin_db,
        "SELECT count(*) FROM app_private.request_context "
        "WHERE backend_pid = :p AND backend_start = :s",
        {"p": pid, "s": started},
    )
    admin_db.rollback()
    assert int(rows) == 0, f"unexpected context on backend {pid} for {table}"


def _seed_empty(admin_db: Session, table: str) -> None:
    """Seed one isolated, tracked row for tables with no seed data."""
    marker = uuid.uuid4().hex[:16]
    row_id = uuid.uuid4()
    clinic = _scalar(admin_db, "SELECT id FROM clinics ORDER BY slug LIMIT 1")
    admin_db.rollback()
    if table == "audit_logs":
        admin_db.execute(
            text(
                "INSERT INTO audit_logs (id, clinic_id, action, resource_type, meta) "
                "VALUES (:i, :c, 'g2-probe', 'test', '{}'::jsonb)"
            ),
            {"i": row_id, "c": clinic},
        )
    elif table == "availability_impacts":
        if int(_scalar(admin_db, "SELECT count(*) FROM schedule_exceptions")) == 0:
            _seed_empty(admin_db, "schedule_exceptions")
        exception_id = _scalar(admin_db, "SELECT id FROM schedule_exceptions ORDER BY id LIMIT 1")
        appt = _scalar(admin_db, "SELECT id FROM appointments ORDER BY id LIMIT 1")
        admin_db.rollback()
        admin_db.execute(
            text(
                "INSERT INTO availability_impacts "
                "(id, clinic_id, exception_id, appointment_id, original_start_at, "
                "created_at, updated_at) VALUES (:i, :c, :e, :a, now(), now(), now())"
            ),
            {"i": row_id, "c": clinic, "e": exception_id, "a": appt},
        )
    elif table == "idempotency_keys":
        admin_db.execute(
            text(
                "INSERT INTO idempotency_keys "
                "(id, scope, key, request_hash, expires_at, created_at) "
                "VALUES (:i, :s, :k, :h, now() + interval '1 hour', now())"
            ),
            {
                "i": row_id,
                "s": f"clinic:{clinic}",
                "k": f"g2-{marker}",
                "h": "0" * 64,
            },
        )
    elif table == "notification_outbox":
        admin_db.execute(
            text(
                "INSERT INTO notification_outbox "
                "(id, clinic_id, kind, recipient_email, subject, body, dedupe_key, status, "
                "attempts) VALUES (:i, :c, 'g2-probe', 'probe@example.com', 'p', 'b', :d, "
                "'pending', 0)"
            ),
            {"i": row_id, "c": clinic, "d": f"g2-{marker}"},
        )
    elif table == "notification_reads":
        note = _scalar(admin_db, "SELECT id FROM notifications ORDER BY id LIMIT 1")
        user = _scalar(admin_db, "SELECT id FROM users ORDER BY email LIMIT 1")
        admin_db.rollback()
        admin_db.execute(
            text(
                "INSERT INTO notification_reads "
                "(id, user_id, clinic_id, notification_id) VALUES (:i, :u, :c, :n)"
            ),
            {"i": row_id, "u": user, "c": clinic, "n": note},
        )
    elif table == "refunds":
        pay = admin_db.execute(
            text("SELECT id, clinic_id FROM payments ORDER BY id LIMIT 1")
        ).mappings().first()
        admin_db.rollback()
        admin_db.execute(
            text(
                "INSERT INTO refunds (id, clinic_id, payment_id, amount_minor, status, "
                "refunded_at, created_at, updated_at) "
                "VALUES (:i, :c, :p, 1, 'completed', now(), now(), now())"
            ),
            {"i": row_id, "c": pay["clinic_id"], "p": pay["id"]},
        )
    elif table == "schedule_exceptions":
        doctor = _scalar(admin_db, "SELECT id FROM doctors ORDER BY id LIMIT 1")
        branch = _scalar(admin_db, "SELECT id FROM clinic_branches ORDER BY id LIMIT 1")
        admin_db.rollback()
        admin_db.execute(
            text(
                "INSERT INTO schedule_exceptions "
                "(id, clinic_id, doctor_id, branch_id, starts_at, ends_at, exception_type, "
                "status, created_at, updated_at) "
                "VALUES (:i, :c, :d, :b, now(), now()+interval '1 hour', 'leave', "
                "'active', now(), now())"
            ),
            {"i": row_id, "c": clinic, "d": doctor, "b": branch},
        )
    else:
        raise AssertionError(f"no seed strategy for empty table {table}")
    admin_db.commit()
    _track(table, row_id)


def _ensure_seed(admin_db: Session, table: str) -> None:
    count = int(_scalar(admin_db, f"SELECT count(*) FROM {table}"))
    admin_db.rollback()
    if count == 0:
        _seed_empty(admin_db, table)


def _row_values(admin_db: Session, table: str) -> dict:
    cols = [
        r[0]
        for r in admin_db.execute(
            text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema='public' AND table_name=:t ORDER BY ordinal_position"
            ),
            {"t": table},
        ).all()
    ]
    where, params = _where(admin_db, table)
    row = admin_db.execute(
        text(f"SELECT * FROM {table} WHERE {where}"), params
    ).mappings().first()
    admin_db.rollback()
    assert row is not None
    return {c: row[c] for c in cols if c != "id"}


def _active_clinic(admin_db: Session) -> uuid.UUID:
    value = _scalar(
        admin_db,
        "SELECT id FROM clinics WHERE status = 'active' ORDER BY slug LIMIT 1",
    )
    admin_db.rollback()
    return uuid.UUID(str(value))


def _active_user(admin_db: Session) -> uuid.UUID:
    value = _scalar(admin_db, "SELECT id FROM users ORDER BY email LIMIT 1")
    admin_db.rollback()
    return uuid.UUID(str(value))


def _set_context_gucs(
    db: Session, clinic_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    """Caller-scoped GUC setup only; no request-context ledger row is written."""
    db.execute(
        text("SELECT set_config(:n, :v, true)"),
        {"n": CLINIC_CONTEXT_GUC, "v": str(clinic_id)},
    )
    db.execute(
        text("SELECT set_config(:n, :v, true)"),
        {"n": USER_CONTEXT_GUC, "v": str(user_id)},
    )
    assert str(_scalar(db, "SELECT app.current_clinic_id()")) == str(clinic_id)
    assert str(_scalar(db, "SELECT app.current_user_id()")) == str(user_id)


def _seed_owned_service(admin_db: Session, clinic_id: uuid.UUID) -> uuid.UUID:
    row_id = uuid.uuid4()
    admin_db.execute(
        text(
            "INSERT INTO services "
            "(id, clinic_id, name, description, duration_minutes, price_minor, "
            "currency, is_active, created_at, updated_at) "
            "VALUES (:i, :c, :n, :d, 30, 0, 'INR', true, now(), now())"
        ),
        {
            "i": row_id,
            "c": clinic_id,
            "n": f"g2-batch0-positive-{row_id.hex[:12]}",
            "d": "initial",
        },
    )
    admin_db.commit()
    _track("services", row_id)
    return row_id


@pytest.mark.parametrize("table", TABLES)
def test_no_context_select_denied(db: Session, admin_db: Session, table: str) -> None:
    _assert_clean_backend(db, admin_db, table)
    _ensure_seed(admin_db, table)
    visible = int(_scalar(db, f"SELECT count(*) FROM {table}"))
    admin_count = int(_scalar(admin_db, f"SELECT count(*) FROM {table}"))
    admin_db.rollback()
    assert visible == 0, f"{table}: no-context SELECT leaked rows"
    assert admin_count > 0, f"{table}: seed row not visible to admin_db"


@pytest.mark.parametrize("table", TABLES)
def test_no_context_update_denied(db: Session, admin_db: Session, table: str) -> None:
    _assert_clean_backend(db, admin_db, table)
    _ensure_seed(admin_db, table)
    where, target = _where(admin_db, table)
    noop_col = "id" if "id" in _pk_columns(admin_db, table) else _pk_columns(admin_db, table)[0]
    if table in NO_UPDATE:
        with pytest.raises(DBAPIError) as exc:
            db.execute(
                text(f"UPDATE {table} SET {noop_col} = {noop_col} WHERE {where}"), target
            )
        assert _sqlstate(exc.value) == "42501"
        assert "permission denied" in str(exc.value).lower()
        return
    result = db.execute(
        text(f"UPDATE {table} SET {noop_col} = {noop_col} WHERE {where}"), target
    )
    assert result.rowcount == 0
    still = int(_scalar(admin_db, f"SELECT count(*) FROM {table} WHERE {where}", target))
    admin_db.rollback()
    assert still >= 1


@pytest.mark.parametrize("table", TABLES)
def test_no_context_delete_denied(db: Session, admin_db: Session, table: str) -> None:
    _assert_clean_backend(db, admin_db, table)
    _ensure_seed(admin_db, table)
    where, target = _where(admin_db, table)
    if table in NO_DELETE:
        with pytest.raises(DBAPIError) as exc:
            db.execute(text(f"DELETE FROM {table} WHERE {where}"), target)
        assert _sqlstate(exc.value) == "42501"
        assert "permission denied" in str(exc.value).lower()
        return
    result = db.execute(text(f"DELETE FROM {table} WHERE {where}"), target)
    assert result.rowcount == 0
    still = int(_scalar(admin_db, f"SELECT count(*) FROM {table} WHERE {where}", target))
    admin_db.rollback()
    assert still >= 1


@pytest.mark.parametrize("table", TABLES)
def test_no_context_insert_denied(db: Session, admin_db: Session, table: str) -> None:
    _assert_clean_backend(db, admin_db, table)
    _ensure_seed(admin_db, table)
    before = int(_scalar(admin_db, f"SELECT count(*) FROM {table}"))
    admin_db.rollback()
    if table in NO_INSERT:
        with pytest.raises(DBAPIError) as exc:
            db.execute(text(f"INSERT INTO {table} DEFAULT VALUES"))
        assert _sqlstate(exc.value) == "42501"
        assert "permission denied" in str(exc.value).lower()
        return
    values = _row_values(admin_db, table)
    params = dict(values)
    if "id" in _pk_columns(admin_db, table):
        params["id"] = uuid.uuid4()
        names = ["id"] + list(values)
    else:
        names = list(values)
    placeholders = [f":{c}" for c in names]
    if table == "audit_logs":
        placeholders[names.index("meta")] = "'{}'::jsonb"
        params.pop("meta", None)
    stmt = f"INSERT INTO {table} ({', '.join(names)}) VALUES ({', '.join(placeholders)})"
    with pytest.raises(DBAPIError) as exc:
        db.execute(text(stmt), params)
    assert _sqlstate(exc.value) == "42501", str(exc.value)
    assert "row-level security" in str(exc.value).lower()
    after = int(_scalar(admin_db, f"SELECT count(*) FROM {table}"))
    admin_db.rollback()
    assert after == before, f"{table}: INSERT changed row count"


# --- GUC positive controls -------------------------------------------------
# These use caller-scoped GUCs on the restricted runtime role only. They do not
# establish a request-context ledger row and do not prove trusted-ledger
# enforcement; they only prove the GUC-based policies behave as documented.


def test_positive_control_guc_context_sees_and_updates_own_row(
    db: Session, admin_db: Session
) -> None:
    clinic_id = _active_clinic(admin_db)
    user_id = _active_user(admin_db)
    row_id = _seed_owned_service(admin_db, clinic_id)
    try:
        assert int(
            _scalar(
                admin_db, "SELECT count(*) FROM services WHERE id = :i", {"i": row_id}
            )
        ) == 1
        admin_db.rollback()

        _set_context_gucs(db, clinic_id, user_id)
        assert (
            db.execute(
                text("SELECT description FROM services WHERE id = :i"), {"i": row_id}
            ).scalar_one()
            == "initial"
        )

        new_value = f"authorized-{row_id.hex[:8]}"
        updated = db.execute(
            text("UPDATE services SET description = :d WHERE id = :i"),
            {"d": new_value, "i": row_id},
        )
        assert updated.rowcount == 1
        db.commit()

        assert (
            _scalar(
                admin_db,
                "SELECT description FROM services WHERE id = :i",
                {"i": row_id},
            )
            == new_value
        )
        admin_db.rollback()
    finally:
        db.rollback()


def test_positive_control_authorized_insert_with_matching_clinic(
    db: Session, admin_db: Session
) -> None:
    clinic_id = _active_clinic(admin_db)
    user_id = _active_user(admin_db)
    row_id = uuid.uuid4()
    _track("services", row_id)  # tracked before the write so teardown always removes it
    name = f"g2-batch0-insert-{row_id.hex[:12]}"
    try:
        before = int(_scalar(admin_db, "SELECT count(*) FROM services"))
        admin_db.rollback()

        _set_context_gucs(db, clinic_id, user_id)
        inserted = db.execute(
            text(
                "INSERT INTO services "
                "(id, clinic_id, name, duration_minutes, price_minor, currency, "
                "is_active, created_at, updated_at) "
                "VALUES (:i, :c, :n, 30, 0, 'INR', true, now(), now())"
            ),
            {"i": row_id, "c": clinic_id, "n": name},
        )
        assert inserted.rowcount == 1
        db.commit()

        assert int(
            _scalar(
                admin_db, "SELECT count(*) FROM services WHERE id = :i", {"i": row_id}
            )
        ) == 1
        after = int(_scalar(admin_db, "SELECT count(*) FROM services"))
        admin_db.rollback()
        assert after == before + 1
    finally:
        db.rollback()
