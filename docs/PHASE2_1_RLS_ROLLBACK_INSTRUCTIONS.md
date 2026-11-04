# Phase 2.1: RLS Rollout and Rollback Instructions

## Overview
This document provides step-by-step instructions for safely rolling out PostgreSQL Row-Level Security (RLS) to production and rolling back if issues arise.

## Prerequisites

### Database Requirements
- PostgreSQL 17 or later
- Database administrator access (superuser privileges)
- Current database role: `clinicflow`
- Restricted role will be created: `clinicflow_app`

### Application Requirements
- Backend code updated with RLS middleware and dependencies
- Migration `ec102d445fbc_enable_rls_policies` available
- No application should be using superuser or table owner role

### Backup Requirements
- Full database backup taken before rollout
- Ability to restore from backup within 5 minutes
- Tested backup/restore procedure

## Staging Rollout

### Step 1: Prepare Staging Environment

```bash
# 1. Take a backup of staging database
pg_dump -U postgres -d clinicflow_staging > clinicflow_staging_pre_rls_$(date +%Y%m%d_%H%M%S).sql

# 2. Review the migration
cd backend
alembic show ec102d445fbc

# 3. Run the migration in staging
alembic upgrade ec102d445fbc
```

### Step 2: Verify RLS Is Enabled

```bash
# Connect to staging database
psql -U clinicflow -d clinicflow_staging

# Check RLS is enabled on tables
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;

# Expected: All tables should have rowsecurity = true

# Check policies exist
SELECT schemaname, tablename, policyname
FROM pg_policies
WHERE schemaname = 'public'
ORDER BY tablename;
```

### Step 3: Run RLS Tests

```bash
# Set environment variable to enable RLS tests
export RLS_ENABLED=true
export TEST_DATABASE_URL=postgresql+psycopg://clinicflow:clinicflow@localhost:5433/clinicflow_staging

# Run RLS enforcement tests
cd backend
.venv/Scripts/python -m pytest tests/test_rls_enforcement.py -v

# Expected: All tests should pass
```

### Step 4: Manual Verification

```bash
# Connect as clinicflow user
psql -U clinicflow -d clinicflow_staging

# Try to access data without setting context
SELECT COUNT(*) FROM patients;
# Expected: 0 (fail-closed behavior)

# Set context and try again
SET LOCAL app.current_user_id = '<user_id>';
SET LOCAL app.current_clinic_id = '<clinic_id>';
SELECT COUNT(*) FROM patients;
# Expected: Count of patients for that clinic
```

### Step 5: Application Smoke Test

```bash
# Start the application with RLS middleware enabled
# (The middleware is always enabled, but RLS only works if policies are active)

# Test core workflows:
# 1. User login
# 2. View patients
# 3. Create appointment
# 4. Process payment
# 5. Generate report

# All workflows should work normally
```

### Step 6: Monitor Performance

```sql
-- Check for performance impact
SELECT schemaname, tablename, n_tup_ins, n_tup_upd, n_tup_del
FROM pg_stat_user_tables
WHERE schemaname = 'public'
ORDER BY n_tup_ins DESC;

-- Monitor query performance
SELECT query, calls, total_time, mean_time
FROM pg_stat_statements
WHERE query LIKE '%patients%'
ORDER BY mean_time DESC
LIMIT 10;
```

## Production Rollout

### Step 1: Pre-Rollout Checklist

- [ ] Staging rollout completed successfully
- [ ] All RLS tests passing in staging
- [ ] Performance impact acceptable (< 10% slowdown)
- [ ] Full database backup taken
- [ ] Rollback procedure tested
- [ ] Team notified of rollout window
- [ ] Monitoring alerts configured
- [ ] On-call engineer available

### Step 2: Take Production Backup

```bash
# Take a full backup
pg_dump -U postgres -d clinicflow_prod > clinicflow_prod_pre_rls_$(date +%Y%m%d_%H%M%S).sql

# Verify backup integrity
pg_restore --list clinicflow_prod_pre_rls_*.sql > /dev/null
```

### Step 3: Apply Migration

```bash
# SSH into production server
ssh production-server

# Activate virtual environment
cd /opt/clinicflow/backend
source .venv/bin/activate

# Run migration
alembic upgrade ec102d445fbc

# Verify migration success
alembic current
# Expected: ec102d445fbc
```

### Step 4: Verify RLS in Production

```bash
# Connect to production database
psql -U clinicflow -d clinicflow_prod

# Check RLS status
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
AND tablename IN ('patients', 'appointments', 'invoices', 'payments');

# Expected: All should have rowsecurity = true
```

### Step 5: Application Verification

```bash
# Restart application (if needed)
sudo systemctl restart clinicflow-backend

# Check application logs
sudo journalctl -u clinicflow-backend -f

# Verify application is healthy
curl https://api.clinicflow.com/api/v1/health
# Expected: 200 OK
```

### Step 6: Monitor for Issues

```bash
# Monitor error rates
# Monitor response times
# Monitor database query performance
# Monitor for 403 Forbidden errors (may indicate RLS blocking legitimate access)
```

### Step 7: Full Smoke Test

Perform full smoke test of production:
1. User login
2. View appointments
3. Create new appointment
4. Update patient
5. Process payment
6. Generate report
7. Platform admin operations

All workflows should work normally.

## Rollback Procedure

### Immediate Rollback (Within 5 Minutes)

If critical issues are detected:

