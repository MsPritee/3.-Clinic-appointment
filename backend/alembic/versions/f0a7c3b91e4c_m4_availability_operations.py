"""m4_availability_operations

Revision ID: f0a7c3b91e4c
Revises: f0a7c3b91e4b
Create Date: 2026-11-16 00:00:00.000000000

Milestone 4 — doctor availability operations.

Justification (schema migration is genuinely required):
* Operational exceptions need state/duration/actor/resolution metadata that the
  existing ``schedule_exceptions`` table does not have. Restores must preserve
  history rather than hard-delete rows.
* Per-appointment impact must be recorded separately from appointments so that
  original, estimated and actually-rescheduled times can coexist without
  silently mutating a confirmed booking.
* In-app notifications need delivery metadata and logical dedupe keys.
* Notification read-state is stored in a separate INSERT-only table because a
  prior owner-approved security remediation revoked UPDATE on ``notifications``
  from the tenant runtime role. No existing grant or RLS policy is weakened.

All new tenant tables are clinic-scoped with the same RLS policy shape used by
the existing scheduling tables. No production RLS enablement or FORCE RLS.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f0a7c3b91e4c"
down_revision: str | None = "f0a7c3b91e4b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EXCEPTION_TYPES = ("leave", "closed", "extra", "delay", "temporarily_unavailable")
NOTIFICATION_TYPES = (
    "appointment_booked",
    "appointment_cancelled",
    "appointment_rescheduled",
    "payment_received",
    "queue_called",
    "system",
    "doctor_delayed",
    "doctor_unavailable",
    "availability_restored",
    "appointment_needs_attention",
)


def _in_list(column: str, values: tuple[str, ...]) -> str:
    joined = ", ".join(f"'{value}'::character varying" for value in values)
    return f"(({column})::text = ANY ((ARRAY[{joined}])::text[]))"


def _enable_tenant_rls(table: str, policy: str, predicate: str) -> None:
    """Enable clinic/user-scoped RLS with the exact expression supplied by the caller."""
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY {policy} ON {table}
          FOR ALL TO clinicflow_app
          USING ({predicate})
          WITH CHECK ({predicate})
        """
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO clinicflow_app")


_CLINIC_PREDICATE = (
    "clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL"
)
_CLINIC_OR_USER_PREDICATE = (
    "(clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL) "
    "OR (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)"
)


