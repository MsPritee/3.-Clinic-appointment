# Phase 2.1B: Endpoint Coverage Matrix

## Overview
This document audits all API endpoints and their database dependencies to identify which ones need RLS-enabled sessions.

## Database Dependencies

### Current Dependencies
- `get_db` - Regular database session (no RLS context)
- `get_db_with_rls_context` - RLS-enabled session (sets PostgreSQL session variables)

### RLS Context Sources
- `user_id` - From JWT token (authenticated, never from headers)
- `clinic_id` - From URL path (validated by membership check, never from headers)

## Endpoint Coverage Matrix

### Tenant-Scoped Endpoints (Require RLS)

#### Appointments (`/api/v1/clinics/{clinic_id}/appointments`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| /appointments | GET | get_db | YES | HIGH |
| /appointments | POST | get_db | YES | HIGH |
| /appointments/walk-in | POST | get_db | YES | HIGH |
| /appointments/{id} | GET | get_db | YES | HIGH |
| /appointments/{id}/reschedule | POST | get_db | YES | HIGH |
| /appointments/{id}/cancel | POST | get_db | YES | HIGH |
| /appointments/{id}/status/{action} | POST | get_db | YES | HIGH |
| /patients/{id}/appointments | GET | get_db | YES | HIGH |

**Tables Accessed:** appointments, appointment_status_history, patients, doctors, services, queue_entries
**Risk:** HIGH - Cross-clinic data exposure

#### Catalog (`/api/v1/clinics/{clinic_id}/...`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| /services | GET | get_db | YES | HIGH |
| /services | POST | get_db | YES | HIGH |
| /services/{id} | PATCH | get_db | YES | HIGH |
| /doctors | GET | get_db | YES | HIGH |
| /doctors | POST | get_db | YES | HIGH |
| /doctors/{id} | PATCH | get_db | YES | HIGH |
| /doctors/{id} | DELETE | get_db | YES | HIGH |
| /patients | GET | get_db | YES | HIGH |
| /patients | POST | get_db | YES | HIGH |
| /patients/{id} | GET | get_db | YES | HIGH |
| /patients/{id} | PATCH | get_db | YES | HIGH |
| /schedules | GET | get_db | YES | HIGH |
| /schedules | POST | get_db | YES | HIGH |
| /schedules/{id} | DELETE | get_db | YES | HIGH |
| /schedule-exceptions | GET | get_db | YES | HIGH |
| /schedule-exceptions | POST | get_db | YES | HIGH |

**Tables Accessed:** services, doctors, patients, doctor_services, doctor_schedules, schedule_exceptions, users, clinic_memberships
**Risk:** HIGH - Cross-clinic data exposure

#### Billing (`/api/v1/clinics/{clinic_id}/...`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| /invoices/{id} | GET | get_db | YES | HIGH |
| /invoices/{id}/payments | POST | get_db | YES | HIGH |
| /payments/{id}/refunds | POST | get_db | YES | HIGH |
| /payments | GET | get_db | YES | HIGH |

**Tables Accessed:** invoices, invoice_items, payments, refunds
**Risk:** HIGH - Financial data exposure

#### Clinic Management (`/api/v1/clinics/{clinic_id}/...`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| / | GET | get_db | YES | MEDIUM |
| / | PATCH | get_db | YES | MEDIUM |
| /settings | GET | get_db | YES | MEDIUM |
| /settings | PUT | get_db | YES | MEDIUM |
| /branches | GET | get_db | YES | MEDIUM |
| /branches | POST | get_db | YES | MEDIUM |
| /memberships | GET | get_db | YES | MEDIUM |
| /staff | POST | get_db | YES | MEDIUM |
| /memberships/{id} | PATCH | get_db | YES | MEDIUM |

**Tables Accessed:** clinics, clinic_settings, clinic_branches, clinic_memberships, users, doctors, doctor_services
**Risk:** MEDIUM - Clinic configuration data

#### Queue (`/api/v1/clinics/{clinic_id}/queue`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| /queue | GET | get_db | YES | HIGH |
| /queue/{id}/{action} | POST | get_db | YES | HIGH |

**Tables Accessed:** queue_entries, appointments
**Risk:** HIGH - Queue operations

#### Reports (`/api/v1/clinics/{clinic_id}/reports/...`)
| Endpoint | Method | Current Dependency | Needs RLS | Priority |
|----------|--------|-------------------|----------|----------|
| /overview | GET | get_db | YES | MEDIUM |
| /appointments | GET | get_db | YES | MEDIUM |
| /revenue | GET | get_db | YES | MEDIUM |
| /utilization | GET | get_db | YES | MEDIUM |

