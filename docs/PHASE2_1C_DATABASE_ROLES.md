# Phase 2.1C: Database Role Configuration

## Overview
This document provides the configuration for PostgreSQL database roles to support Row-Level Security (RLS) in ClinicFlow.

## Important Change in Phase 2.1C

**Migration now uses `current_user` instead of hardcoded `clinicflow`**

The RLS migration has been updated to use PostgreSQL's `current_user` function instead of hardcoding the role name `clinicflow`. This makes the migration work in any environment regardless of the login role name.

**Before (Phase 2.1B):**
```sql
GRANT clinicflow_app TO clinicflow;  -- Fails if clinicflow doesn't exist
```

**After (Phase 2.1C):**
```sql
GRANT clinicflow_app TO current_user;  -- Works with any login role
```

This change ensures the migration is:
- **Deterministic:** Works the same in any environment
- **Idempotent:** Can be run multiple times without error
- **Environment-agnostic:** No hardcoded role assumptions

## Roles

### 1. clinicflow_app (Restricted Application Role)
**Purpose:** Runtime application queries with RLS enforcement
**Privileges:** Minimal privileges for application operations only
**Usage:** FastAPI application runtime
**RLS Enforcement:** YES - Subject to RLS policies

**Configuration (created by migration):**
```sql
-- Create restricted application role
CREATE ROLE clinicflow_app WITH NOLOGIN;

-- Grant to current user (works in any environment)
GRANT clinicflow_app TO current_user;

-- Grant minimal privileges
GRANT USAGE ON SCHEMA public TO clinicflow_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO clinicflow_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO clinicflow_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO clinicflow_app;

-- Grant future object privileges
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO clinicflow_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO clinicflow_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO clinicflow_app;
```

### 2. Database Login Role (Any Name)
**Purpose:** Database connection and migration execution
**Privileges:** Sufficient to run migrations and create roles
**Usage:** Application connects as this role, which has `clinicflow_app` granted

**Environment Examples:**
- Development: `clinicflow`
- Test: `clinicflow_test_admin`
- Staging: `clinicflow_staging`
- Production: `clinicflow_prod`

**Note:** The migration does not require a specific role name. It grants `clinicflow_app` to whatever role is currently executing the migration.

### Role Properties Verification

**clinicflow_app should NOT have:**
- `SUPERUSER` privilege
- `BYPASSRLS` privilege
- Table ownership (tables owned by login role, not clinicflow_app)
- `LOGIN` privilege (NOLOGIN set)

**Verification Queries:**
```sql
-- Check if role is superuser
SELECT rolname, rolsuper FROM pg_roles WHERE rolname = 'clinicflow_app';
-- Expected: rolsuper = false

-- Check if role has BYPASSRLS
SELECT rolname, rolbypassrls FROM pg_roles WHERE rolname = 'clinicflow_app';
-- Expected: rolbypassrls = false

-- Check if role can login
SELECT rolname, rolcanlogin FROM pg_roles WHERE rolname = 'clinicflow_app';
-- Expected: rolcanlogin = false

-- Check table ownership
SELECT tablename, tableowner FROM pg_tables WHERE schemaname = 'public';
-- Expected: tableowner = current user (not 'clinicflow_app')

-- Check role grants
SELECT grantee, grantor, granted_role
FROM pg_auth_members
WHERE roleid = (SELECT oid FROM pg_roles WHERE rolname = 'clinicflow_app');
-- Expected: clinicflow_app granted to current user
```

## Environment Configuration

### Development
```env
DATABASE_URL=postgresql+psycopg://clinicflow:<password>@localhost:5432/clinicflow_dev
```

### Test (Local Validation)
```env
DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:<password>@localhost:55432/clinicflow_rls_test
```

### Staging
```env
DATABASE_URL=postgresql+psycopg://clinicflow_staging:<password>@staging-db-host:5432/clinicflow_staging
```

### Production
```env
DATABASE_URL=postgresql+psycopg://clinicflow_prod:<password>@prod-db-host:5432/clinicflow_prod
```

**Note:** The application connects using whatever role is specified in `DATABASE_URL`. The migration grants `clinicflow_app` to that role, so the application automatically runs with RLS enforcement.

## Migration Script

The migration `ec102d445fbc_enable_rls_policies.py` creates the `clinicflow_app` role and grants the necessary privileges.

**Changes in Phase 2.1C:**
1. Removed broad `try/except Exception: pass` that swallowed errors
2. Changed `GRANT clinicflow_app TO clinicflow` to `GRANT clinicflow_app TO current_user`
3. Added table existence checks before enabling RLS
4. Fail-fast with clear error messages if privileges are insufficient
5. RLS enablement is no longer silently optional