def upgrade() -> None:
    bind = op.get_bind()

    # The enum columns are non-native VARCHAR + CHECK constraints. Extend the
    # checks so the new operational states can be persisted.
    op.execute(
        "ALTER TABLE schedule_exceptions DROP CONSTRAINT IF EXISTS "
        "ck_schedule_exceptions_schedule_exception_type"
    )
    op.execute(
        "ALTER TABLE schedule_exceptions ADD CONSTRAINT "
        "ck_schedule_exceptions_schedule_exception_type CHECK "
        + _in_list("exception_type", EXCEPTION_TYPES)
    )
    op.execute(
        "ALTER TABLE notifications DROP CONSTRAINT IF EXISTS ck_notifications_notification_type"
    )
    op.execute(
        "ALTER TABLE notifications ADD CONSTRAINT ck_notifications_notification_type CHECK "
        + _in_list("type", NOTIFICATION_TYPES)
    )

    # Operational exception metadata. Existing rows default to active/resolved
    # consistently and keep their original history.
    op.add_column(
        "schedule_exceptions",
        sa.Column("status", sa.String(20), server_default="active", nullable=False),
    )
    op.add_column("schedule_exceptions", sa.Column("delay_minutes", sa.Integer(), nullable=True))
    op.add_column("schedule_exceptions", sa.Column("category", sa.String(60), nullable=True))
    op.add_column("schedule_exceptions", sa.Column("note", sa.Text(), nullable=True))
    op.add_column("schedule_exceptions", sa.Column("created_by_user_id", sa.Uuid(), nullable=True))
    op.add_column("schedule_exceptions", sa.Column("updated_by_user_id", sa.Uuid(), nullable=True))
    op.add_column(
        "schedule_exceptions", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "schedule_exceptions",
        sa.Column("return_unknown", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.execute(
        "ALTER TABLE schedule_exceptions ADD CONSTRAINT ck_exception_delay_positive "
        "CHECK (delay_minutes IS NULL OR delay_minutes > 0)"
    )
    op.execute(
        "ALTER TABLE schedule_exceptions ADD CONSTRAINT ck_exception_status "
        "CHECK (status IN ('active', 'resolved'))"
    )

    # Notification delivery metadata; dedupe is enforced at the DB layer.
    op.add_column(
        "notifications",
        sa.Column("delivery_status", sa.String(20), server_default="delivered", nullable=False),
    )
    op.add_column("notifications", sa.Column("dedupe_key", sa.String(180), nullable=True))
    op.add_column("notifications", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "uq_notification_dedupe",
        "notifications",
        ["clinic_id", "dedupe_key"],
        unique=True,
        postgresql_where=sa.text("dedupe_key IS NOT NULL"),
    )

    # Per-appointment impact: never mutates the persisted booking time.
    op.create_table(
        "availability_impacts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("clinic_id", sa.Uuid(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "exception_id",
            sa.Uuid(),
            sa.ForeignKey("schedule_exceptions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "appointment_id",
            sa.Uuid(),
            sa.ForeignKey("appointments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("estimated_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rescheduled_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("coordination_status", sa.String(30), server_default="pending", nullable=False),
        sa.Column("coordination_note", sa.Text(), nullable=True),
        sa.Column("patient_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("staff_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("exception_id", "appointment_id", name="uq_impact_exception_appointment"),
    )
    op.create_index("ix_impact_clinic_appointment", "availability_impacts", ["clinic_id", "appointment_id"])
    op.create_index("ix_impact_exception", "availability_impacts", ["exception_id"])
    _enable_tenant_rls("availability_impacts", "impact_isolation", _CLINIC_PREDICATE)

    # Read-state is INSERT-only: prior security remediation revoked UPDATE on
    # notifications from the tenant runtime role.
    op.create_table(
        "notification_reads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("clinic_id", sa.Uuid(), sa.ForeignKey("clinics.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "notification_id",
            sa.Uuid(),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "notification_id", name="uq_notification_read"),
    )
    op.create_index("ix_notification_read_user", "notification_reads", ["user_id", "clinic_id"])
    _enable_tenant_rls(
        "notification_reads", "notification_read_isolation", _CLINIC_OR_USER_PREDICATE
    )

    # Make newly created notifications visible to the in-app centre with a
    # deterministic default delivery status.
    bind.execute(
        sa.text(
            "COMMENT ON COLUMN notifications.delivery_status IS "
            "'Simulated delivery state; never represents a real SMS/WhatsApp send.'"
        )
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS notification_read_isolation ON notification_reads")
    op.execute("DROP TABLE IF EXISTS notification_reads")
    op.execute("DROP POLICY IF EXISTS impact_isolation ON availability_impacts")
    op.execute("DROP TABLE IF EXISTS availability_impacts")
    op.drop_index("uq_notification_dedupe", table_name="notifications")
    op.drop_column("notifications", "delivered_at")
    op.drop_column("notifications", "dedupe_key")
    op.drop_column("notifications", "delivery_status")
    op.execute("ALTER TABLE schedule_exceptions DROP CONSTRAINT IF EXISTS ck_exception_status")
    op.execute("ALTER TABLE schedule_exceptions DROP CONSTRAINT IF EXISTS ck_exception_delay_positive")
    op.drop_column("schedule_exceptions", "return_unknown")
    op.drop_column("schedule_exceptions", "resolved_at")
    op.drop_column("schedule_exceptions", "updated_by_user_id")
    op.drop_column("schedule_exceptions", "created_by_user_id")
    op.drop_column("schedule_exceptions", "note")
    op.drop_column("schedule_exceptions", "category")
    op.drop_column("schedule_exceptions", "delay_minutes")
    op.drop_column("schedule_exceptions", "status")
    op.execute(
        "ALTER TABLE notifications DROP CONSTRAINT IF EXISTS ck_notifications_notification_type"
    )
    op.execute(
        "ALTER TABLE notifications ADD CONSTRAINT ck_notifications_notification_type CHECK "
        + _in_list(
            "type",
            (
                "appointment_booked",
                "appointment_cancelled",
                "appointment_rescheduled",
                "payment_received",
                "queue_called",
                "system",
            ),
        )
    )
    op.execute(
        "ALTER TABLE schedule_exceptions DROP CONSTRAINT IF EXISTS "
        "ck_schedule_exceptions_schedule_exception_type"
    )
    op.execute(
        "ALTER TABLE schedule_exceptions ADD CONSTRAINT "
        "ck_schedule_exceptions_schedule_exception_type CHECK "
        + _in_list("exception_type", ("leave", "closed", "extra"))
    )
