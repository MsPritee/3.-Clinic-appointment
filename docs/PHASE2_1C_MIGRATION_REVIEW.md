# RLS Migration Review - Issues and Proposed Fixes

## Executive Summary

The current RLS migration has several critical security and correctness issues that must be fixed before running migrations or claiming RLS validation.

## 1. Runtime-Role Design Issues

### Problem
The migration grants `clinicflow_app` to `current_user` (the migration account), but the application connects via `DATABASE_URL` which may use a different role. This creates a mismatch where the application might not have RLS enforcement.

### Current Behavior
- Migration runs as `clinicflow_test_admin` (test) or `clinicflow` (dev)
- Migration grants `clinicflow_app` to `current_user` (the migration account)
- Application connects as whatever role is in `DATABASE_URL`
- If roles differ, the app won't have RLS enforcement

### Required Fix
The migration must:
1. Accept the runtime role name as a parameter or environment variable
2. Grant `clinicflow_app` to the runtime role explicitly
3. Document that the runtime role must be the same as the role in `DATABASE_URL`

### Proposed Implementation
```python
# In migration upgrade():
# Get runtime role from environment or use current_user
runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE", "clinicflow")
op.execute(f"GRANT clinicflow_app TO {runtime_role};")
```

## 2. Policy Issues

### Issue 2a: `users_select_all` is Unrestricted
**Current:**
```sql
CREATE POLICY users_select_all ON users
    FOR SELECT
    TO clinicflow_app
    USING (true);
```

**Problem:** Exposes full user directory to all users, likely violating product requirements.

**Fix:** Restrict to minimal public data or user's own records only:
```sql
CREATE POLICY users_select_self ON users
    FOR SELECT
    TO clinicflow_app
    USING (id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
```

### Issue 2b: `idempotency_keys` Has No RLS
**Current:**
```sql
CREATE POLICY idempotency_all ON idempotency_keys
    FOR ALL
    TO clinicflow_app
    USING (true);
```

**Problem:** Exposes all idempotency keys, could leak cross-tenant state.

**Schema Check:** `IdempotencyKey` model has `scope` column but no `clinic_id`.

**Fix Options:**
1. Add `clinic_id` to schema (requires schema migration)
2. Scope by `scope` and user_id
3. Document as system-level table with no RLS (if acceptable)

**Recommended:** Add RLS based on `scope` and context:
```sql
CREATE POLICY idempotency_scope ON idempotency_keys
    FOR ALL
    TO clinicflow_app
    USING (
        scope LIKE 'user:%' AND scope = 'user:' || app.current_user_id()
        OR scope LIKE 'clinic:%' AND scope = 'clinic:' || app.current_clinic_id()
    );
```

### Issue 2c: Recursive Policy in `platform_admins`
**Current:**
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

**Problem:** Queries `platform_admins` inside the policy for `platform_admins`, creating a recursive dependency.

**Fix:** Use a direct check without querying the protected table:
```sql
CREATE POLICY platform_admin_isolation ON platform_admins
    FOR ALL
    TO clinicflow_app
    USING (user_id = app.current_user_id() AND app.current_user_id() IS NOT NULL);
```

### Issue 2d: Missing `WITH CHECK` Clauses
**Problem:** Current policies only have `USING` clauses (for reads). No `WITH CHECK` for inserts/updates. This allows users to insert records with arbitrary `clinic_id` values.

**Fix:** Add `WITH CHECK` to enforce tenant context on writes:
```sql
CREATE POLICY patient_isolation ON patients
    FOR ALL
    TO clinicflow_app
    USING (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL)
    WITH CHECK (clinic_id = app.current_clinic_id() AND app.current_clinic_id() IS NOT NULL);
```

### Issue 2e: `clinic_isolation` Policy Complexity
**Current:**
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

**Problem:** Queries `clinic_memberships` and `platform_admins` inside the policy, creating dependency chains.

**Fix:** Simplify and ensure fail-closed:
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

## 3. Deterministic Behavior Issues

### Issue 3a: Table Existence Checks Hide Schema Mismatches
**Current:**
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

**Problem:** Silently skips missing tables, hiding schema mismatches.

**Fix:** Fail with clear error if expected tables are missing:
```python
for table in tenant_tables:
    exists = db.execute(
        text("""
            SELECT 1 FROM information_schema.tables
            WHERE table_schema = 'public' AND table_name = :table_name
        """),
        {"table_name": table}
    ).scalar_one_or_none()
    
    if not exists:
        raise Exception(f"Required table '{table}' not found in schema. Migration cannot proceed.")
    
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
```

### Issue 3b: Exception Handling for Role Creation
**Current:**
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

**Problem:** Could be more specific about error types.

**Fix:** Check for specific error codes:
```python
try:
    op.execute("CREATE ROLE clinicflow_app WITH NOLOGIN;")
except sa.exc.ProgrammingError as e:
    if "already exists" in str(e):
        # Role already exists, continue
        pass
    else:
        raise Exception(
            f"Failed to create clinicflow_app role: {e}. "
            "The database user must have CREATEROLE privilege."
        ) from e
```

## 4. Schema Verification Needed

### Tables to Verify
Need to verify these tables exist in the actual schema:
- `notifications` - Check if this table exists
- `notification_outbox` - Verify this table exists
- All other tables in `tenant_tables` list

### Approach
Before migration, query `information_schema.tables` to verify all expected tables exist. Fail with clear error if any are missing.

## 5. SQL Injection in session.py

**Current in `backend/app/db/session.py`:**
```python
db.execute(f"SET LOCAL app.current_user_id = '{user_id}'")
```

**Problem:** f-string interpolation is vulnerable to SQL injection.

**Fix:** Use parameterized queries (already fixed in rls.py, but session.py still has the issue).

## Proposed Implementation Order

1. Fix SQL injection in `session.py`
2. Add runtime role parameter to migration
3. Fix all policy issues (WITH CHECK, remove recursion, restrict users/idempotency)
4. Remove table existence checks, fail on schema mismatch
5. Add schema verification before migration
6. Test with PostgreSQL 16
7. Add comprehensive tests

## Safety Considerations

- Do not run against production database
- Use only `127.0.0.1:55432/clinicflow_rls_test`
- Test downgrade behavior
- Document exact role setup requirements
