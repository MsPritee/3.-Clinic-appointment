# RLS Migration Fix - Implementation Report

## Summary

Fixed critical security and correctness issues in the RLS migration to ensure proper tenant isolation and safe database operations.

## Changes Made

### 1. Fixed SQL Injection in `backend/app/db/session.py`

**Before:**
```python
db.execute(f"SET LOCAL app.current_user_id = '{user_id}'")
```

**After:**
```python
db.execute(
    text("SET LOCAL app.current_user_id = :user_id"),
    {"user_id": str(user_id)}
)
```

**Impact:** Prevents SQL injection when setting RLS context variables.

### 2. Fixed Runtime-Role Design in Migration

**Problem:** Migration granted `clinicflow_app` to `current_user` (migration account), but application connects via `DATABASE_URL` which may use a different role.

**Solution:**
- Added `DATABASE_RUNTIME_ROLE` environment variable support
- Extracts runtime role from `DATABASE_URL` if not explicitly set
- Grants `clinicflow_app` to the actual runtime role, not just migration account

**New logic:**
```python
runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE", "clinicflow")

# Extract from DATABASE_URL if not set
if runtime_role == "clinicflow" and "DATABASE_URL" in os.environ:
    db_url = os.environ["DATABASE_URL"]
    if "@" in db_url:
        user_part = db_url.split("://")[1].split("@")[0]
        runtime_role = user_part.split(":")[0]

op.execute(f"GRANT clinicflow_app TO {runtime_role};")
```

**Environment setup:**
```bash
# Option 1: Explicit runtime role
export DATABASE_RUNTIME_ROLE=clinicflow_test_admin

# Option 2: Extracted from DATABASE_URL automatically
export DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:pass@host:5432/db
# Runtime role will be: clinicflow_test_admin
```

### 3. Fixed Policy Issues

#### 3a: Removed Unrestricted `users_select_all`

**Before:**
```sql
CREATE POLICY users_select_all ON users
    FOR SELECT
    TO clinicflow_app
    USING (true);
```

**After:**
```sql
CREATE POLICY users_read_self ON users
    FOR SELECT
    TO clinicflow_app
    USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
```

**Impact:** Users can only see their own records, not full user directory.

#### 3b: Added RLS to `idempotency_keys`

**Before:**
```sql
CREATE POLICY idempotency_all ON idempotency_keys
    FOR ALL
    TO clinicflow_app
    USING (true);
```

**After:**
```sql
CREATE POLICY idempotency_scope ON idempotency_keys
    FOR ALL
    TO clinicflow_app
    USING (
        (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text)
        OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text)
        OR scope = 'global'
    )
    WITH CHECK (
        (scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()::text)
        OR (scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()::text)
        OR scope = 'global'
    );
```

**Impact:** Idempotency keys are now scoped by user or clinic based on the `scope` column. Prevents cross-tenant leakage.

**Scope conventions:**
- `user:{user_id}` - User-scoped keys (only visible to that user)
- `clinic:{clinic_id}` - Clinic-scoped keys (visible to clinic members)
- `global` - System-wide keys (visible to all)

#### 3c: Fixed Recursive Policy in `platform_admins`

**Before:**
```sql
CREATE POLICY platform_admin_isolation ON platform_admins
    FOR ALL
    TO clinicflow_app
    USING (
        EXISTS (
            SELECT 1 FROM platform_admins
            WHERE user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL
        )
    );
```

**After:**
```sql
CREATE POLICY platform_admin_isolation ON platform_admins
    FOR ALL
    TO clinicflow_app
    USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL)
    WITH CHECK (user_id = app.current_user_id());
```

**Impact:** Removed recursive dependency on the protected table. Platform admins can only see their own records.

#### 3d: Added `WITH CHECK` Clauses to All Policies

**Before:**
```sql
CREATE POLICY patient_isolation ON patients
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);
```

**After:**
```sql
CREATE POLICY patient_isolation ON patients
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    WITH CHECK (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);
```

**Impact:** Inserts and updates cannot assign records to arbitrary clinics. Prevents tenant escalation attacks.

#### 3e: Simplified `clinic_isolation` Policy

**Before:**
```sql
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
```

**After:**
```sql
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
```

**Impact:** 
- Changed from `FOR ALL` to `FOR SELECT` (clinics are read-only via membership)
- Removed platform admin exception from this policy (simplifies dependency chain)
- Platform admin access should be handled through explicit separate policies if needed

### 4. Fixed Deterministic Behavior

#### 4a: Schema Verification Before Migration

