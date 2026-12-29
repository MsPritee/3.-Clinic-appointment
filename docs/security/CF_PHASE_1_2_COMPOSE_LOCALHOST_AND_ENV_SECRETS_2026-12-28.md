# CF-O12 S3-POL-A Phase 1.2 - Compose Localhost Binding and Environment-Based Secrets

**Task:** ClinicFlow Security Roadmap Phase 1.2 (owner decision record dated 2026-12-27 signed). Restricted the Compose PostgreSQL host-port binding to `127.0.0.1` and replaced literal Compose credentials with required environment-variable interpolation sourced from an untracked local root `.env` file. No secret value, partial value, or resolved Compose configuration appears in this report or in verification output.

## 1. Initial baseline

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56`.
- **Initial `git status --short` (complete):**
  - ` M .gitignore`
  - ` D backend/_err.txt`
  - ` D backend/_probe_n7o.py`
  - ` D backend/_rc4.txt`
  - `?? docs/security/CF_PHASE_0_1_17_TABLE_CALLER_INVENTORY_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_2_DATABASE_URL_ROLE_MAPPING_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_3_READ_ONLY_SECRETS_SCAN_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_1_DEBUG_ARTIFACT_CLEANUP_2026-12-28.md`
- **Docker daemon status:** CLI `Docker version 29.8.0, build 88096ef`; daemon reported **ON** (`docker info` server version `29.8.0`) at Phase 1.2 baseline — an external environment change since Phase 1.1 (where it was OFF), not started by this task. Only read-only `docker --version` / `docker info` status checks were used; no container, service, or stack was started or inspected.

## 2. Relevant Compose and environment-file layout (paths only, no values)

- **Compose file:** `docker-compose.yml` (tracked, 34 lines, LF-only): services `db` (`postgres:17-alpine`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, host-port mapping, named volume `clinicflow_db`, `pg_isready` healthcheck) and `api` (`build: ./backend`, `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`, `FRONTEND_ORIGINS`, `COOKIE_SECURE`, `COOKIE_SAMESITE`, host port `8000`, `depends_on: db: service_healthy`), plus `volumes: clinicflow_db`.
- **Environment files / templates:**
  - `.env` (repository root): **absent**, untracked, ignored by `.gitignore:25` (`.env`) and now explicitly by `.gitignore:44` (`/.env`). Compose automatically loads this file for `${VAR}` interpolation; no `env_file:` directive or CLI flag is required, preserving `docker compose up -d db api` from the repo root as documented in `docs/testing/CLINICFLOW_MANUAL_TESTING_HANDBOOK.md:338,4525`.
  - `backend/.env`: exists, untracked, ignored (`.gitignore:25`), used for backend-only local runs; **not read, copied, modified, or deleted** (SHA-256 recorded before and after, byte-for-byte unchanged).
  - `backend/.env.example` and `frontend/.env.example`: tracked templates, unchanged.
- **Compose credentials before (variable names only):** `db.environment.POSTGRES_PASSWORD`, `api.environment.DATABASE_URL` (DSN with embedded password), `api.environment.SECRET_KEY` — all were literal values in `docker-compose.yml:6,21,22` (Task 0.3 F-01/F-02). No other credential-bearing settings exist in Compose; `POSTGRES_USER`/`POSTGRES_DB` are non-secret names and were preserved.

## 3. Exact planned and actual file changes

Planned before editing and implemented exactly as planned:

| File | Change |
|---|---|
| `docker-compose.yml` | Line 9 host-port binding; lines 6, 21, 22 literal secrets → required `${VAR:?...}` interpolation. No other line changed. |
| `.gitignore` | Appended `# Local Compose environment (Phase 1.2)` and root-anchored `/.env`. |
| `.env.example` (new root template) | Placeholder-only setup template for the three required Compose variables with CSPRNG and local-uniqueness instructions; no real or public-development credential values. |
| `docs/security/CF_PHASE_1_2_COMPOSE_LOCALHOST_AND_ENV_SECRETS_2026-12-28.md` | This single report. |

No root `.env` was created; no secret value was invented or copied; `backend/.env`, `backend/.env.example`, `frontend/.env.example`, application code, migrations, RLS policies, CI, Dockerfiles, and Phase 0/1.1 reports were not modified.

## 4. PostgreSQL binding before/after

| Setting | Before | After |
|---|---|---|
| `db.ports` (`docker-compose.yml:9`) | `"5433:5432"` (host interface unspecified, typically all interfaces) | `"127.0.0.1:5433:5432"` (explicit loopback binding) |

Host port `5433`, container port `5432`, service networking, volumes, healthcheck, `depends_on`, and all other published ports (including `api` `8000:8000`) are unchanged. No `0.0.0.0` binding remains.

## 5. Secret-variable names and sourcing (no values)

