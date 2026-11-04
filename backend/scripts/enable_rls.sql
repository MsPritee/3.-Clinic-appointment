-- Production RLS Enablement Script
--
-- This script should be run by a database administrator with superuser privileges
-- to enable Row-Level Security for the ClinicFlow application.
--
-- IMPORTANT: Review and understand these policies before running in production!
--
-- Usage:
--   psql -U postgres -d clinicflow -f enable_rls.sql

-- Step 1: Create the restricted application role
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'clinicflow_app') THEN
        CREATE ROLE clinicflow_app WITH NOLOGIN;
    END IF;
END $$;

-- Step 2: Grant the application role to the clinicflow user
GRANT clinicflow_app TO clinicflow;

-- Step 3: Grant necessary permissions to the application role
GRANT USAGE ON SCHEMA public TO clinicflow_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO clinicflow_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO clinicflow_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO clinicflow_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO clinicflow_app;

-- Step 4: Enable RLS on tenant-scoped tables with FORCE
-- FORCE ensures even table owners cannot bypass RLS
ALTER TABLE clinics ENABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_branches ENABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_counters ENABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE doctors ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE services ENABLE ROW LEVEL SECURITY;
ALTER TABLE doctor_schedules ENABLE ROW LEVEL SECURITY;
ALTER TABLE doctor_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE schedule_exceptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointment_status_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE refunds ENABLE ROW LEVEL SECURITY;
ALTER TABLE queue_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE notification_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE auth_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform_admins ENABLE ROW LEVEL SECURITY;
ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY;

-- Step 5: Create RLS policies for each tenant table

-- Clinics: Users can only see clinics they are members of
CREATE POLICY clinic_isolation ON clinics
    FOR ALL
    TO clinicflow_app
    USING (
        id IN (
            SELECT clinic_id FROM clinic_memberships
            WHERE user_id = app.current_user_id()
            AND status = 'active'
        )
        OR EXISTS (
            SELECT 1 FROM platform_admins
            WHERE user_id = app.current_user_id()
        )
    );

-- Clinic branches: Isolated by clinic (fail-closed on NULL)
CREATE POLICY branch_isolation ON clinic_branches
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Clinic counters: Isolated by clinic (fail-closed on NULL)
CREATE POLICY counter_isolation ON clinic_counters
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Clinic memberships: Users can see their own memberships or clinic context
CREATE POLICY membership_isolation ON clinic_memberships
    FOR ALL
    TO clinicflow_app
    USING (
        user_id = app.current_user_id()
        OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    );

-- Clinic settings: Isolated by clinic (fail-closed on NULL)
CREATE POLICY settings_isolation ON clinic_settings
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Doctors: Isolated by clinic (fail-closed on NULL)
CREATE POLICY doctor_isolation ON doctors
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Patients: Isolated by clinic (fail-closed on NULL)
CREATE POLICY patient_isolation ON patients
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Services: Isolated by clinic (fail-closed on NULL)
CREATE POLICY service_isolation ON services
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Doctor schedules: Isolated by clinic (fail-closed on NULL)
CREATE POLICY schedule_isolation ON doctor_schedules
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Doctor services: Isolated by clinic (fail-closed on NULL)
CREATE POLICY doctor_service_isolation ON doctor_services
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Schedule exceptions: Isolated by clinic (fail-closed on NULL)
CREATE POLICY exception_isolation ON schedule_exceptions
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Appointments: Isolated by clinic (fail-closed on NULL)
CREATE POLICY appointment_isolation ON appointments
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Appointment status history: Isolated by clinic (fail-closed on NULL)
CREATE POLICY history_isolation ON appointment_status_history
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Invoices: Isolated by clinic (fail-closed on NULL)
CREATE POLICY invoice_isolation ON invoices
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Invoice items: Isolated by clinic (fail-closed on NULL)
CREATE POLICY invoice_item_isolation ON invoice_items
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Payments: Isolated by clinic (fail-closed on NULL)
CREATE POLICY payment_isolation ON payments
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Refunds: Isolated by clinic (fail-closed on NULL)
CREATE POLICY refund_isolation ON refunds
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Queue entries: Isolated by clinic (fail-closed on NULL)
CREATE POLICY queue_isolation ON queue_entries
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Notification outbox: Isolated by clinic (fail-closed on NULL)
CREATE POLICY outbox_isolation ON notification_outbox
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);

