"""enable_rls_policies

Revision ID: ec102d445fbc
Revises: a6fc060e752a
Create Date: 2026-10-25 14:30:00.000000

# ruff: noqa: E501  # SQL statements may exceed line length
"""

import os
import re
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "ec102d445fbc"
down_revision: str | None = "a6fc060e752a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _validate_role_name(role_name: str) -> str:
    """
    Validate PostgreSQL role name for safe use in SQL.

    PostgreSQL role names must:
    - Start with a letter or underscore
    - Contain only letters, digits, and underscores
    - Be at most 63 characters

    Returns the validated role name.
    Raises ValueError if invalid.
    """
    if not role_name:
        raise ValueError("Role name cannot be empty")

    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]{0,62}$", role_name):
        raise ValueError(
            f"Invalid role name '{role_name}'. "
            "Role names must start with a letter or underscore and "
            "contain only letters, digits, and underscores."
        )

    return role_name


def upgrade() -> None:
    # Step 1: Create the restricted application role
    # This requires CREATEROLE privilege. If insufficient, the migration will fail
    # with a clear error message, which is the correct behavior.
    try:
        op.execute("""
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinicflow_app') THEN
                    CREATE ROLE clinicflow_app WITH NOLOGIN;
                END IF;
            END $$;
        """)
    except sa.exc.ProgrammingError as e:
        if "already exists" in str(e).lower():
            # Role already exists, continue
            pass
        else:
            raise Exception(
                f"Failed to create clinicflow_app role: {e}. "
                "The database user must have CREATEROLE privilege."
            ) from e

    # Step 2: Grant the application role to the runtime database user
    # Use environment variable DATABASE_RUNTIME_ROLE if set, otherwise extract from DATABASE_URL
    # or default to 'clinicflow' for development
    runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE", "clinicflow")

    # Extract role from DATABASE_URL if not explicitly set
    if runtime_role == "clinicflow" and "DATABASE_URL" in os.environ:
        db_url = os.environ["DATABASE_URL"]
        # Extract username from postgresql://user:pass@host:port/db
        if "@" in db_url:
            # postgresql://user:pass@host:port/db
            user_part = db_url.split("://")[1].split("@")[0]
            runtime_role = user_part.split(":")[0]

    # Validate role name before using in SQL
    runtime_role = _validate_role_name(runtime_role)

    # Use quote_ident for safe identifier quoting
    op.execute(f'GRANT clinicflow_app TO "{runtime_role}";')

    # Step 3: Grant necessary permissions to the application role
    op.execute("""
        GRANT USAGE ON SCHEMA public TO clinicflow_app;
        GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public
            TO clinicflow_app;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public
            TO clinicflow_app;
        GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO clinicflow_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO clinicflow_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT USAGE, SELECT ON SEQUENCES TO clinicflow_app;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public
            GRANT EXECUTE ON FUNCTIONS TO clinicflow_app;
    """)

    # Step 4: Verify all expected tables exist
    # Fail with clear error if schema is mismatched
    tenant_tables = [
        "clinics",
        "clinic_branches",
        "clinic_counters",
        "clinic_memberships",
        "clinic_settings",
        "doctors",
        "patients",
        "services",
        "doctor_schedules",
        "doctor_services",
        "schedule_exceptions",
        "appointments",
        "appointment_status_history",
        "invoices",
        "invoice_items",
        "payments",
        "refunds",
        "queue_entries",
        "notification_outbox",
        "notifications",
        "users",
        "auth_sessions",
        "auth_tokens",
        "audit_logs",
        "platform_admins",
        "idempotency_keys",
    ]

    # Check that all tables exist
    conn = op.get_bind()
    for table in tenant_tables:
        result = conn.execute(
            sa.text(
                """
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = :table_name
                """
            ),
            {"table_name": table},
        ).scalar_one_or_none()

        if result is None:
            raise Exception(
                f"Required table '{table}' not found in schema. "
                "Migration cannot proceed. Check that the schema is up to date."
            )

    # Step 5: Enable RLS on all tenant tables
    for table in tenant_tables:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")

    # Step 6: Create RLS policies for each tenant table
    # WITH CHECK clauses ensure inserts/updates also respect tenant context

    # Clinics: Users can only see clinics they are members of
    # Simplified to avoid recursive dependencies
    op.execute("""
        CREATE POLICY clinic_isolation ON clinics
            FOR SELECT
            TO clinicflow_app
            USING (
                id IN (
                    SELECT clinic_id FROM clinic_memberships
                    WHERE user_id = app.current_user_id()
                    AND status = 'active'
                )
            );
    """)

    # Clinic branches: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY branch_isolation ON clinic_branches
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Clinic counters: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY counter_isolation ON clinic_counters
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Clinic memberships: Users can see their own memberships or clinic context
    op.execute("""
        CREATE POLICY membership_isolation ON clinic_memberships
            FOR ALL
            TO clinicflow_app
            USING (
                user_id = app.current_user_id()
                OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
            )
            WITH CHECK (
                user_id = app.current_user_id()
                OR clinic_id = app.current_clinic_id()
            );
    """)

    # Clinic settings: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY settings_isolation ON clinic_settings
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Doctors: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY doctor_isolation ON doctors
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Patients: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY patient_isolation ON patients
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Services: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY service_isolation ON services
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Doctor schedules: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY schedule_isolation ON doctor_schedules
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Doctor services: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY doctor_service_isolation ON doctor_services
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Schedule exceptions: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY exception_isolation ON schedule_exceptions
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Appointments: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY appointment_isolation ON appointments
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Appointment status history: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY history_isolation ON appointment_status_history
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Invoices: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY invoice_isolation ON invoices
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Invoice items: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY invoice_item_isolation ON invoice_items
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Payments: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY payment_isolation ON payments
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Refunds: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY refund_isolation ON refunds
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Queue entries: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY queue_isolation ON queue_entries
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Notification outbox: Isolated by clinic (fail-closed on NULL)
    op.execute("""
        CREATE POLICY outbox_isolation ON notification_outbox
            FOR ALL
            TO clinicflow_app
            USING (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                AND app.current_clinic_id() IS NOT NULL
            );
    """)

    # Notifications: Users can see their own or clinic context
    op.execute("""
        CREATE POLICY notification_isolation ON notifications
            FOR ALL
            TO clinicflow_app
            USING (
                user_id = app.current_user_id()
                OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
            )
            WITH CHECK (
                user_id = app.current_user_id()
                OR clinic_id = app.current_clinic_id()
            );
    """)

    # Users table: Users can only see their own records (not unrestricted)
    # Removed unrestricted users_select_all for security
    op.execute("""
        CREATE POLICY users_read_self ON users
            FOR SELECT
            TO clinicflow_app
            USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
    """)

    op.execute("""
        CREATE POLICY users_update_self ON users
            FOR UPDATE
            TO clinicflow_app
            USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (id = app.current_user_id());
    """)

    # Auth sessions: Users can only see their own (fail-closed on NULL)
    op.execute("""
        CREATE POLICY session_isolation ON auth_sessions
            FOR ALL
            TO clinicflow_app
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
    """)

    # Auth tokens: Users can only see their own (fail-closed on NULL)
    op.execute("""
        CREATE POLICY token_isolation ON auth_tokens
            FOR ALL
            TO clinicflow_app
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
    """)

    # Audit logs: Isolated by clinic or platform admin (fail-closed on NULL)
    op.execute("""
        CREATE POLICY audit_isolation ON audit_logs
            FOR ALL
            TO clinicflow_app
            USING (
                (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
                OR (
                    actor_user_id = app.current_user_id()
                    AND app.current_user_id() IS NOT NULL
                    AND EXISTS (
                        SELECT 1 FROM platform_admins pa
                        WHERE pa.user_id = app.current_user_id()
                    )
                )
            )
            WITH CHECK (
                clinic_id = app.current_clinic_id()
                OR (
                    actor_user_id = app.current_user_id()
                    AND EXISTS (
                        SELECT 1 FROM platform_admins pa
                        WHERE pa.user_id = app.current_user_id()
                    )
                )
            );
    """)

    # Platform admins: Only platform admins can see (fixed to avoid recursion)
    # Simplified to direct user_id check without querying the same table
    op.execute("""
        CREATE POLICY platform_admin_isolation ON platform_admins
            FOR ALL
            TO clinicflow_app
            USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
            WITH CHECK (user_id = app.current_user_id());
    """)

    # Idempotency keys: Scoped by user or clinic based on scope column
    # Uses scope column to determine isolation level
    op.execute("""
        CREATE POLICY idempotency_scope ON idempotency_keys
            FOR ALL
            TO clinicflow_app
            USING (
                -- User-scoped keys: user can only see their own
                (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text)
                -- Clinic-scoped keys: users in clinic can see clinic keys
                OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text)
                -- Global keys: visible to all (e.g., system operations)
                OR scope = 'global'
            )
            WITH CHECK (
                (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text)
                OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text)
                OR scope = 'global'
            );
    """)


