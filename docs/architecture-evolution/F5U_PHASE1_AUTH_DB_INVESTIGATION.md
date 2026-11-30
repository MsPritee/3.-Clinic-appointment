# F5U Phase 1 — Authentication & Database Architecture Investigation

**Mode: READ-ONLY INVESTIGATION. No implementation, migration, database access, test execution, or Git mutation performed.**

Evidence labels: `CONFIRMED` (directly supported by repository evidence), `INFERRED` (reasonable interpretation, not directly established), `UNKNOWN` (cannot be established from repository evidence), `NOT APPLICABLE` (does not apply, with explanation).

## 1. Executive summary

`CONFIRMED` ClinicFlow is a self-contained FastAPI application. It signs its own HS256 JWT access tokens with a symmetric secret held in the application process; no external identity provider, issuer/audience configuration, JWKS, or asymmetric key exists. The database issues only opaque random session/reset tokens (hashes stored) and never signs a JWT.

`CONFIRMED` The runtime database role inherits broad `SELECT/INSERT/UPDATE/DELETE` on all public tenant tables from `ec102d445fbc:93-106`, with later targeted revocations. RLS policies constrain most tenant access, but the majority of them still authorize from caller-settable `app.current_*` GUCs; no `FORCE ROW LEVEL SECURITY` exists anywhere. Trusted getters protect only four auth-scoped policies at head.

`CONFIRMED` The frontend keeps the access token in a module-level JavaScript variable (memory), stores only a non-sensitive active-clinic id in `localStorage`, and relies on two HttpOnly cookies (`clinicflow_refresh`, `cf_ctx`) sent with `credentials: 'include'`.

`INFERRED` Because the application process holds both the JWT signing secret and the dedicated auth DB credentials, a full FastAPI compromise can mint end-to-end valid tokens for arbitrary users and read all clinic data. RLS and definer functions are meaningful controls against a *runtime DB-role* compromise, but not against full application-server compromise.

`CONFIRMED` No final F5U architecture is selected here. Function-only access, external-JWT DB verification, and signed `xid8` capabilities all have substantial blockers documented below.

## 2. Repository state and investigation scope

- `CONFIRMED` Repository root: `C:\Users\DELL\Videos\Documents\Project\New folder\New folder\Projects\on git\Samples\3. Clinic appointment\CA v1`. The harness-advertised working directory contains only `.pytest_cache` and is not the code repository.
- `CONFIRMED` Branch `main`, HEAD `6bb269f89923868b0564595c143c7f6b0c731d8d`.
- `CONFIRMED` `git status --short`: 167 lines total — 60 modified tracked files, 107 untracked files. This differs from earlier sessions (195-196 untracked); current state is recorded as-is with no assumption about cause.
- `CONFIRMED` Alembic head `b5c100000001` (`b5c100000001...py:24`; no migration declares it as `down_revision`). Chain ends `… → a23c00000001 → a22g10000001 → b5c100000001`.
- `CONFIRMED` Backend: FastAPI 0.115+/Starlette/SQLAlchemy 2.0/Alembic/psycopg 3/PyJWT 2.10/`pwdlib[argon2]` (`backend/pyproject.toml:6-19`). Frontend: React 18.3.1 + Vite 5.4.10 + TanStack Query 5, no axios/Redux/Zustand (`frontend/package.json:12-23`).
- Scope: authentication flow, token lifecycle, frontend handling, database access/RLS, function-only feasibility, external JWT feasibility, `xid8` capability feasibility, and two threat scenarios.

## 3. Actual authentication architecture

