# Local PostgreSQL RLS Validation Guide

## Overview
This guide provides exact commands for setting up a local PostgreSQL database to validate RLS enforcement in ClinicFlow.

## Prerequisites

- Docker Desktop installed and running
- Python 3.13 virtual environment activated
- PostgreSQL client tools (optional, can use docker exec)

## Step 1: Start PostgreSQL Container

```bash
# Start a disposable PostgreSQL 16 container for testing
docker run --name clinicflow-rls-test `
  -e POSTGRES_USER=clinicflow_test_admin `
  -e POSTGRES_PASSWORD=local_test_only_ChangeMe123 `
  -e POSTGRES_DB=clinicflow_rls_test `
  -p 127.0.0.1:55432:5432 `
  -d postgres:16
```

**Verify container is running:**
```bash
docker ps --filter "name=clinicflow-rls-test"
```

**Verify database is ready:**
```bash
docker exec clinicflow-rls-test pg_isready -U clinicflow_test_admin -d clinicflow_rls_test
```

## Step 2: Grant CREATEROLE to Test User

The RLS migration requires CREATEROLE privilege to create the `clinicflow_app` role. Grant this to the test user:

```bash
docker exec -it clinicflow-rls-test psql -U postgres -d clinicflow_rls_test -c "ALTER ROLE clinicflow_test_admin WITH CREATEROLE;"
```

**Alternative:** Use the postgres superuser for migrations (skip this step and use postgres user in Step 3 instead).

## Step 2: Configure Database URL

```bash
# Set environment variable for test database
set DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@localhost:55432/clinicflow_rls_test

# Or create a temporary .env file
echo DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@localhost:55432/clinicflow_rls_test > .env.test
```

## Step 3: Run Migrations

```bash
cd backend

# Run all migrations including RLS enablement
alembic upgrade head

# Verify current migration
alembic current
# Expected: ec102d445fbc (enable_rls_policies)
```

## Step 4: Verify RLS Is Enabled

```bash
# Connect to database
docker exec -it clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test

# Check RLS status on tables
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;
# Expected: rowsecurity = true for all tenant tables

# Exit psql
\q
```

## Step 5: Verify Role Properties

```bash
docker exec -it clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test

# Check clinicflow_app role properties
SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolcanlogin
FROM pg_roles
WHERE rolname = 'clinicflow_app';
# Expected: rolsuper = false, rolbypassrls = false, rolcanlogin = false

# Check table ownership
SELECT tablename, tableowner
FROM pg_tables
WHERE schemaname = 'public'
LIMIT 5;
# Expected: tableowner = clinicflow_test_admin (not clinicflow_app)

# Check role grants
SELECT grantee, grantor, granted_role
FROM pg_auth_members
WHERE roleid = (SELECT oid FROM pg_roles WHERE rolname = 'clinicflow_app');
# Expected: clinicflow_app granted to clinicflow_test_admin

# Exit psql
\q
```

## Step 6: Verify RLS Policies Exist

```bash
docker exec -it clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test

# Check policies exist
SELECT schemaname, tablename, policyname
FROM pg_policies
WHERE schemaname = 'public'
ORDER BY tablename;

# Expected: Policies for all tenant tables (clinic_isolation, patient_isolation, etc.)

# Exit psql
\q
```

## Step 7: Run RLS Enforcement Tests

```bash
cd backend

# Set environment variables
set RLS_ENABLED=true
set TEST_DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@localhost:55432/clinicflow_rls_test

# Run RLS enforcement tests
.venv\Scripts\python -m pytest tests/test_rls_enforcement.py -v

# Expected: All 14 tests pass
```

## Step 8: Run Full Backend Test Suite

```bash
# Run all tests
.venv\Scripts\python -m pytest tests/ -v

# Expected: All tests pass
```

## Step 9: Manual RLS Verification

```bash
docker exec -it clinicflow-rls-test psql -U clinicflow_test_admin -d clinicflow_rls_test

# Test 1: Query without context (should return 0 rows - fail-closed)
SELECT COUNT(*) FROM patients;
# Expected: 0

# Test 2: Set context and query (should return data)
SET LOCAL app.current_user_id = '<valid_user_id>';
SET LOCAL app.current_clinic_id = '<valid_clinic_id>';
SELECT COUNT(*) FROM patients;
# Expected: Count of patients for that clinic

# Test 3: Reset context (should return 0 rows again)
RESET app.current_user_id;
RESET app.current_clinic_id;
SELECT COUNT(*) FROM patients;
# Expected: 0

# Exit psql
\q
```

## Step 10: Run Linting and Formatting

```bash
cd backend

# Run linting
.venv\Scripts\ruff check .

# Run formatting check
.venv\Scripts\ruff format --check .

# Expected: No errors
```

## Cleanup

```bash
# Stop and remove container
docker stop clinicflow-rls-test
docker rm clinicflow-rls-test

# Remove test .env file if created
del .env.test
```

## Troubleshooting

### Issue: Migration fails with "permission denied to create role"
**Solution:** The migration requires CREATEROLE privilege. Grant it to the test user:
```bash
docker exec -it clinicflow-rls-test psql -U postgres -d clinicflow_rls_test -c "ALTER ROLE clinicflow_test_admin WITH CREATEROLE;"
```

**Alternative:** Use postgres superuser for migrations:
```bash
set DATABASE_URL=postgresql+psycopg://postgres:local_test_only_ChangeMe123@localhost:55432/clinicflow_rls_test
alembic upgrade head
# Then switch back to regular user for tests
set DATABASE_URL=postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@localhost:55432/clinicflow_rls_test
```

### Issue: "InFailedSqlTransaction" error
**Solution:** This was the original bug. The fix removes the broad exception handling that caused this. If you still see this, ensure you're using the updated migration.

### Issue: RLS tests are skipped
**Solution:** Ensure `RLS_ENABLED=true` is set before running tests.

### Issue: Tests fail with "relation does not exist"
**Solution:** Ensure migrations were run successfully. Check with `alembic current`.

### Issue: Port 55432 already in use
**Solution:** Stop the existing container or use a different port:
```bash
docker stop clinicflow-rls-test
# Then restart with new container
```

## Verification Checklist

Before claiming RLS is validated:

- [ ] PostgreSQL container running
- [ ] Migrations run successfully (alembic upgrade head)
- [ ] RLS enabled on all tenant tables (rowscurity = true)
- [ ] clinicflow_app role exists and has correct properties
- [ ] clinicflow_app not superuser (rolsuper = false)
- [ ] clinicflow_app does not have BYPASSRLS (rolbypassrls = false)
- [ ] Tables not owned by clinicflow_app
- [ ] RLS policies exist for all tenant tables
- [ ] RLS enforcement tests pass (14 tests)
- [ ] Full backend test suite passes
- [ ] Linting passes
- [ ] Formatting passes
- [ ] Manual RLS verification works (fail-closed behavior)

## Security Model Verification

The security model is:
1. **Policies target `clinicflow_app`** - All RLS policies are defined for the `clinicflow_app` role
2. **Runtime role is restricted** - The current user is granted `clinicflow_app`, which has minimal privileges
3. **Fail-closed behavior** - Missing context returns 0 rows, not all rows
4. **Platform admin bypass** - Explicit policy exceptions for platform admins only

**Do not claim RLS is validated until all checklist items are complete.**