def downgrade() -> None:
    """
    Downgrade removes RLS policies and the restricted role.

    IMPORTANT: This downgrade is for disposable test environments only.
    In production, downgrading tenant isolation is a destructive operation
    that could expose cross-tenant data. Production rollbacks should:
    1. Fix the issue in the application layer
    2. Create a new migration to fix the policies
    3. Never disable RLS or drop the restricted role

    This downgrade assumes:
    - The database is a disposable test/staging environment
    - No production data is at risk
    - The user understands that disabling RLS removes all tenant protection
    """
    # Drop all RLS policies
    op.execute("DROP POLICY IF EXISTS clinic_isolation ON clinics;")
    op.execute("DROP POLICY IF EXISTS branch_isolation ON clinic_branches;")
    op.execute("DROP POLICY IF EXISTS counter_isolation ON clinic_counters;")
    op.execute("DROP POLICY IF EXISTS membership_isolation ON clinic_memberships;")
    op.execute("DROP POLICY IF EXISTS settings_isolation ON clinic_settings;")
    op.execute("DROP POLICY IF EXISTS doctor_isolation ON doctors;")
    op.execute("DROP POLICY IF EXISTS patient_isolation ON patients;")
    op.execute("DROP POLICY IF EXISTS service_isolation ON services;")
    op.execute("DROP POLICY IF EXISTS schedule_isolation ON doctor_schedules;")
    op.execute("DROP POLICY IF EXISTS doctor_service_isolation ON doctor_services;")
    op.execute("DROP POLICY IF EXISTS exception_isolation ON schedule_exceptions;")
    op.execute("DROP POLICY IF EXISTS appointment_isolation ON appointments;")
    op.execute("DROP POLICY IF EXISTS history_isolation ON appointment_status_history;")
    op.execute("DROP POLICY IF EXISTS invoice_isolation ON invoices;")
    op.execute("DROP POLICY IF EXISTS invoice_item_isolation ON invoice_items;")
    op.execute("DROP POLICY IF EXISTS payment_isolation ON payments;")
    op.execute("DROP POLICY IF EXISTS refund_isolation ON refunds;")
    op.execute("DROP POLICY IF EXISTS queue_isolation ON queue_entries;")
    op.execute("DROP POLICY IF EXISTS outbox_isolation ON notification_outbox;")
    op.execute("DROP POLICY IF EXISTS notification_isolation ON notifications;")
    op.execute("DROP POLICY IF EXISTS users_read_self ON users;")
    op.execute("DROP POLICY IF EXISTS users_update_self ON users;")
    op.execute("DROP POLICY IF EXISTS session_isolation ON auth_sessions;")
    op.execute("DROP POLICY IF EXISTS token_isolation ON auth_tokens;")
    op.execute("DROP POLICY IF EXISTS audit_isolation ON audit_logs;")
    op.execute("DROP POLICY IF EXISTS platform_admin_isolation ON platform_admins;")
    op.execute("DROP POLICY IF EXISTS idempotency_scope ON idempotency_keys;")

    # Disable RLS on all tables
    # WARNING: This removes tenant protection. Only safe for disposable test environments.
    tenant_tables = [
        "clinics",
        "clinic_branches",
        "clinic_counters",
        "clinic_memberships",
        "clinic_settings",
        "doctors",
        "patients",
        "services",
        "doctor_schedules",
        "doctor_services",
        "schedule_exceptions",
        "appointments",
        "appointment_status_history",
        "invoices",
        "invoice_items",
        "payments",
        "refunds",
        "queue_entries",
        "notification_outbox",
        "notifications",
        "users",
        "auth_sessions",
        "auth_tokens",
        "audit_logs",
        "platform_admins",
        "idempotency_keys",
    ]

    for table in tenant_tables:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")

    # Revoke permissions from clinicflow_app role and drop the role
    # Use the same runtime role extraction logic as upgrade
    runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE", "clinicflow")

    if runtime_role == "clinicflow" and "DATABASE_URL" in os.environ:
        db_url = os.environ["DATABASE_URL"]
        if "@" in db_url:
            user_part = db_url.split("://")[1].split("@")[0]
            runtime_role = user_part.split(":")[0]

    # Validate role name before using in SQL
    runtime_role = _validate_role_name(runtime_role)

    op.execute("""
        REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM clinicflow_app;
        REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM clinicflow_app;
        REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public FROM clinicflow_app;
        REVOKE USAGE ON SCHEMA public FROM clinicflow_app;
    """)
    op.execute(f'REVOKE clinicflow_app FROM "{runtime_role}";')
    op.execute("DROP ROLE IF EXISTS clinicflow_app;")