- `CONFIRMED` Login: `backend/app/api/v1/auth.py:69-91` (`POST /api/v1/auth/login`, HTTP 200): `authenticate()` → `create_session()` → `establish_response_context()` → `user_by_id()` → `access_token_for()` → set cookies → `build_auth_response()`.
- `CONFIRMED` Identity extraction: `backend/app/api/deps.py:53-79` `get_token_identity()` calls `decode_access_token()` and stores the decoded payload in `request.state.token_payload`.
- `CONFIRMED` Password verification happens **in the application**, not the database: `backend/app/core/security.py:8,12,31-39` uses `pwdlib.PasswordHash.recommended()` (argon2); called at `backend/app/services/auth.py:256`. `F1 auth_credential_for_login` (`d9c2e4b17f60:84-104`) is only a hash oracle.
- `CONFIRMED` No authentication middleware: `backend/app/main.py` uses dependency-based auth; `settings.validate_startup_secret()`/`validate_pooling_mode()` at `:26-27`; CORS at `:41-55`; generic request middleware at `:65-103`.
- `CONFIRMED` Protected-route dependency `get_request_db` (`deps.py:82-166`) requires the JWT payload's `sid`+`ctx` **plus** the `cf_ctx` cookie, then calls `app.begin_request_context` (`:130-133`) before any tenant query; fails closed with `AUTH_CONTEXT_REQUIRED` (`:123-126`).
- `CONFIRMED` Clinic authorization: `get_clinic_context` (`deps.py:283-299`) calls `resolve_clinic` (`backend/app/services/tenancy.py:147-218`), which verifies active membership (`:150-158`), sets the clinic GUC only after success (`:168`), and binds `begin_clinic_context` only after all checks pass (`:197-207`). Role checks in `require_roles` (`deps.py:311-320`).

## 4. Token issuer determination

| Question | Answer | Evidence |
|---|---|---|
| Who issues the end-user access token? | The FastAPI application itself. | `CONFIRMED` `security.py:42-75`, `jwt.encode(..., settings.secret_key, algorithm="HS256")` at `:74`; only production call site `services/auth.py:533-536`. |
| Does FastAPI sign the token itself? | Yes. | `CONFIRMED` PyJWT is the only JWT library (`pyproject.toml:16`); no DB signing. |
| External IdP involved? | No. | `CONFIRMED` Repo-wide grep found no OAuth/OIDC/JWKS/Auth0/Cognito/Keycloak/issuer/audience integration; only a diagram label in `ClinicFlow_Evolution_Blueprint.md:360` (INFERRED: illustrative, not implemented). |
| JWT or opaque? | Access token = JWT; refresh/reset/verify tokens = opaque CSPRNG strings (hashes stored). | `CONFIRMED` `security.py:63-74` vs `:122-127`; `models/identity.py:40,61`. |
| Algorithm | HS256 symmetric. | `CONFIRMED` `security.py:18`. |
| Key/secret source | `settings.secret_key` from app config; dev default at `config.py:76`; `.env.example:28`; startup validation rejects placeholders only in production (`config.py:96-123`). | `CONFIRMED` |
| Can compromised FastAPI mint tokens for arbitrary users? | **Yes.** The process holds the HS256 secret and can sign any `sub`/`sid`/`ctx`/`exp`. | `CONFIRMED` for signing. `INFERRED` for end-to-end validity: the same process also holds `DATABASE_AUTH_URL` (`config.py:58`) and can call F1/F9 to create a genuine session for any user (`d9c2e4b17f60:86-102`, `f0a7c3b91e45:93-172`), then supply matching `cf_ctx` and JWT. The DB-side proof requirement therefore protects against runtime-role compromise, not process compromise. |

`CONFIRMED` No `iss`/`aud` claims or validation exist (`security.py:63-74, 78-119`; repo-wide grep). JWT payload fields: `sub`, `type`, `iat`, `exp`, `jti`, `ver=2`, `sid`, `ctx` (SHA-256 of context proof).

## 5. Token lifecycle and revocation behavior

- `CONFIRMED` Access token TTL 15 minutes (`config.py:77`); refresh cookie 7 days (`config.py:78`, `deps.py:349-359`); `cf_ctx` cookie same 7-day max age (`deps.py:31-40`). Both cookies HttpOnly; `secure` from `settings.cookie_secure` (default False, `config.py:80`), `SameSite=lax` (`config.py:81`), origin check `require_trusted_origin` (`deps.py:342-346`).
- `CONFIRMED` Refresh: `auth.py:94-111` reads `clinicflow_refresh`, calls `rotate_session` (`services/auth.py:340-411`), rotates session and context and sets new cookies. F7 v2 (`f0a7c3b91e45:189-314`) detects reuse: if old session already revoked, it revokes the whole token family (`:254-266`).
- `CONFIRMED` Logout: `auth.py:114-121` calls `revoke_session` (`services/auth.py:414-433`) → `app.invalidate_request_contexts` + `app.auth_revoke_session` (`f0a7c3b91e45:321-343`), clears both cookies.
- `CONFIRMED` Password reset: F16 `auth_consume_reset_token` (`f0a7c3b91e47:281-396`) is single-use, invalidates siblings, updates hash, and calls `auth_revoke_all_sessions` (`:379-380`; F18 at `:163-200`), which revokes all sessions and deletes context rows.
- `CONFIRMED` User disable checks at login (`services/auth.py:259-260`), F9/F7 (`f0a7c3b91e45:138,234-242`), `begin_request_context` (`f0a7c3b91e46:125-131`), `begin_clinic_context` (`a20000000001:197-202`), and `user_by_id` (`services/auth.py:541-542`).
- `CONFIRMED` Membership revocation is checked in `resolve_clinic` (`tenancy.py:150-158`) and `begin_clinic_context` (`a20000000001:212-219`).

