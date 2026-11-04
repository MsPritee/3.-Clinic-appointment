# NEGATIVE_CROSS_TENANT_TEST_PLAN

## Preconditions
- Disposable Postgres (local) with schema migrated to head (ec102d445fbc). RLS enabled. Functions app.current_user_id()/app.current_clinic_id() exist.
- Two clinics (A, B), users/memberships in each, test data (patients, appointments, invoices, payments, queue entries).
- App running as role granted clinicflow_app (restricted). Have privileged role for setup only.

## Cases
| Case | Setup | Action | Expected |
|------|-------|--------|----------|
| NULL context - read | No app.current_clinic_id/user set, clinicflow_app | SELECT from patients/appointments/invoices | 0 rows (fail-closed) |
| NULL context - write | No context | INSERT into patients with clinic_id=A | Blocked by WITH CHECK / no rows affected or policy violation |
| Cross-tenant read patient | Context set to clinic A | SELECT patient from clinic B by id | 0 rows / not found |
| Cross-tenant write patient | Context set to clinic A | UPDATE patient belonging to clinic B | 0 rows affected / blocked |
| Cross-tenant delete appointment | Context set to clinic A | DELETE appointment from clinic B | 0 rows affected / blocked |
| Cross-tenant payment access | Context set to clinic A | SELECT payment from clinic B invoice | 0 rows |
| Cross-tenant queue | Context set to clinic A | Access queue entry from clinic B | 0 rows |
| Cross-tenant report data | Context set to clinic A | Query aggregated data spanning clinics | Only clinic A data |
| Membership bypass attempt | User not member of clinic B, context forged to clinic B | Access clinic B resources | Blocked (no membership + RLS) |
| Users table isolation | Context set for user U1 | SELECT users; UPDATE other user | Only U1 visible/updatable |
| Platform admin scope | Platform admin context | Verify platform_admins policy restricts to self; platform data access via separate path | As designed |

## Execution notes
- Use transactions with SET LOCAL/set_config. Test with both session.py path (set_config + begin) and direct SQL.
- Verify with EXPLAIN/row counts.
- Run as clinicflow_app role to confirm enforcement.