**Tables Accessed:** appointments, invoices, payments, doctors, patients
**Risk:** MEDIUM - Report data aggregation

### Non-Tenant-Scoped Endpoints (No RLS Needed)

#### Authentication (`/api/v1/auth`)
| Endpoint | Method | Current Dependency | Needs RLS | Reason |
|----------|--------|-------------------|----------|--------|
| /login | POST | get_db | NO | Authentication |
| /refresh | POST | get_db | NO | Authentication |
| /logout | POST | get_db | NO | Authentication |
| /forgot-password | POST | get_db | NO | Password reset |
| /reset-password | POST | get_db | NO | Password reset |

**Tables Accessed:** users, auth_sessions, auth_tokens, clinic_memberships
**Reason:** User-level operations, not tenant-scoped

#### Health (`/api/v1/health`)
| Endpoint | Method | Current Dependency | Needs RLS | Reason |
|----------|--------|-------------------|----------|--------|
| /health | GET | None | NO | Health check |
| /ready | GET | None | NO | Health check |

**Tables Accessed:** None
**Reason:** System health checks

#### Public (`/api/v1/public`)
| Endpoint | Method | Current Dependency | Needs RLS | Reason |
|----------|--------|-------------------|----------|--------|
| /clinics/{slug}/availability | GET | get_db | NO | Public read-only |
| /clinics/{slug}/services | GET | get_db | NO | Public read-only |

**Tables Accessed:** clinics, doctors, services, doctor_schedules
**Reason:** Public read-only access (no sensitive data)

#### Platform Admin (`/api/v1/platform`)
| Endpoint | Method | Current Dependency | Needs RLS | Reason |
|----------|--------|-------------------|----------|--------|
| /clinics | GET | get_db | NO | Platform admin |
| /stats | GET | get_db | NO | Platform admin |
| /clinics/{id}/status | PATCH | get_db | NO | Platform admin |

**Tables Accessed:** All tables (platform admin has access)
**Reason:** Platform admin operations explicitly bypass RLS for legitimate admin access

## Summary

### Endpoints Requiring RLS Updates: 45

**High Priority (30 endpoints):**
- Appointments: 8 endpoints
- Catalog: 15 endpoints
- Billing: 4 endpoints
- Queue: 2 endpoints

**Medium Priority (15 endpoints):**
- Clinic Management: 8 endpoints
- Reports: 4 endpoints

### Endpoints NOT Requiring RLS: 13

**Authentication:** 5 endpoints
**Health:** 2 endpoints
**Public:** 2 endpoints
**Platform Admin:** 3 endpoints

**Total Endpoints:** 58
**Total Requiring RLS:** 45 (78%)
**Total Not Requiring RLS:** 13 (22%)

## Update Strategy

### Phase 1: High Priority Endpoints (30 endpoints)
1. Update `appointments.py` - Replace `get_db` with `get_db_with_rls_context`
2. Update `catalog.py` - Replace `get_db` with `get_db_with_rls_context`
3. Update `billing.py` - Replace `get_db` with `get_db_with_rls_context`
4. Update `queue.py` - Replace `get_db` with `get_db_with_rls_context`

### Phase 2: Medium Priority Endpoints (15 endpoints)
1. Update `clinic.py` - Replace `get_db` with `get_db_with_rls_context`
2. Update `reports.py` - Replace `get_db` with `get_db_with_rls_context`

### No Updates Needed
- `auth.py` - Keep `get_db`
- `health.py` - No database dependency
- `public.py` - Keep `get_db` (public read-only)
- `platform.py` - Keep `get_db` (platform admin bypass)

## Security Boundary Audit

### Clinic ID Validation
**Current Implementation:**
- Clinic ID extracted from URL path by `RLSContextMiddleware`
- Stored in `request.state.clinic_id`
- Used by `get_clinic_context()` to verify membership
- `get_clinic_context()` checks user is member of clinic before returning context

**Security Concern:**
- Middleware extracts clinic_id from path BEFORE authentication
- If endpoint doesn't use `get_clinic_context()`, clinic_id could be used without validation
- RLS context could be set for unauthorized clinic if endpoint doesn't check membership

**Mitigation:**
- `get_clinic_context()` always validates membership
- Endpoints must use `get_clinic_context()` to get validated context
- RLS context should only be set AFTER membership validation