`INFERRED` Practical revocation latency: a revoked session or disabled user is denied at the **next request** because `begin_request_context` revalidates on every transaction. A revoked membership is denied at the next clinic resolution; an already-bound clinic ledger row may remain valid for its bounded TTL (≤5 minutes, `a20000000001:245-249`) for in-flight work. Previously issued access tokens cannot be used after the backing session/context is revoked even though their `exp` is still valid.

## 6. Frontend token handling

- `CONFIRMED` Access token: module-level JS variable `accessToken` in `frontend/src/lib/api.ts:6-8`, set via `setAccessToken` (`:24-30`); never in localStorage/sessionStorage/`document.cookie` (repo-wide grep).
- `CONFIRMED` Login response fields consumed: `access_token`, `user`, `clinics`, `is_platform_admin` (`AuthProvider.tsx:18-31`); no refresh token field exists in the frontend (`lib/types.ts:23-30`).
- `CONFIRMED` Authorization header: `Authorization: Bearer ${accessToken}` built per request in `api.ts:80-97`; `credentials: 'include'` at `:94` attaches both HttpOnly cookies.
- `CONFIRMED` Refresh: single-flight `refreshSession()` (`api.ts:36-55`) POSTs `/auth/refresh` with credentials only; 401 → refresh → single retry (`api.ts:99-109`); bootstrap on mount (`AuthProvider.tsx:41-51`); proactive refresh every 10 minutes (`AuthProvider.tsx:58-72`).
- `CONFIRMED` Logout: `AuthProvider.tsx:86-92` POSTs `/auth/logout` then clears in-memory state (`:33-39`); cookie deletion is server-side (`auth.py:114-121`). `localStorage['clinicflow.activeClinic']` persists a non-sensitive clinic id only (`AuthProvider.tsx:6,13-15,25-28,94-97`).
- `CONFIRMED` XSS exposure: any running script can read the in-memory token or hook `fetch`; HttpOnly cookies cannot be read via `document.cookie`, but can be used by injected requests. `cookie_secure=False` default and dev-disabled CSP (`config.py:80`, `.env.example:9-16`) are production hardening gaps (INFERRED risk, confirmed settings).

## 7. PostgreSQL access architecture

- `CONFIRMED` Engines in `backend/app/db/session.py`: runtime engine `:14-25` (`pool_pre_ping=True`, `pool_size=10`, `max_overflow=20`, `READ COMMITTED`, `hide_parameters=True`); `SessionLocal` `:309-315` (`RLSSession`, `autoflush=False`, `expire_on_commit=False`); platform engine `:331-366`; auth engine `:408-443`; auth-worker engine `:491-528`.
- `CONFIRMED` No public engine exists. `settings.database_public_url` is declared (`config.py:69-70`) but only used in tests; public routes use the runtime credential (`deps.py:261-268` → `session.py:604-635`; `api/v1/public.py:8,29+`, `api/v2/public.py:11,29`).
- `CONFIRMED` Context: GUCs `app.current_user_id`/`app.current_clinic_id` (`session.py:27-28`); `_set_local` uses transaction-local `set_config` (`:68-77`); `after_begin` hooks `_replay_rls_context` (`:265-271`) and `_reestablish_trusted_context` (`:274-306`); cleanup `end_trusted_context` (`:157-247`) with nonce-bound `app.end_request_contexts` (`a23b00000001:38-109`).
- `CONFIRMED` Transaction boundaries: routes/services commit; dependencies rollback/close (`session.py:590-601,604-635,638-660`). Mid-request commits common (`services/booking.py:437,511,581,672,765`; `billing.py:470`; `notifications.py:685,730`; etc.). Savepoints at `services/notifications.py:273,439` and `services/availability_ops.py:291,323`. Advisory locks at `booking.py:265-272` and `worker.py:67-71,97-101`.
- `CONFIRMED` Raw SQL against a protected table exists only in `backend/app/core/idempotency.py:57-65,92-115` (idempotency_keys, `SELECT … FOR UPDATE`/INSERT) using `get_db` with no RLS context. All other raw SQL is function calls, locks, diagnostics, or admin seeding.

