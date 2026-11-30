# 04 — RLS and Trusted Identity Impact Assessment

All statements CONFIRMED from current migration/app source unless labelled otherwise. No DB connection was available (`:55432` has no listener), so runtime catalog state and live enforcement are NOT VERIFIED here.

---

## 1. Current state (verified from migration chain, head = `f0a7c3b91e4c`)

- **RLS enabled** on ~26 tenant tables (`ec102d445fbc_enable_rls_policies.py:110-160`) plus later `availability_impacts`/`notification_reads` (`f0a7c3b91e4c:55-67,173,192-194`). ~33 active policies; all tenant policies target `clinicflow_app`.
- **FORCE RLS: nowhere enabled**; newest migration explicitly sets `NO FORCE ROW LEVEL SECURITY` (`f0a7c3b91e4c:58`). Deferred by owner decision (Stage 5) — not scored as a current gap.
- **31 policies use `app.current_user_id()` / `app.current_clinic_id()` GUCs directly**; examples: `ec102d445fbc:186-187,471,546-548`, `b4e7c2a91d38:59,105`, `f0a7c3b91e4c:70-76`. Two policies are role-scoped auth-worker policies without GUCs (`f0a7c3b91e49:432-450`). No `CREATE POLICY` anywhere uses `app.trusted_*`.
- **Trusted getters exist** in `f0a7c3b91e46`: `app.begin_request_context` 83–185, `app.begin_public_context` 190–247, `app.trusted_user_id` 252–274, `app.trusted_clinic_id` 276–298, `app.trusted_context_kind` 300–321, `app.end_request_context` 326–344. All `SECURITY DEFINER`, owner `clinicflow_definer`, `search_path = pg_catalog, public` after `f0a7c3b91e4b:60-72,87`; REVOKE PUBLIC + narrow grants (except `begin_public_context` and `trusted_context_kind`, which are granted to `PUBLIC` at 246,320).
- **`app.begin_clinic_context` does not exist** (NOT IMPLEMENTED). `begin_request_context` always stores ledger row `kind='user'`, `clinic_id=NULL` (`f0a7c3b91e46:155-174`). `trusted_clinic_id()` accepts kinds `('user','clinic','public')` (289) but no clinic-kind rows are ever created by app code.
- **`begin_public_context` is never called by the application** (`public.py` uses `get_anonymous_request_db`, `deps.py:244-251`). Public tenant context is set by `get_public_clinic` via definer `app.public_clinic_profile` + `set_clinic_context` (`tenancy.py:90-128`).
- **`end_request_context` is never called by the application** — only migration/tests. `get_request_db` rolls back/closes in `finally` (`deps.py:148-155`), so GUCs are transaction-local, but ledger rows on the physical backend persist until the next delete-before-insert or 15-min expiry (`f0a7c3b91e46:173,237`).
- **Request flow:** strict v2 JWT + `cf_ctx` proof → `app.begin_request_context(sid, raw, nonce)` → `set_user_context` → `resolve_clinic` validates active membership → `set_clinic_context` (`deps.py:53-79,82-155,266-282`; `tenancy.py:141-200`). No HTTP input can set GUCs directly; a caller with the runtime DB credential or SQL injection could (`set_config`), and policies would trust it.
- **Pooled connections:** `set_config(..., true)` + `session.info` replay (`db/session.py:50-59,62-83`) prevent GUC leakage; prior test `test_request_context.py:539-599` asserts no leak (NOT re-run here). Ledger leakage differs and is untested at runtime.
- **Doctor/patient own-data:** no RLS predicates; app-layer checks only (`booking.py:77-99,783-799`, `patients.py:142-155`, `billing.py:70-79`, `tenancy.py:170-189`, `availability_ops.py:663`).
- **Roles:** `clinicflow_app` (NOLOGIN, inherited by runtime), `clinicflow_rls_runtime` (NOBYPASSRLS), `clinicflow_definer` (BYPASSRLS, owns no tables), `clinicflow_platform`, `clinicflow_auth`, `clinicflow_auth_worker` — all least-privilege with layered revokes and pinned definer `search_path`. **No zero-grant `clinicflow_public` role exists**; anonymous access uses built-in `PUBLIC` EXECUTE on two functions.

## 2. Why a naive GUC→getter swap is unsafe (CONFIRMED flow analysis)