```bash
# SSH into production server
ssh production-server

# Activate virtual environment
cd /opt/clinicflow/backend
source .venv/bin/activate

# Rollback migration
alembic downgrade a6fc060e752a

# Restart application
sudo systemctl restart clinicflow-backend

# Verify rollback
alembic current
# Expected: a6fc060e752a
```

### Restore from Backup (If Migration Fails)

If migration fails and cannot be rolled back:

```bash
# Stop application
sudo systemctl stop clinicflow-backend

# Restore from backup
psql -U postgres -d clinicflow_prod < clinicflow_prod_pre_rls_*.sql

# Start application
sudo systemctl start clinicflow-backend

# Verify application health
curl https://api.clinicflow.com/api/v1/health
```

### Manual RLS Disablement (Emergency)

If RLS policies are causing issues but migration cannot be rolled back:

```bash
# Connect to database
psql -U postgres -d clinicflow_prod

# Disable RLS on all tables
ALTER TABLE clinics DISABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_branches DISABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_counters DISABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_memberships DISABLE ROW LEVEL SECURITY;
ALTER TABLE clinic_settings DISABLE ROW LEVEL SECURITY;
ALTER TABLE doctors DISABLE ROW LEVEL SECURITY;
ALTER TABLE patients DISABLE ROW LEVEL SECURITY;
ALTER TABLE services DISABLE ROW LEVEL SECURITY;
ALTER TABLE doctor_schedules DISABLE ROW LEVEL SECURITY;
ALTER TABLE doctor_services DISABLE ROW LEVEL SECURITY;
ALTER TABLE schedule_exceptions DISABLE ROW LEVEL SECURITY;
ALTER TABLE appointments DISABLE ROW LEVEL SECURITY;
ALTER TABLE appointment_status_history DISABLE ROW LEVEL SECURITY;
ALTER TABLE invoices DISABLE ROW LEVEL SECURITY;
ALTER TABLE invoice_items DISABLE ROW LEVEL SECURITY;
ALTER TABLE payments DISABLE ROW LEVEL SECURITY;
ALTER TABLE refunds DISABLE ROW LEVEL SECURITY;
ALTER TABLE queue_entries DISABLE ROW LEVEL SECURITY;
ALTER TABLE notification_outbox DISABLE ROW LEVEL SECURITY;
ALTER TABLE notifications DISABLE ROW LEVEL SECURITY;
ALTER TABLE users DISABLE ROW LEVEL SECURITY;
ALTER TABLE auth_sessions DISABLE ROW LEVEL SECURITY;
ALTER TABLE auth_tokens DISABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs DISABLE ROW LEVEL SECURITY;
ALTER TABLE platform_admins DISABLE ROW LEVEL SECURITY;
ALTER TABLE idempotency_keys DISABLE ROW LEVEL SECURITY;

# Restart application
sudo systemctl restart clinicflow-backend
```

## Rollback Verification

After rollback, verify:

```bash
# Check RLS is disabled
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
AND tablename IN ('patients', 'appointments');

# Expected: rowsecurity = false

# Test application workflows
# All workflows should work as before RLS
```

## Post-Rollout Monitoring

### Key Metrics to Monitor

1. **Error Rate**
   - Monitor for 403 Forbidden errors
   - Monitor for 500 Internal Server errors
   - Baseline: < 0.1% error rate

2. **Response Time**
   - Monitor API response times
   - Monitor database query times
   - Baseline: < 200ms p95

3. **Database Performance**
   - Monitor connection pool usage
   - Monitor query execution time
   - Monitor lock contention

4. **Business Metrics**
   - Appointment booking success rate
   - Payment processing success rate
   - User login success rate

### Alert Thresholds

- Error rate > 1%: Alert immediately
- Response time p95 > 500ms: Alert immediately
- Database connection pool > 80%: Alert immediately
- Any 500 errors: Alert immediately

## Troubleshooting

### Issue: Users Cannot Access Their Data

**Symptoms**: 403 Forbidden errors when accessing legitimate data

**Causes**:
1. RLS context not set correctly
2. User not a member of the clinic
3. Migration not applied correctly

**Solutions**:
1. Check application logs for RLS context errors
2. Verify user membership in clinic_memberships table
3. Verify RLS policies are enabled
4. Check database role permissions

### Issue: Performance Degradation

**Symptoms**: Slow response times after RLS enablement

**Causes**:
1. Missing indexes on clinic_id
2. Complex RLS policy queries
3. Connection pool exhaustion

**Solutions**:
1. Add indexes on clinic_id columns
2. Simplify RLS policies
3. Increase connection pool size
4. Consider materialized views for complex queries

### Issue: Platform Admin Cannot Access Data

**Symptoms**: Platform admin operations failing

**Causes**:
1. Platform admin check in RLS policy not working
2. User not in platform_admins table
3. RLS context not set for platform admin

**Solutions**:
1. Verify user is in platform_admins table
2. Check RLS policy for platform_admins
3. Ensure RLS context includes user_id

## Contact Information

### Emergency Contacts
- Database Administrator: [email]
- Backend Lead: [email]
- On-call Engineer: [phone]

### Documentation
- RLS Implementation: `docs/PHASE2_1_RLS_IMPLEMENTATION.md`
- Security Tests: `backend/tests/test_rls_enforcement.py`
- Migration: `backend/alembic/versions/ec102d445fbc_enable_rls_policies.py`

## Approval

- [ ] Staging rollout approved by: ________________ Date: _______
- [ ] Production rollout approved by: ________________ Date: _______
- [ ] Rollback procedure reviewed by: ________________ Date: _______