**Recommendation:**
- Move clinic_id extraction to `get_clinic_context()` dependency
- Remove from middleware (or use only for logging)
- Ensure RLS context is set only after membership validation

### User ID Validation
**Current Implementation:**
- User ID extracted from JWT token in `get_current_user()`
- Stored in `request.state.user_id`
- Always authenticated (JWT signature verified)

**Security Concern:**
- None - User ID is from authenticated JWT

### Platform Admin Operations
**Current Implementation:**
- Platform admin checks in RLS policies
- `EXISTS (SELECT 1 FROM platform_admins WHERE user_id = app.current_user_id())`

**Security Concern:**
- Platform admin bypass is intentional for legitimate operations
- Must ensure platform admin is explicitly authorized for each operation

**Audit Required:**
- Verify all platform admin endpoints use `get_platform_admin()` dependency
- Ensure no accidental RLS bypass for non-admin operations

### Fail-Closed Behavior
**Current Implementation:**
- All tenant-scoped policies include `IS NOT NULL` checks
- Missing context returns 0 rows, not all rows

**Security Concern:**
- None - Fail-closed is correctly implemented

### Database Role Security
**Current Implementation:**
- Migration creates `clinicflow_app` restricted role
- Application currently uses `clinicflow` role
- `clinicflow` may have table ownership or BYPASSRLS

**Security Concern:**
- HIGH - Application may bypass RLS if using table owner role
- Need to configure application to use `clinicflow_app` role

**Resolution Required:**
- Update database URL to use `clinicflow_app` role
- Verify `clinicflow_app` does not own tables
- Verify `clinicflow_app` does not have BYPASSRLS

## Transaction Handling Audit

### SET LOCAL Usage
**Current Implementation:**
- `get_db_with_rls()` uses `SET LOCAL` for context variables
- Variables cleared automatically on transaction end
- Context manager in `session.py` handles cleanup

**Security Concern:**
- None - Transaction-scoped isolation is correct

### Transaction Boundaries
**Current Implementation:**
- Each request gets its own session from pool
- Session is yielded to endpoint
- Endpoint may commit/rollback
- Session is closed after request

**Security Concern:**
- Need to verify RLS context is set BEFORE first query
- Need to verify context survives commit/rollback
- Need to verify connection pool reuse doesn't leak context

**Test Required:**
- Test with explicit commit/rollback in endpoint
- Test multiple requests using same connection
- Verify context isolation

## Remaining Risks

### Risk 1: Endpoint Dependencies Not Updated
**Severity:** HIGH
**Description:** 45 endpoints still use `get_db` instead of `get_db_with_rls_context`
**Impact:** RLS context not set for tenant-scoped operations
**Mitigation:** Update all tenant-scoped endpoints to use RLS dependency
**Status:** BLOCKING - Must complete before production

### Risk 2: Clinic ID Extracted Before Authentication
**Severity:** MEDIUM
**Description:** Middleware extracts clinic_id before JWT validation
**Impact:** Could lead to unauthorized context if endpoint doesn't validate membership
**Mitigation:** Move extraction to `get_clinic_context()` or add validation check
**Status:** NEEDS REVIEW

### Risk 3: Database Role Not Configured
**Severity:** HIGH
**Description:** Application may use table owner role that bypasses RLS
**Impact:** RLS policies ineffective
**Mitigation:** Configure application to use `clinicflow_app` role
**Status:** BLOCKING - Must complete before production

### Risk 4: Transaction Handling Not Tested
**Severity:** MEDIUM
**Description:** RLS context behavior with commit/rollback not tested
**Impact:** Context may leak or be lost
**Mitigation:** Add transaction tests
**Status:** NEEDS TESTING

## Next Steps

1. **Update Endpoint Dependencies** (BLOCKING)
   - Update 45 tenant-scoped endpoints to use `get_db_with_rls_context`
   - Priority: High → Medium

2. **Fix Clinic ID Extraction** (RECOMMENDED)
   - Move clinic_id extraction to `get_clinic_context()`
   - Add validation before setting RLS context

3. **Configure Database Role** (BLOCKING)
   - Update application to use `clinicflow_app` role
   - Verify role permissions

4. **Add Transaction Tests** (RECOMMENDED)
   - Test RLS context with commit/rollback
   - Test connection pool reuse

5. **Staging Validation** (BLOCKING)
   - Run all tests with RLS enabled
   - Verify cross-clinic isolation
   - Performance testing