**After migration runs:**
1. Verify role exists: `SELECT * FROM pg_roles WHERE rolname = 'clinicflow_app'`
2. Verify role is not superuser: `SELECT rolsuper FROM pg_roles WHERE rolname = 'clinicflow_app'`
3. Verify role does not have BYPASSRLS: `SELECT rolbypassrls FROM pg_roles WHERE rolname = 'clinicflow_app'`
4. Verify table ownership: `SELECT tableowner FROM pg_tables WHERE schemaname = 'public' LIMIT 5`
5. Verify role is granted to current user: Check `pg_auth_members`

## Platform Admin Operations

Platform admin operations bypass RLS through explicit policy exceptions, not through role privileges.

**RLS Policies include:**
```sql
-- Platform admin exception in policies
OR EXISTS (
    SELECT 1 FROM platform_admins 
    WHERE user_id = app.current_user_id()
)
```

This ensures:
- Platform admin access is explicitly audited
- Platform admin cannot accidentally bypass RLS for tenant data
- Platform admin bypass is only for legitimate operations

## Security Considerations

### 1. Password Management
- Never commit passwords to repository
- Use environment variables or secret management
- Rotate passwords regularly
- Use strong passwords (minimum 32 characters)

### 2. Connection Pooling
- Application uses connection pooling
- RLS context is transaction-scoped (SET LOCAL)
- Context automatically cleared on transaction end
- No connection pool leakage

### 3. Least Privilege
- `clinicflow_app` has only necessary privileges
- No superuser access at runtime
- No table ownership to prevent RLS bypass
- No BYPASSRLS privilege

### 4. Audit Trail
- All platform admin operations logged
- RLS context changes logged
- Failed authorization attempts logged

### 5. Migration Safety
- No broad exception handling (errors fail fast)
- Idempotent role creation (IF NOT EXISTS)
- Table existence checks before RLS enablement
- Clear error messages for insufficient privileges

## Testing Role Configuration

### Test 1: Verify Role Properties
```sql
-- Run as superuser
SELECT 
    rolname,
    rolsuper,
    rolbypassrls,
    rolcreaterole,
    rolcreatedb,
    rolcanlogin
FROM pg_roles 
WHERE rolname IN ('clinicflow_app');
```

### Test 2: Verify Table Ownership
```sql
-- Run as superuser
SELECT tablename, tableowner 
FROM pg_tables 
WHERE schemaname = 'public'
ORDER BY tablename;
```

### Test 3: Verify Privileges
```sql
-- Run as superuser
SELECT 
    grantee,
    table_name,
    privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
AND grantee = 'clinicflow_app';
```

### Test 4: Verify Role Grant
```sql
-- Run as superuser
SELECT 
    m.grantee::regrole AS granted_role,
    m.member::regrole AS member_role
FROM pg_auth_members m
JOIN pg_roles r ON m.roleid = r.oid
WHERE r.rolname = 'clinicflow_app';
```

### Test 5: Test RLS Enforcement
```sql
-- Run as current user (has clinicflow_app granted)
SET LOCAL app.current_user_id = '<user_id>';
SET LOCAL app.current_clinic_id = '<clinic_id>';

-- This should return only data for the specified clinic
SELECT * FROM patients;

-- Reset context
RESET app.current_user_id;
RESET app.current_clinic_id;

-- This should return 0 rows (fail-closed)
SELECT * FROM patients;
```

## Rollback Procedure

If role configuration needs to be reverted:

```sql
-- Revoke clinicflow_app from current user
REVOKE clinicflow_app FROM current_user;

-- Drop clinicflow_app role
DROP ROLE IF EXISTS clinicflow_app;

-- Tables remain owned by current user
-- RLS policies remain in place but inactive without clinicflow_app
```

## Troubleshooting

### Issue: Migration fails with "role does not exist"
**Solution:** The migration now uses `current_user` instead of hardcoded `clinicflow`. This should work in any environment. If you still see this error, check that the database user specified in `DATABASE_URL` exists.

### Issue: "InFailedSqlTransaction" error
**Solution:** This was the original bug. The fix removes the broad exception handling that caused this. If you still see this, ensure you're using the updated migration without the `try/except Exception: pass` block.

### Issue: Insufficient privileges
**Solution:** The migration requires CREATEROLE privilege to create the `clinicflow_app` role. If you see "permission denied" errors, ensure the database user specified in `DATABASE_URL` has sufficient privileges.

## Approval

- [ ] Role configuration reviewed by DBA: ________________ Date: _______
- [ ] Role properties verified: ________________ Date: _______
- [ ] Privileges tested: ________________ Date: _______
- [ ] RLS enforcement tested: ________________ Date: _______
- [ ] Migration tested in disposable database: ________________ Date: _______
