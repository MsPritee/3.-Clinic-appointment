# DB_MIGRATIONS_AUDIT

## Migrations (alembic/versions/)
1. 39c3680c0c7_initial_schema.py - Initial schema (down_revision: None)
2. 6fc060e752a_add_rls_policies_and_restricted_role.py - Revises 39c3680c0c7; creates app schema and pp.current_user_id(), pp.current_clinic_id() functions. Does **NOT** enable RLS/policies. Notes production steps.
3. ec102d445fbc_enable_rls_policies.py - Revises 6fc060e752a; creates role clinicflow_app (if not exists), grants to runtime role (from env/DATABASE_URL), grants perms, validates all 26 tables exist, enables RLS on all, creates ~27 policies (clinic_isolation, branch/counter/membership/settings/doctor/patient/service/schedule/doctor_service/exception/appointment/history/invoice/invoice_item/payment/refund/queue/outbox/notification/users_read_self/users_update_self/session/token/audit/platform_admin/idempotency_scope). Downgrade drops policies, disables RLS, revokes, drops role (with warnings). Uses _validate_role_name, quote_ident style quoting for role grant.

## Heads
- Heads from files: ec102d445fbc is the latest (down_revision chain a39c3680c0c7 <- a6fc060e752a <- ec102d445fbc). Only one head evident.

## RLS-related
- Identified: 6fc060e752a, ec102d445fbc (as requested). Both inspected.

## Reversibility / Ordering
- Ordering correct (initial -> infra functions -> enable policies/role).
- ec102d445fbc downgrade: drops all policies, disables RLS on all tables, revokes permissions, revokes role grant, drops role clinicflow_app. Has explicit warnings it’s for disposable test environments only. Also validates role name on downgrade.
- 6fc060e752a downgrade drops functions and schema app with CASCADE.
- Potential concerns: downgrade of ec102d445fbc disables RLS entirely (destructive for tenant isolation); role creation/grants depend on env/runtime role detection and privileges (CREATEROLE/grants may fail in some setups).

## alembic.ini
- script_location = alembic, sqlalchemy.url points to postgres on 5433 in config (overridden by env/settings in env.py). env.py sets url from pp.core.config.settings.database_url replacing %%.

## Notes
- Migration ec102d445fbc is comprehensive and includes schema verification (checks all expected tables exist).