1. `begin_request_context` stores `clinic_id=NULL`; no `begin_clinic_context` → all tenant policies would evaluate NULL and deny every staff operation.
2. Public routes never call `begin_public_context` → clinic profile/availability/booking would break under getter policies.
3. `end_request_context` is never called → pooled backends can retain stale ledger rows up to 15 minutes; after a flip, a request without its own ledger could inherit the prior identity.
4. Helper functions/definers (`is_active_clinic_admin` `b4e7c2a91d38:59`, `is_platform_admin`, audit inserts `d9c2e4b17f60:340,555`) still read GUCs → split authority.
5. `begin_public_context` / `trusted_context_kind` are executable by `PUBLIC` → low-privilege DB users can overwrite ledger rows for their backend (delete-before-insert).
6. Tenant worker has no ledger row (already failing) → outbox/reminders stay broken.
7. Existing tests conflict with a flip (`test_n7i_a_request_context.py:503-505` expects stale `search_path` including `app_private`; `test_request_context.py` DB fixture errors; `test_rls_enforcement.py` gated by `RLS_ENABLED`; `test_rls_corrections.py` by `TEST_ENV`).

## 3. Safe migration plan (PROPOSED — ordered, each with its own verification gate)

1. **Pre-flight:** restore disposable Postgres; run existing suites; repair stale test expectations; capture baseline catalog (`pg_policies`, `pg_proc` owners/search_path, role attributes/ACLs).
2. **Add `app.begin_clinic_context(p_clinic_id, p_nonce)`** (definer-owned, pinned search_path, REVOKE PUBLIC, narrow grants) validating active membership against the ledger user; call it from `resolve_clinic` after membership validation. Add an equivalent worker-context operation for outbox processing.
3. **Wire lifecycle:** `begin_public_context` in `get_public_clinic`; `end_request_context()` in `finally` of `get_request_db`, `get_platform_db`, `create_request_session`. Keep GUC dual-write throughout.
4. **DB-backed tests before flip:** forged GUC vs trusted getter; no-ledger → zero rows; cross-backend isolation; public context cannot read staff tables; worker context; expiry/cleanup; cross-clinic read/write/delete denial.
5. **Flip predicates (R4) in one migration:** replace GUC calls in all 31 policies **and** helper functions with `app.trusted_user_id()` / `app.trusted_clinic_id()`; preserve `IS NOT NULL` guards and WITH CHECK; provide verbatim downgrade (do not rely on no-op downgrades of `f0a7c3b91e45/46/4b`).
6. **Role/public hardening:** create zero-grant anonymous role; move EXECUTE on public functions off `PUBLIC`; consider kind-aware guards requiring `trusted_context_kind()='user'` for mutating policies.
7. **Worker fix:** validated tenant context or definer-only outbox access; DB-backed AF-15 tests; keep fail-closed gate but make it passable.
8. **Only after full green:** remove GUC dual-write.

## 4. Impact matrix

| Change | Login/refresh | Public booking | Staff APIs | Platform | Worker |
|---|---|---|---|---|---|
| begin_clinic_context | no change | no change | **depends on step 2** | no change | no change |
| begin_public_context wiring | no change | **depends on step 3** | no change | no change | no change |
| end_request_context | cleanup only | cleanup only | cleanup only | cleanup only | n/a |
| R4 policy flip | must re-verify session | must re-verify writes | must re-verify all tenant routes | must re-verify platform | fixed in step 7 |
| zero-grant public role | no change | **breaking if grants wrong** | no change | no change | no change |

## 5. Risk classification

- **P0-class architectural risk (no HTTP exploit confirmed):** enforcement trusts GUC values set by application code; anyone with runtime SQL execution could forge tenant identity. Trusted getters resist this but are unused.
- **P0-class migration hazard:** naive getter flip causes tenant-wide outage or stale-ledger identity bleed (§2).
- **P1:** missing `begin_clinic_context`; worker always fails closed; `PUBLIC` EXECUTE on context functions; GUC-reading helper functions; no FORCE RLS (deferred); runtime catalog state unverified.
- **P1 (test):** prior DB-backed attempts (`backend/_err.txt`, `_rc3.txt`, `_rc4.txt`) failed at `psycopg.errors.ConnectionTimeout` on `:55432`; those suites did not execute.

## 6. What requires a live DB

Actual `pg_policy` definitions after all migrations, function ACLs/owners/search_paths, role attributes (`BYPASSRLS`), real forged-GUC denial, pooled-connection ledger leakage, worker outbox processing, and cross-tenant negative tests. None were executed in this assessment.

## 7. Conclusion

The current design is **internally consistent at the app layer** (validated membership sets GUCs; RLS enforces clinic scope; prior tests report denial) but **not at the approved target boundary** (trusted getters inert, no public/worker/clinic ledger contexts, GUC-based policies). Migration must be staged with dual-write and DB-backed gates; it cannot be a single predicate substitution.
