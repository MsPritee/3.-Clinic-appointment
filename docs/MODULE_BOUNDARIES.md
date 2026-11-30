# ClinicFlow — Module Boundaries

**Status:** DRAFT — scaffold created 2026-11-25 (task `CF-DOC-0-01`)
**Source:** `ClinicFlow_Evolution_Blueprint.md` §8, adapted.
**Purpose:** Single reference for what each module owns and must not own. Code must respect these boundaries; PRs that violate them require documented justification.

---

## Boundary table

| Module | Owns | Must NOT own |
|---|---|---|
| Clinic website (external) | Presentation, patient input, branding | Appointment truth, payment verification, authorization |
| Public API | Public clinic data, availability, booking boundary | Unrestricted patient/staff data |
| Identity / access | Authentication, sessions, roles, permissions | Clinic business records |
| Tenancy | Clinic resolution, membership, tenant context | Frontend-only tenant selection |
| Booking | Appointment creation and lifecycle | Payment-provider truth |
| Queue | Token and queue lifecycle | Appointment financial state |
| Billing | Patient payment records, verification, receipts | ClinicFlow subscription entitlements (unless explicitly separated) |
| Notifications (future) | Routing, consent, delivery tracking | Appointment source of truth |
| Subscriptions (future) | ClinicFlow plans and entitlements | Patient appointment payments |
| Audit | Traceable security/business actions | Unrestricted patient data replication |
| Reports | Authorized aggregation and exports | Bypassing tenant authorization |

## Enforcement

- Each module should live under `backend/app/modules/<name>/` with sub-packages: `api/`, `service/`, `repo/`, `schemas/`, `models/` (target; current code is flat under `app/services/` etc.).
- Cross-module calls go through the owning module's service interface, never direct DB access to another module's tables.
- Tenant context (`clinic_id`) and identity (`user_id`) are injected by dependencies, not read from request body.
- Public (anonymous) paths resolve tenant via trusted server-side config only.

## Current vs target

| Concern | Current (as built) | Target |
|---|---|---|
| Service layout | Flat `app/services/*.py` | `app/modules/<name>/` packages |
| Repository layer | None; queries in services/routers | `repo/` per module |
| Tenant context | `services/tenancy.py` + session GUCs | Dependency `get_clinic_context` reused everywhere |
| Auth | Single `services/auth.py` | Split: credentials, sessions, tokens, registration |

## Migration plan (not yet authorized)

1. Document current module → file mapping (see `CURRENT_IMPLEMENTATION_BASELINE.md`).
2. Introduce `app/modules/` packages incrementally, moving one module at a time, with tests green at each step.
3. Keep flat modules as shims during transition to avoid breaking imports.
4. Remove shims only after all callers migrated and tests pass.

## Review checklist for PRs touching module boundaries

- [ ] Does the change respect the owns/must-not-own table?
- [ ] Are cross-module DB accesses going through the owning service?
- [ ] Is tenant context resolved server-side?
- [ ] Are new tables assigned to a module owner?
- [ ] Is the change reflected in this document?