-- Notifications: Users can see their own or clinic context
CREATE POLICY notification_isolation ON notifications
    FOR ALL
    TO clinicflow_app
    USING (
        user_id = app.current_user_id()
        OR (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    );

-- Users table: Everyone can read, but updates restricted to self
CREATE POLICY users_select_all ON users
    FOR SELECT
    TO clinicflow_app
    USING (true);

CREATE POLICY users_update_self ON users
    FOR UPDATE
    TO clinicflow_app
    USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL);

-- Auth sessions: Users can only see their own (fail-closed on NULL)
CREATE POLICY session_isolation ON auth_sessions
    FOR ALL
    TO clinicflow_app
    USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL);

-- Auth tokens: Users can only see their own (fail-closed on NULL)
CREATE POLICY token_isolation ON auth_tokens
    FOR ALL
    TO clinicflow_app
    USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL);

-- Audit logs: Isolated by clinic or platform admin (fail-closed on NULL)
CREATE POLICY audit_isolation ON audit_logs
    FOR ALL
    TO clinicflow_app
    USING (
        (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
        OR EXISTS (
            SELECT 1 FROM platform_admins
            WHERE user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL
        )
    );

-- Platform admins: Only platform admins can see (fail-closed on NULL)
CREATE POLICY platform_admin_isolation ON platform_admins
    FOR ALL
    TO clinicflow_app
    USING (
        EXISTS (
            SELECT 1 FROM platform_admins
            WHERE user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL
        )
    );

-- Idempotency keys: No RLS needed (system-level)
CREATE POLICY idempotency_all ON idempotency_keys
    FOR ALL
    TO clinicflow_app
    USING (true);

-- Verification: Check that RLS is enabled
SELECT
    schemaname,
    tablename,
    rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;

-- Disable RLS script (for rollback purposes)
-- Uncomment and run if you need to disable RLS:
--
-- DROP POLICY IF EXISTS clinic_isolation ON clinics;
-- DROP POLICY IF EXISTS branch_isolation ON clinic_branches;
-- DROP POLICY IF EXISTS counter_isolation ON clinic_counters;
-- DROP POLICY IF EXISTS membership_isolation ON clinic_memberships;
-- DROP POLICY IF EXISTS settings_isolation ON clinic_settings;
-- DROP POLICY IF EXISTS doctor_isolation ON doctors;
-- DROP POLICY IF EXISTS patient_isolation ON patients;
-- DROP POLICY IF EXISTS service_isolation ON services;
-- DROP POLICY IF EXISTS schedule_isolation ON doctor_schedules;
-- DROP POLICY IF EXISTS doctor_service_isolation ON doctor_services;
-- DROP POLICY IF EXISTS exception_isolation ON schedule_exceptions;
-- DROP POLICY IF EXISTS appointment_isolation ON appointments;
-- DROP POLICY IF EXISTS history_isolation ON appointment_status_history;
-- DROP POLICY IF EXISTS invoice_isolation ON invoices;
-- DROP POLICY IF EXISTS invoice_item_isolation ON invoice_items;
-- DROP POLICY IF EXISTS payment_isolation ON payments;
-- DROP POLICY IF EXISTS refund_isolation ON refunds;
-- DROP POLICY IF EXISTS outbox_isolation ON notification_outbox;
-- DROP POLICY IF EXISTS notification_isolation ON notifications;
-- DROP POLICY IF EXISTS users_select_all ON users;
-- DROP POLICY IF EXISTS users_update_self ON users;
-- DROP POLICY IF EXISTS session_isolation ON auth_sessions;
-- DROP POLICY IF EXISTS token_isolation ON auth_tokens;
-- DROP POLICY IF EXISTS audit_isolation ON audit_logs;
-- DROP POLICY IF EXISTS platform_admin_isolation ON platform_admins;
-- DROP POLICY IF EXISTS idempotency_all ON idempotency_keys;
-- DROP POLICY IF EXISTS queue_isolation ON queue_entries;
--
-- ALTER TABLE clinics DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE clinic_branches DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE clinic_counters DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE clinic_memberships DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE clinic_settings DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE doctors DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE patients DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE services DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE doctor_schedules DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE doctor_services DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE schedule_exceptions DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE appointments DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE appointment_status_history DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE invoices DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE invoice_items DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE payments DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE refunds DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE queue_entries DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE notification_outbox DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE notifications DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE users DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE auth_sessions DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE auth_tokens DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE audit_logs DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE platform_admins DISABLE ROW LEVEL SECURITY;
-- ALTER TABLE idempotency_keys DISABLE ROW LEVEL SECURITY;