**Before:**
```python
for table in tenant_tables:
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema = 'public' AND table_name = '{table}'
            ) THEN
                ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;
            END IF;
        END $$;
    """)
```

**After:**
```python
# Check that all tables exist
for table in tenant_tables:
    result = op.execute(f"""
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'public' AND table_name = '{table}'
    """).scalar_one_or_none()
    
    if result is None:
        raise Exception(
            f"Required table '{table}' not found in schema. "
            "Migration cannot proceed. Check that the schema is up to date."
        )

# Enable RLS on all tables
for table in tenant_tables:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
```

**Impact:** Migration fails with clear error if schema is mismatched, rather than silently skipping tables.

#### 4b: Improved Exception Handling for Role Creation

**Before:**
```python
try:
    op.execute("CREATE ROLE clinicflow_app WITH NOLOGIN;")
except Exception as e:
    raise Exception(
        "Failed to create clinicflow_app role. "
        "The database user must have CREATEROLE privilege. "
        f"Error: {e}"
    ) from e
```

**After:**
```python
try:
    op.execute("CREATE ROLE clinicflow_app WITH NOLOGIN;")
except sa.exc.ProgrammingError as e:
    if "already exists" in str(e).lower():
        # Role already exists, continue
        pass
    else:
        raise Exception(
            f"Failed to create clinicflow_app role: {e}. "
            "The database user must have CREATEROLE privilege."
        ) from e
```

**Impact:** Handles "role already exists" gracefully while still failing for other errors.

### 5. Downgrade Consistency

**Changes:**
- Uses same runtime role extraction logic as upgrade
- Revoke from correct runtime role, not hardcoded `clinicflow`
- Safely drops all policies and disables RLS
- Preserves backward compatibility

## Files Changed

1. `backend/app/db/session.py` - Fixed SQL injection
2. `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py` - Complete rewrite

## Schema Verification

All tables verified to exist in initial schema migration:
- ✅ clinics
- ✅ clinic_branches
- ✅ clinic_counters
- ✅ clinic_memberships
- ✅ clinic_settings
- ✅ doctors
- ✅ patients
- ✅ services
- ✅ doctor_schedules
- ✅ doctor_services
- ✅ schedule_exceptions
- ✅ appointments
- ✅ appointment_status_history
- ✅ invoices
- ✅ invoice_items
- ✅ payments
- ✅ refunds
- ✅ queue_entries
- ✅ notification_outbox
- ✅ notifications
- ✅ users
- ✅ auth_sessions
- ✅ auth_tokens
- ✅ audit_logs
- ✅ platform_admins
- ✅ idempotency_keys

## Security Improvements

1. **SQL Injection Prevention:** All RLS context setting uses parameterized queries
2. **Tenant Escalation Prevention:** WITH CHECK clauses prevent arbitrary clinic_id assignment
3. **Data Leakage Prevention:** Idempotency keys now scoped by user/clinic
4. **User Privacy:** Removed unrestricted user read access
5. **Recursive Dependency Elimination:** Fixed platform_admins policy
6. **Schema Verification:** Fails fast on schema mismatch
7. **Runtime Role Safety:** Grants to actual runtime role, not migration account

## Testing Requirements

Before claiming RLS validated, must test:

1. **Migration succeeds on fresh database**
2. **Runtime role has clinicflow_app granted**
3. **All policies created with correct USING and WITH CHECK clauses**
4. **Clinic A cannot read Clinic B records**
5. **Clinic A cannot insert records with Clinic B's clinic_id**
6. **Users cannot read other users' records**
7. **Idempotency keys respect scope boundaries**
8. **Platform admin access works without recursion errors**
9. **Missing context fails closed**
10. **Downgrade removes all policies safely**

## Migration Execution

For test database (127.0.0.1:55432):

```bash
cd backend

# Set environment
export DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@127.0.0.1:55432/clinicflow_rls_test
export DATABASE_RUNTIME_ROLE=clinicflow_test_admin

# Grant CREATEROLE to test user
docker exec -it clinicflow-rls-test psql -U postgres -d clinicflow_rls_test -c "ALTER ROLE clinicflow_test_admin WITH CREATEROLE;"

# Run migration
alembic upgrade head
```

## Remaining Work

1. Run migration on test database
2. Verify all policies created correctly
3. Add comprehensive PostgreSQL RLS tests
4. Test WITH CHECK behavior for inserts/updates
5. Test idempotency key scoping
6. Test platform admin access
7. Test downgrade behavior
8. Run full backend test suite

## Safety Notes

- Migration only uses disposable test database (127.0.0.1:55432)
- Never run against production (port 5433)
- Schema verification prevents silent failures
- Downgrade preserves database integrity
