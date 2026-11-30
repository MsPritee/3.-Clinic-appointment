# 02 — Public Booking Database Security Boundary (current vs target, PROPOSED design)

Status: current-state statements CONFIRMED from source/migrations; target design PROPOSED only. No roles, grants, functions or policies were changed.

---

## 1. Current boundary (CONFIRMED)

- Public routes use `get_anonymous_request_db()` (`deps.py:244-251`) → plain `create_request_session()` with **no token, no ledger identity, no user GUC**.
- Tenant resolved by definer `app.public_clinic_profile(:slug)` (active clinics only, `tenancy.py:90-128`; function at `d9c2e4b17f60...py:259-286`) then `set_clinic_context(db, clinic.id)` (`tenancy.py:109`).
- Booking writes `Patient` and `Appointment` via normal services/ORM under that clinic GUC (`public.py:180-198`; `patients.py:68-139`; `booking.py:304-439`). Insert authorization is the clinic GUC + RLS `WITH CHECK`; there is no separate public credential.
- **No `clinicflow_public` role exists** in any migration; anonymous access relies on built-in `PUBLIC` EXECUTE for `app.begin_public_context` and `app.trusted_context_kind` (`f0a7c3b91e46:246,320`). `begin_public_context` is **never called** by application code.
- `app.begin_request_context` (used on authenticated paths) stores ledger rows `kind='user'`, `clinic_id=NULL` (`f0a7c3b91e46:155-174`); `begin_clinic_context` does not exist.
- Runtime role `clinicflow_rls_runtime` is NOBYPASSRLS and inherits `clinicflow_app` (`b1d4f6a90c72:78`; `ec102d445fbc:53-106`), with layered DML revokes. `clinicflow_definer` is BYPASSRLS, owns no tables, pinned `search_path` (`d9c2e4b17f60:602-610`; `f0a7c3b91e4b:60-72,89-140`).
- `clinic_isolation` prevents direct reads of `clinics` for anonymous callers, which is why the definer profile function exists (`ec102d445fbc:165-178`).
- Booking idempotency is DB-backed and safe across replicas (`booking.py:180-301,417-436`).

## 2. Expected boundary (from approved target design — PROPOSED)

From `SR02_PHASE0_SLICE_0_09.md:1435-1438,1446-1458` and `SR02_PHASE1_DESIGN_REMEDIATION_0_9B.md:1359-1389`:

1. **Zero-grant `clinicflow_public` role** — no direct table privileges on tenant tables; `LOGIN` for the anonymous API path, `NOBYPASSRLS`, no inheritance from `clinicflow_app`.
2. **Restricted public context** — `begin_public_context(clinic_id)` read-only, no access to users/staff/membership, patients, appointments, invoices, payments, queue, audit, sessions or ledger tables.
3. **Narrow definer write operation** (target F22): `SECURITY DEFINER`, owned by `clinicflow_definer`, pinned `search_path = pg_catalog, public`, `REVOKE ALL FROM PUBLIC`, `GRANT EXECUTE` only to the public role; every statement scoped to a server-validated `v_clinic_id`; writes `patients` + `appointments` under the exclusion constraint; maps `23P01 → 409`; writes audit without PII; uses `idempotency_keys FOR UPDATE`; returns only the minimal confirmation projection.
4. **Barriers**: public role has no table grants; restrictive `public_context_denied` policies; function projections only (`0_9B.md:1389`).
5. **Tenant identity from trusted server-side resolution** — never caller-set GUCs (`0_09.md:1438`).
6. **Minimal response** — exclude `patient`, `invoice`, `queue` and internal ids (`0_09.md:1431`).

## 3. Gap table

| Expected | Current | Gap | Priority |
|---|---|---|---|
| Zero-grant public role | None; anonymous uses runtime credential via `clinicflow_app` | MISMATCH | P1 |
| `begin_public_context` used | Function exists but unused | MISMATCH | P1 |
| Definer-only booking write | Direct ORM writes under GUC | MISMATCH | P1 |
| No direct table grants for anonymous | Runtime has broad grants (minus revokes) | MISMATCH | P1 |
| Minimal confirmation response | Full 46-field `AppointmentOut` | MISMATCH (covered by C1) | P1 |
| Server-side tenant validation | Definer active-clinic lookup + GUC | MATCH | — |
| DB idempotency/concurrency | Unique key + advisory lock + EXCLUDE | MATCH | — |
| No confirmed cross-clinic leak | Prior Req10 tests report denial; not re-run | PARTIALLY VERIFIED | — |

## 4. Proposed migration/implementation sequence (PROPOSED)

1. Restore disposable DB, capture catalog baseline (`pg_roles`, ACLs, `pg_proc` owner/search_path, policies), run existing suites.
2. Create role `clinicflow_public` with `NOBYPASSRLS`, no memberships, no table grants; `GRANT USAGE ON SCHEMA public` only if needed; configure a dedicated anonymous DSN (owner decision OD-03/OD-13).
3. Add restrictive public policies (`public_context_denied`) on tenant tables for the public role, and revoke `EXECUTE` on `begin_public_context`/`trusted_context_kind` from `PUBLIC`, granting only to the public role.
4. Implement `app.public_create_booking(...)` definer: inputs `p_clinic_id` (resolved server-side), doctor/service/start, patient name/phone/email, idempotency key; validates active clinic/doctor/service/slot; handles patient find-or-create with a lock on `(clinic, phone)`; inserts appointment under exclusion constraint; writes audit (no PII) and deduped outbox; returns a minimal projection; pinned search_path; `REVOKE ALL FROM PUBLIC`; `GRANT EXECUTE` to public role only.
5. Wire `get_anonymous_request_db` for public routes to the new credential and call `begin_public_context` for reads; booking route calls the definer. Keep old path behind a feature flag during verification.
6. Add the minimal `PublicBookingConfirmation` response (change C1) and update Sunrise (C2).
7. DB-backed tests: public role cannot SELECT tenant tables; forged clinic id rejected; cross-clinic slug cannot book; definer cannot write outside validated clinic; idempotent replay/mismatch; 23P01 → 409; no PII in response/audit/outbox; rollback on every failure path.
8. Remove the legacy direct-write path only after full green.

## 5. Risks and rollback

- **Risks:** wrong grants break all public booking; definer with overly broad inputs could write cross-clinic; stale ledger/public identity bleed (see `04_...`); breaking response contract for existing clients.
- **Rollback:** keep the old anonymous-session booking path behind a flag; role/grant/policy migrations must have explicit `downgrade()` restoring prior ACLs and policies; do not rely on no-op downgrades of `f0a7c3b91e45/46/4b`.
- **Verification blockers:** no live DB during this assessment (`:55432` no listener); all catalog-level claims require DB verification before migration.

## 6. Relationship to tracking

The tracking design (`03_...`) should use the same public credential/role pattern: anonymous verification through narrow definers that resolve the appointment server-side and never expose code hashes or token rows to the public role. Do not grant the public role direct SELECT on `appointments` for tracking purposes.