**Important question — ordinary application database role capability (`CONFIRMED` unless noted):**
- Read protected tables directly: **Yes**, inherits full CRUD from `ec102d445fbc:93-106`, constrained by RLS and later revocations.
- Insert/modify protected records directly: **Yes** for ordinary tenant tables; exceptions: `platform_admins` no privileges, `auth_sessions`/`auth_tokens` no SELECT/DML, `users` SELECT+UPDATE only, `notifications` SELECT+INSERT only, `audit_logs` SELECT+INSERT only, `clinics` SELECT+UPDATE only.
- Set custom GUCs: **Yes** at SQL level — PostgreSQL custom `app.*` GUCs need no privilege; negative tests deliberately forge them (`test_a21c_auth_bootstrap.py:53`, `test_a22_group1_trusted_user_identity.py:82-83`). No DB-side whitelist.
- Call tenant-context functions with forged user/clinic IDs: **No for `begin_request_context`/`begin_clinic_context`** — they validate proof hashes, session/user/membership (evidence §3, §5). `INFERRED` cross-tenant consequence: because most head policies still read `app.current_clinic_id()`, arbitrary SQL with a forged clinic GUC can likely read other tenants' rows.
- Assume another role: **Only `clinicflow_app`** (its single membership, `ec102d445fbc:90`). Not `clinicflow_definer` (member of nothing, `d9c2e4b17f60:14-15`) nor auth/platform/worker/public.
- Bypass application-level authorization: `INFERRED` — RLS is the independent control, but it is GUC-based and not FORCEd, so arbitrary SQL under runtime can likely bypass tenant intent by setting GUCs.

## 8. Existing tenant authorization and RLS controls

- `CONFIRMED` 26 tables RLS-enabled in `ec102d445fbc:110-137,158-160`; two more in `f0a7c3b91e4c:57-58,144-194` (`availability_impacts`, `notification_reads`); two `app_private` ledger tables also enabled (`f0a7c3b91e45:75`, `f0a7c3b91e46:74`).
- `CONFIRMED` No `FORCE ROW LEVEL SECURITY` anywhere; explicit `NO FORCE` on the two M4 tables (`f0a7c3b91e4c:58`). Owners bypass RLS.
- `CONFIRMED` Policies: 26 base policies; `membership_isolation` replaced by four split policies (`b4e7c2a91d38:79-135`); `audit_isolation` now clinic-only (`c2e8b47f1a63:83-95`); four auth policies use `app.trusted_user_id()` (`a22g10000001:49-94`); two auth-worker policies on outbox (`f0a7c3b91e49:432-450`). `INFERRED` ~21 of 28 policies still use caller-settable clinic GUC.
- `CONFIRMED` Trusted getters: `trusted_user_id`/`trusted_clinic_id`/`trusted_context_kind` (`f0a7c3b91e46:252-321`), `trusted_staff_clinic_id` (`a20000000001:291-311`), `trusted_clinic_user_id` (`b5c100000001:34-56`); all definer-owned, pinned search_path, PUBLIC revoked where applicable.
- `CONFIRMED` Anomaly: `app.is_active_clinic_admin(uuid)` is SECURITY DEFINER but owned by the migration/admin role (`a21a00000001:28` states `CREATE OR REPLACE preserves the existing owner (clinicflow_test_admin)`), not `clinicflow_definer`.

## 9. Protected table access inventory

`CONFIRMED` Categories/count: 26 initial RLS tables (`a39c3680c0c7` + `ec102d445fbc:110-137`) + 2 M4 tables = 28 public-schema RLS tables; plus 2 private ledger tables = 30 RLS relations. The frequently cited "24 tenant tables" excludes `auth_sessions`, `auth_tokens`, `platform_admins`, and the two private ledgers (INFERRED from the enumerations).

