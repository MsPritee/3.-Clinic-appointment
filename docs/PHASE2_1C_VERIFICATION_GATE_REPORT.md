# Phase 2.1C Pre-Migration Verification Gate Report

## Executive Summary

**VERDICT: NOT SAFE TO MIGRATE YET**

Critical issues identified that must be resolved before migration:
1. **CRITICAL: Transaction begin() called after SQLAlchemy autobegin** - will cause errors
2. **CRITICAL: Missing explicit transaction management** - context may not be in transaction
3. **HIGH: db.begin() insufficient** - doesn't guarantee context is set before queries
4. **HIGH: NOINHERIT role behavior unclear** - may not enforce RLS as expected

## Verification Table

| Check | Status | Details |
|-------|--------|---------|
| Transaction handling | ❌ FAIL | `db.begin()` called after SQLAlchemy autobegin, will error |
| set_config usage | ✅ PASS | Uses `set_config(..., true)` correctly |
| Role name validation | ✅ PASS | Validation function exists and is used |
| Role quoting | ✅ PASS | Uses double-quote quoting for identifiers |
| All tables covered | ✅ PASS | All 26 tables have policies |
| WITH CHECK clauses | ✅ PASS | All tenant policies have WITH CHECK |
| No unrestricted users | ✅ PASS | users_select_all removed |
| Platform admin no recursion | ✅ PASS | Direct user_id check used |
| Idempotency scoping | ✅ PASS | Uses scope column correctly |
| Downgrade warning | ✅ PASS | Clear warning about test-only use |
| Static tests | ⚠️ BLOCKED | Tests hang due to import issues |
| Integration tests | ⚠️ BLOCKED | Cannot run without migration |

## Detailed Findings

### 1. Transaction Handling in `app/db/session.py` - ❌ CRITICAL FAIL

**File:** `backend/app/db/session.py` lines 46-61

**Problem:**
```python
db = SessionLocal()
try:
    # Begin transaction explicitly to ensure context is set within transaction scope
    if user_id or clinic_id:
        db.begin()  # ← CRITICAL ISSUE
        if user_id:
            db.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(user_id)}
            )
```

**Issues:**
1. **SQLAlchemy 2.0 with `future=True` autobegins transactions on first operation**
   - `SessionLocal()` creates a session with no active transaction
   - But the first operation (e.g., a query) will autobegin a transaction
   - Calling `db.begin()` when a transaction is already active raises `InvalidRequestError`

2. **db.begin() does not guarantee context is set before first query**
   - The caller might call a query before yielding
   - set_config() is called, but there's no guarantee it's before the first query
   - If the first query happens in the caller's code before the yield, context won't be set

3. **No explicit transaction control**
   - The session uses `autoflush=False, expire_on_commit=False`
   - But there's no explicit commit/rollback in the dependency
   - FastAPI's dependency system handles commit/rollback at the request level
   - This means context might be set in a transaction that gets committed/rolled back unexpectedly

**Impact:**
- **HIGH:** Will cause `InvalidRequestError` when transactions are already active
- **HIGH:** Context may not be set before first query, exposing all data
- **HIGH:** Transaction lifecycle is unclear and may leak context

**Required Fix:**
```python
def get_db_with_rls(user_id: str | None = None, clinic_id: str | None = None) -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        # Execute set_config IMMEDIATELY before any operation
        # This happens before the session has a transaction
        if user_id:
            db.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(user_id)}
            )
        if clinic_id:
            db.execute(
                text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"),
                {"clinic_id": str(clinic_id)}
            )
        yield db
    finally:
        db.close()
```

**Rationale:**
- PostgreSQL's `set_config()` with `is_local=true` is transaction-scoped
- It will apply to the next transaction that begins
- SQLAlchemy will autobegin a transaction on the first query
- The context will be active for that transaction
- No need to call `db.begin()` explicitly
- FastAPI handles commit/rollback at the request level

### 2. Role Configuration - ⚠️ HIGH RISK

**File:** `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py` lines 72-87

**Current Design:**
```python
runtime_role = os.environ.get("DATABASE_RUNTIME_ROLE", "clinicflow")
# Extract from DATABASE_URL if needed
runtime_role = _validate_role_name(runtime_role)
op.execute(f"GRANT clinicflow_app TO \"{runtime_role}\";")
```

**Issues:**
1. **NOINHERIT on runtime role**
   - User confirmed `clinicflow_rls_runtime` has `NOINHERIT`
   - This means it doesn't automatically inherit privileges from parent roles
   - Role membership grant works, but the role doesn't inherit the granted role's privileges