| Compose field | Variable | Required check | Source |
|---|---|---|---|
| `db.environment.POSTGRES_PASSWORD` | `POSTGRES_PASSWORD` | `${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD in the root .env file before starting the Compose stack}` | Root `.env`, auto-loaded by Compose |
| `api.environment.DATABASE_URL` | `DATABASE_URL` | `${DATABASE_URL:?Set DATABASE_URL in the root .env file before starting the Compose stack}` | Root `.env`, auto-loaded by Compose |
| `api.environment.SECRET_KEY` | `SECRET_KEY` | `${SECRET_KEY:?Set SECRET_KEY in the root .env file before starting the Compose stack}` | Root `.env`, auto-loaded by Compose |

Existing environment-variable names are preserved; `POSTGRES_USER`, `POSTGRES_DB`, `ENVIRONMENT`, `FRONTEND_ORIGINS`, `COOKIE_SECURE`, `COOKIE_SAMESITE`, and all application DSN/role architecture remain untouched. No silent empty value, weak default, or public development password remains in Compose. The `:?` checks make Compose fail fast with the missing variable name if any required value is unset or empty. `.env.example` defines exactly these three keys with angle-bracket placeholders and setup instructions only.

## 6. `.gitignore` additions and verification

Appended after the Phase 1.1 section:

```gitignore
# Local Compose environment (Phase 1.2)
/.env
```

Root-anchored `/.env` names the exact local file path used by Compose without adding any broad wildcard; existing rules (`backend/.env`, `.env`, `.env.local`) and LF-only line endings (44 lines) are unchanged. `git check-ignore -v --no-index` confirms: `.env` → `.gitignore:44:/.env`, `backend/.env` → `.gitignore:25:.env`, while `.env.example` and `backend/.env.example` are **not** ignored. Root `.env` does not exist and is not tracked.

## 7. Static checks performed and checks deliberately not performed

**Performed (local, non-executing):**
- Confirmed `docker-compose.yml` LF-only endings (34 lines) and exactly four changed line numbers (`6`, `9`, `21`, `22`) versus `HEAD`, with no line-count or unrelated-line changes.
- Confirmed `db.ports` equals `"127.0.0.1:5433:5432"`, no `0.0.0.0`, and all three required `${VAR:?...}` checks are well-formed; verified no literal credential assignment remains in Compose.
- Inspected `.gitignore` diff and ignore-rule matches; verified `.env.example` has only three angle-bracket placeholder values and no equality/substring match with any tracked public placeholder literal.
- Verified `backend/.env` SHA-256 identical before and after (`4f79cd7b...` — digest only, no contents), confirmed line-ending consistency on modified/created files, and compared final status with baseline.
- **Secret-handling note:** an initial `edit`-tool mismatch diagnostic echoed a tracked Compose placeholder literal in its error preview; subsequent edits and all verification used value-free line-index scripts, and no secret value was copied into commands, files, or this report.

**Deliberately not performed:** `docker compose config`, any Docker start/up/inspect command, database connection, external service call, test workflow, credential test/rotation/revocation, staging, commit, or Git-history operation.

## 8. Final branch, HEAD, and complete Git status

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56` (unchanged).
- **Final `git status --short`:**
  - ` M .gitignore`
  - ` D backend/_err.txt`
  - ` D backend/_probe_n7o.py`
  - ` D backend/_rc4.txt`
  - ` M docker-compose.yml`
  - `?? .env.example`
  - `?? docs/security/CF_PHASE_0_1_17_TABLE_CALLER_INVENTORY_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_2_DATABASE_URL_ROLE_MAPPING_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_3_READ_ONLY_SECRETS_SCAN_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_1_DEBUG_ARTIFACT_CLEANUP_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_2_COMPOSE_LOCALHOST_AND_ENV_SECRETS_2026-12-28.md`
- **Baseline comparison:** all pre-existing modified and untracked files are preserved; the only additions are the `.gitignore` Phase 1.2 rule, the four `docker-compose.yml` edits, `.env.example`, and this report. Nothing staged, committed, or pushed.

## 9. Owner action required

Because no local secret was created or invented, the owner must supply a root `.env` before running the Compose stack:
1. Copy `.env.example` to `.env` in the repository root (git-ignored; never commit it).
2. Set `POSTGRES_PASSWORD` to a unique local value (not any publicly known development password).
3. Set `DATABASE_URL` to the Compose `db` service DSN whose password matches `POSTGRES_PASSWORD`.
4. Set `SECRET_KEY` to a unique CSPRNG-generated value of at least 32 characters (see generation command in `.env.example`).
5. Do not copy values from `backend/.env` or reuse deployed/staging/production credentials for this local dev stack.

Until those values are supplied, Compose intentionally fails fast on the named missing variable; no service was started to verify runtime behavior.

## 10. Explicit confirmations

No Docker service, container, stack, or application process was started; no database connection, external service, test workflow, credential validation/rotation/revocation, or Git write operation (stage, commit, push, branch change, history rewrite) occurred. Docker daemon status was checked read-only only. All Phase 0 and Phase 1.1 deliverables remain intact.