Representative direct ORM access (all `backend/app/`):
- `api/v1/catalog.py:108,132,178,213,241,312,348,379,428-430,582,628,667,718` — filtered clinic queries + commits.
- `api/v1/clinic.py:199,239,263,274,323,348,362,376` — memberships, doctors, settings.
- `services/booking.py:53-70` chained `joinedload` over appointment→patient/doctor/service/branch/invoice→items/payments→refunds/queue_entry, `selectinload(status_history)`; `:239-301` idempotency; `:265-272` advisory lock; `:783-830` join-query.
- `services/billing.py:45-49` `with_for_update()`; `:56-62,180-194,416-425,490-505` deep joins.
- `services/availability_ops.py:183,291,323,598-599,661-665` savepoints + joins.
- `services/notifications.py:256,373,441,712` `pg_insert`, `:273,439` `begin_nested()`.
- `services/reports.py:50-116,157,214-226,291-334` aggregates.
- `services/idempotency.py:140,161-170,192`; `core/idempotency.py:57-65,92-115` raw SQL.
- `services/tenancy.py:88-116,150-207,223-274` membership/clinic/profile checks.
- `services/auth.py` uses definer functions on the dedicated auth engine throughout.
- `cli.py:72-73,79,94,385,893,927-937` admin/seed access.

## 10. Function-only feasibility

`CONFIRMED` Existing definer functions cover auth (F1-F25, K-07), context establishment/getters, public clinic catalog, and platform admin operations; all definer-owned except the noted `is_active_clinic_admin` anomaly; search_path pinned at head (`f0a7c3b91e4b:60-72,86-87`); auth functions EXECUTE-granted only to `clinicflow_auth`; public wrapper only to `clinicflow_public` with PUBLIC revoked.

1. `CONFIRMED` Operations that could use functions: narrow catalog reads (already done: `public_clinic_profile`, `public_clinic_directory`), atomic public booking (proposed, not implemented), auth lifecycle (already function-based), platform admin (already function-based).
2. `CONFIRMED` Operations currently depending on direct ORM: nearly all authenticated clinical/billing/queue/reporting/scheduling flows (§9), including deep eager loads, `with_for_update`, savepoints, advisory locks, and multi-table aggregates.
3. `CONFIRMED` Modules requiring refactoring: `services/booking.py`, `billing.py`, `availability_ops.py`, `notifications.py`, `reports.py`, `catalog.py`, `clinic.py`, `queue.py`, `idempotency.py`, plus `api/v1/*` route-level commits.
4. `INFERRED` Could function-only cover all protected tables? Theoretically yes with enough functions, but it would be a large multi-batch rewrite with no evidence of an approved design; not realistic as a short-term security fix.
5. `INFERRED` Risks: massive surface area, loss of ORMjoin/lazy-loading semantics, transaction/savepoint rewrites, plan/portability changes, and definer privilege concentration (BYPASSRLS owner).

## 11. External JWT verification feasibility

- `CONFIRMED` No external identity provider exists; no issuer/audience/JWKS configuration or code.
- `UNKNOWN` Whether the selected PostgreSQL hosting provider can expose a JWKS/JWT verification extension or function; no provider is identified in repository code, and `STAGE4_SECURITY_REMEDIATION.md:1477` explicitly notes "no Render config in-repo".
- `UNKNOWN` Whether issuer/audience/expiry/algorithm/key-rotation validation could be implemented in PostgreSQL in the target deployment.
- `INFERRED` Any verified identity would likely be placed in an application-writable GUC; current GUCs are caller-settable, so without a cryptographic binding this reproduces the existing forgery problem.
- `CONFIRMED` Protected database-side state does exist — `app_private.auth_session_context` (`f0a7c3b91e45:57-83`) and `app_private.request_context` (`f0a7c3b91e46:52-78`) — but it is keyed to application-created proofs/nonces, not externally signed claims.
- Conclusion: `UNKNOWN` / `NOT APPLICABLE` to the current architecture; cannot be assumed feasible from repository evidence.

## 12. xid8 capability feasibility

`CONFIRMED` PostgreSQL documents cluster-wide XID assignment on first write, `xid8` epoch/no-wrap semantics, `pg_current_xact_id()` (assigns), `pg_current_xact_id_if_assigned()` (no allocation, NULL if none), top-level XID in subtransactions, and STABLE/PARALLEL UNSAFE metadata (PG16 §74.1, §9.26.8 Table 9.80; `pg_proc.dat` oids 5059/5060).