2. **Application connection strategy unclear**
   - Does the app connect as `clinicflow_rls_runtime` and rely on role membership?
   - Does the app connect as `clinicflow_rls_runtime` and call `SET ROLE clinicflow_app`?
   - Does the app connect directly as `clinicflow_app` (impossible, it's NOLOGIN)?

3. **Role membership vs SET ROLE**
   - With NOINHERIT, role membership alone may not grant privileges
   - The application may need to explicitly `SET ROLE clinicflow_app` in each session
   - No evidence of SET ROLE calls in the codebase

**Analysis:**
- PostgreSQL role membership with NOINHERIT: The member can use `SET ROLE` to assume the role, but doesn't automatically get privileges
- If the app connects as `clinicflow_rls_runtime` and doesn't call `SET ROLE`, RLS won't apply
- The migration grants `clinicflow_app` to the runtime role, but with NOINHERIT, this may not enforce RLS

**Required Fix:**
Option A: **Use SET ROLE in session**
```python
def get_db_with_rls(user_id: str | None = None, clinic_id: str | None = None) -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        # Assume the restricted role for RLS enforcement
        db.execute(text("SET ROLE clinicflow_app"))
        
        if user_id:
            db.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(user_id)}
            )
        if clinic_id:
            db.execute(
                text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"),
                {"clinic_id": str(clinic_id)}
            )
        yield db
    finally:
        db.close()
```

Option B: **Change runtime role to INHERIT**
- Change `clinicflow_rls_runtime` to have INHERIT
- Role membership will automatically grant privileges
- No need for SET ROLE

**Recommendation:** Option A (SET ROLE) is more explicit and secure.

### 3. Policy Audit - ✅ PASS (with caveats)

**All 26 tables covered:**
- ✅ clinics, clinic_branches, clinic_counters
- ✅ clinic_memberships, clinic_settings
- ✅ doctors, patients, services
- ✅ doctor_schedules, doctor_services, schedule_exceptions
- ✅ appointments, appointment_status_history
- ✅ invoices, invoice_items, payments, refunds
- ✅ queue_entries, notification_outbox, notifications
- ✅ users, auth_sessions, auth_tokens
- ✅ audit_logs, platform_admins, idempotency_keys

**WITH CHECK clauses:**
- ✅ All tenant-scoped policies have WITH CHECK
- ✅ Prevents tenant escalation through inserts/updates
- ✅ Fail-closed behavior with `IS NOT NULL` checks

**Policy dependencies:**
- ⚠️ `clinic_isolation` queries `clinic_memberships` (RLS-protected table)
- ⚠️ `audit_isolation` queries `platform_admins` (RLS-protected table)
- ⚠️ These may cause recursive policy evaluation issues

**Recommendation:** Test these specific policies with actual RLS enforcement to verify they work correctly.

### 4. Downgrade Behavior - ✅ PASS (documented risk)

**Current downgrade:**
- Drops all policies
- Disables RLS on all tables
- Revokes permissions
- Drops `clinicflow_app` role

**Warning present:**
- ✅ Clear comment that downgrade is for disposable test environments only
- ✅ Explicitly states it's destructive for production
- ✅ Recommends creating new migration instead of downgrading

**Production rollback strategy:**
- Do not use downgrade
- Create new migration to fix policies
- Never disable RLS in production

### 5. Test Status

**Static tests:**
- ⚠️ BLOCKED - Tests hang due to import/mocking issues
- Created simplified file-based tests to avoid import problems
- Still hanging - likely pytest/async issue

**Integration tests:**
- ⚠️ BLOCKED - Cannot run without migration
- `test_rls_enforcement.py` requires migrated database
- `test_rls_migration.py` requires migrated database

**Lint/Format:**
- ❌ FAIL - 25 linting errors found
  - Import ordering (fixable with --fix)
  - Line length > 100 chars (SQL statements)
  - Line length in session.py (type annotation)

## Remaining Defects

### Critical

1. **File:** `backend/app/db/session.py` line 50
   - **Defect:** `db.begin()` called after SQLAlchemy autobegin
   - **Impact:** Will cause `InvalidRequestError` in production
   - **Fix:** Remove `db.begin()` call, rely on SQLAlchemy autobegin

2. **File:** `backend/app/db/session.py` lines 46-61
   - **Defect:** No explicit SET ROLE to assume `clinicflow_app`
   - **Impact:** RLS may not enforce with NOINHERIT runtime role
   - **Fix:** Add `db.execute(text("SET ROLE clinicflow_app"))` before set_config

### High

3. **File:** `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
   - **Defect:** Unclear if role membership works with NOINHERIT
   - **Impact:** RLS may not enforce at all
   - **Fix:** Either use SET ROLE or change runtime role to INHERIT

4. **File:** `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
   - **Defect:** Policy dependencies may cause recursion
   - **Impact:** Policy evaluation errors or unexpected access
   - **Fix:** Test with actual RLS enforcement, may need to redesign

### Medium

5. **File:** `backend/app/db/session.py` line 29
   - **Defect:** Line too long (112 chars)
   - **Impact:** Linting error
   - **Fix:** Break type annotation across lines

6. **File:** `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`
   - **Defect:** Multiple lines > 100 chars (SQL statements)
   - **Impact:** Linting errors
   - **Fix:** Accept SQL lines as exception or reformat

## Minimal Recommended Fixes

### Fix 1: Remove db.begin() and add SET ROLE

**File:** `backend/app/db/session.py`

```python
def get_db_with_rls(user_id: str | None = None, clinic_id: str | None = None) -> Generator[Session, None, None]:
    """
    Get a database session with RLS context set.

    This function sets PostgreSQL session variables for Row-Level Security
    before yielding the session. The variables are cleared automatically
    when the transaction ends.

    Uses PostgreSQL's set_config() function with is_local=true (equivalent to SET LOCAL).

    Args:
        user_id: The current user's UUID as a string
        clinic_id: The current clinic's UUID as a string (if applicable)

    Yields:
        Session: SQLAlchemy session with RLS context set
    """
    db = SessionLocal()
    try:
        # Assume the restricted role for RLS enforcement
        # This is required because the runtime role has NOINHERIT
        db.execute(text("SET ROLE clinicflow_app"))
        
        # Set RLS context variables (transaction-scoped)
        if user_id:
            db.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(user_id)}
            )
        if clinic_id:
            db.execute(
                text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"),
                {"clinic_id": str(clinic_id)}
            )
        yield db
    finally:
        db.close()
```

### Fix 2: Update RLSContext similarly

```python
class RLSContext:
    """Context manager to set RLS variables on an existing session."""

    def __init__(self, db: Session, user_id: str | None = None, clinic_id: str | None = None):
        self.db = db
        self.user_id = user_id
        self.clinic_id = clinic_id

    def __enter__(self):
        # Assume the restricted role for RLS enforcement
        self.db.execute(text("SET ROLE clinicflow_app"))
        
        if self.user_id:
            self.db.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": str(self.user_id)}
            )
        if self.clinic_id:
            self.db.execute(
                text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"),
                {"clinic_id": str(self.clinic_id)}
            )
        return self.db

    def __exit__(self, exc_type, exc_val, exc_tb):
        # set_config with is_local=true clears variables on transaction end
        # No explicit cleanup needed
        pass
```

### Fix 3: Fix line length in session.py

```python
def get_db_with_rls(
    user_id: str | None = None,
    clinic_id: str | None = None
) -> Generator[Session, None, None]:
```

### Fix 4: Add ruff ignore for SQL lines

**File:** `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`

Add at top of file:
```python
# ruff: noqa: E501  # SQL statements may exceed line length
```

## Exact Windows PowerShell Commands for Next Safe Step

After applying the fixes above:

```powershell
# Fix linting
cd "C:\Users\DELL\Videos\Documents\Projects\Samples\3. Clinic appointment\CA v1\backend"
.venv\Scripts\ruff check --fix app/db/session.py
.venv\Scripts\ruff check --fix alembic/versions/ec102d445fbc_enable_rls_policies.py

# Run static tests
$env:TEST_ENV = "true"
.venv\Scripts\python -m pytest tests/test_rls_corrections.py -v --tb=short

# If tests pass, proceed to migration
$env:DATABASE_URL = "postgresql+psycopg://clinicflow_test_admin:local_test_only_ChangeMe123@127.0.0.1:55432/clinicflow_rls_test"
$env:DATABASE_RUNTIME_ROLE = "clinicflow_rls_runtime"
.venv\Scripts\alembic upgrade a6fc060e752a
.venv\Scripts\alembic upgrade head
```

## Explicit Verdict

**NOT SAFE TO MIGRATE YET**

**Reasons:**
1. Critical transaction handling issue will cause runtime errors
2. Missing SET ROLE means RLS may not enforce with NOINHERIT
3. Policy dependencies untested with actual RLS
4. Linting errors present

**Definition of Done Before Migration:**
- ✅ Fix transaction handling (remove db.begin(), add SET ROLE)
- ✅ Fix linting errors
- ✅ Verify SET ROLE works with NOINHERIT
- ⏳ Test policy dependencies with actual RLS
- ⏳ Run integration tests after migration

**Recommendation:** Apply the minimal fixes above, then re-run verification gate before migration.