`CONFIRMED` Repository compatibility concerns (detailed in `A2.2_GROUP2_F5_TRANSACTION_BOUND_CONTEXT_DESIGN_ASSESSMENT.md`):
- Autobegin + `after_begin` hooks (`session.py:265-306`) mean context is request-scoped, not transaction-scoped; mid-request commits are common (§7).
- Nested transactions/savepoints are skipped by the re-establishment hook (`session.py:285-286`).
- A context row per transaction would add XID-consuming writes to previously read-only transactions.
- Reconnect/pre-ping invalidation, PITR/clone recovery, and one-row-per-XID state machine are unresolved.
- `INFERRED` Strong identity primitive, but requires a separately authorized lifecycle redesign; currently NOT READY.

## 13. Scenario A threat assessment — arbitrary SQL under `clinicflow_app`

| Control | Effect | Label |
|---|---|---|
| RLS policies | Constrain rows when policy predicates use non-forged context; most policies use caller-settable GUCs. | `CONFIRMED` structure; `INFERRED` effectiveness against forged GUC |
| Cross-clinic reads | Likely possible by setting `app.current_clinic_id` directly, since ~21 policies use it and no FORCE RLS. | `INFERRED` |
| Cross-clinic writes | Same as reads for tables where runtime retains INSERT/UPDATE/DELETE; partial revocations (notifications UPDATE/DELETE, audit UPDATE/DELETE, etc.) block some. | `INFERRED` |
| Forged user/clinic identity | Direct GUC forgery works at SQL level; DB trusted getters ignore GUCs and require real proof rows, so `begin_request_context` cannot be forged without a valid `auth_session_context` proof hash. | `CONFIRMED` |
| Role escalation | Cannot SET ROLE to definer/auth/platform/public; only `clinicflow_app` membership. | `CONFIRMED` |
| Context reuse across transactions | Ledger keyed by backend + nonce, TTL ≤5-15 min, delete-before-insert; stale rows can exist physically but getters filter by backend and expiry. PID-reuse risk is the unresolved F-5 issue. | `CONFIRMED` mechanism; F-5 `UNKNOWN` resolution |

## 14. Scenario B threat assessment — full FastAPI application-server compromise

- `CONFIRMED` Exposed credentials: `DATABASE_URL` runtime, `DATABASE_AUTH_URL`, `DATABASE_PLATFORM_URL`, `DATABASE_AUTH_WORKER_URL` config values (`config.py:44-70`; `.env.example`), plus `SECRET_KEY` in-process.
- `CONFIRMED` All clinic data reachable: runtime role retains broad tenant CRUD with RLS that can be bypassed by forged GUCs (INFERRED but strong).
- `CONFIRMED` Tokens can be minted: HS256 secret in process (`security.py:74`); a genuine session can be created via F1/F9 using auth credentials (`INFERRED` end-to-end path, §4).
- `CONFIRMED` Tenant-specific credentials do not exist: one runtime DSN serves all clinics; `clinicflow_public` is unused by app code.
- `CONFIRMED` Independent controls that remain: DB definer-function privilege separation (auth functions only for `clinicflow_auth`), ledger proof validation, role/grant separation, cookie HttpOnly/SameSite, origin checks. They limit a *runtime DB-role* attacker, not the app process itself.
- `CONFIRMED` Abuse detection/audit: `audit_logs` table with clinic-only policy at head (`c2e8b47f1a63:83-95`); no dedicated SIEM/alerting is evidenced in the repository. `UNKNOWN` operational monitoring maturity.
- `CONFIRMED` Claim not made: RLS alone does **not** defeat full application-server compromise.

## 15. Additional compromise scenarios

- **Signing-authority compromise (CONFIRMED):** theft of `SECRET_KEY` alone lets an attacker sign arbitrary JWTs, but a usable request additionally needs a live `sid` + matching `cf_ctx` proof (`deps.py:121-133`); an attacker with only the secret is blocked at that step. An attacker with both secret and app DB access is not blocked (§4).
- **PostgreSQL superuser compromise (CONFIRMED impact, UNKNOWN likelihood):** superuser bypasses RLS, owns all objects, can read/write every table and every secret hash, and can impersonate any role. No repository control can constrain this; residual risk accepted or not is an owner decision.
- **Compromised `clinicflow_auth` credential (CONFIRMED):** can call F1/F7/F9/F16/F17/F24/F25 and create/revoke sessions for arbitrary users; cannot directly read tenant clinic tables beyond definer column grants.
- **Compromised `clinicflow_definer` (CONFIRMED):** BYPASSRLS, owns no tables but has column grants on tenant tables (`d9c2e4b17f60:622-697`); full data exposure.

## 16. Security gaps supported by evidence

1. `CONFIRMED` No `FORCE ROW LEVEL SECURITY`; table owners bypass all tenant policies.
2. `CONFIRMED` Majority of policies still authorize from caller-settable `app.current_*` GUCs.
3. `CONFIRMED` Symmetric HS256 signing with secret co-located in the app; no issuer/audience claims.
4. `CONFIRMED` Runtime role retains broad tenant CRUD and unrestricted custom-GUC setting.
5. `CONFIRMED` `cookie_secure` defaults False; dev CSP disabled; dev secret default exists (production validation rejects it).
6. `CONFIRMED` `clinicflow_public` role exists with strict grants but no application engine; public routes still use runtime.
7. `CONFIRMED` `app.is_active_clinic_admin` owner anomaly (migration/admin role, not definer).
8. `CONFIRMED` F-5 backend-incarnation ambiguity unresolved (see prior design assessments).
9. `INFERRED` No evidence of centralized abuse detection/alerting tied to RLS violations or token reuse beyond DB-side family revocation.

## 17. Unknowns requiring further verification

- `UNKNOWN` Target PostgreSQL hosting provider and whether any JWT-verification extension/function is available.
- `UNKNOWN` Production values/custody of `SECRET_KEY`, cookie `secure` setting, and whether HTTPS-only is enforced.
- `UNKNOWN` Live catalog state (roles, grants, owners, policies) — investigation used source/migrations only; no database connection was permitted.
- `UNKNOWN` Operational monitoring/SIEM coverage and alerting on auth anomalies.
- `UNKNOWN` Whether production uses a connection pooler in transaction mode (would change `pg_backend_pid`/backend-identity behavior).
- `UNKNOWN` Which of the 107 untracked files are intentional artifacts versus temporary leftovers (not investigated; not modified).

## 18. Recommended next investigation steps

1. Authorize a read-only catalog verification in the disposable DB to confirm live grants, owners, policies, and function ACLs at head.
2. Identify the intended production PostgreSQL provider and document supported extensions/JWKS options before evaluating external JWT verification.
3. Complete an authorized design comparison for F5U: function-only, external JWT + DB verification, signed `xid8` capability, and hybrid deployment, with explicit threat-model coverage for Scenario B.
4. Decide whether the owner's security bar accepts practical uniqueness or requires the strict backend-incarnation invariant.
5. Keep all candidate architectures unimplemented until separate owner acceptance and batch authorization.

## Final approach comparison

| Approach | Security potential | Provider dependency | ORM refactoring | Complexity | Current feasibility |
|---|---|---|---|---|---|
| Function-only access | High for narrow allowlisted operations; concentrates privilege in definer-owned functions (`CONFIRMED`) | Low (`CONFIRMED` PG functions exist) | Very high — nearly all clinical/billing/reporting ORM paths (`CONFIRMED`) | Very high (`INFERRED`) | Not feasible as complete short-term replacement (`INFERRED`) |
| External JWT + DB verification | High if IdP owns signing and DB verifies issuer/audience/expiry/keys (`INFERRED`) | High — IdP + PG extension/verification mechanism `UNKNOWN` | Moderate (identity source changes, GUC usage remains) | High (`INFERRED`) | `UNKNOWN` — no IdP/provider evidence |
| Signed capability + xid8 ledger | Strong against PID reuse and stale context; still requires lifecycle redesign (`INFERRED`) | Low (PG-native, `CONFIRMED` docs) | High — per-transaction context lifecycle (`CONFIRMED`) | High (`INFERRED`) | NOT READY (prior assessment, `CONFIRMED`) |
| Hybrid deployment | Potentially best: definer allowlist for sensitive writes, external identity where available, transaction-bound context (`INFERRED`) | Medium–high (`UNKNOWN`) | High | Very high (`INFERRED`) | Not assessable without owner decisions and provider facts |

**No final architecture is declared. No candidate recommendation constitutes owner approval. No implementation has been performed.**
