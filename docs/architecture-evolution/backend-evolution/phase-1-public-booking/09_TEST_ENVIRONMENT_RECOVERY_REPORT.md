# 09 — Test Environment Recovery Report

**Task:** environment investigation and safe recovery only. No tests, migrations, schema/role/grant/RLS changes, Phase 2 work or production access.
**Date:** 2026-11-19
**Outcome:** **A — SAFELY RECOVERED (existing container started, no persistent resource recreated or modified)**

---

## 1. Initial environment state (this recovery check)

| Item | Finding |
|---|---|
| ClinicFlow Git | branch `main`, HEAD `6bb269f first commit`, 145 dirty entries, 0 staged — before and after (unchanged) |
| Sunrise repo | still not a Git repository; untouched |
| Intended DB endpoint | `127.0.0.1:55432`, database `clinicflow_rls_test`; conftest guard requires host `127.0.0.1`/`localhost`, port `55432`, DB prefix `clinicflow_rls` (`backend/tests/conftest.py:19-67`) |
| Port 55432 | now **LISTENING** (PID 6636, Docker backend) |
| Port 5432 | separate host-local PostgreSQL listener (PID 6292) — **not used**, not modified |
| Docker engine | available; `docker version` server reports 29.8.0; WSL `docker-desktop` distro Running |
| Original container | `clinicflow-rls-test`, **Up**, published `127.0.0.1:55432->5432/tcp` |

The container was found already running at the start of this check (started at `2026-11-19T08:11:33Z`, roughly 34 seconds before inspection). This agent did **not** start, create, stop or reconfigure it in this recovery pass; the engine/container had been brought up in the interactive desktop environment.

## 2. Docker/container/volume findings (read-only)

`docker inspect clinicflow-rls-test` returned:
- **Image:** `postgres:16`
- **Status:** `running`
- **Port mapping:** `5432/tcp → 127.0.0.1:55432`
- **Mount:** named Docker volume at `/var/lib/docker/volumes/51cfa78b8c76…/_data` → `/var/lib/postgresql/data`
- **Config env keys only (values deliberately omitted):** `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `PATH`, `GOSU_VERSION`, `LANG`, `PG_MAJOR`, `PG_VERSION`, `PGDATA`

Other containers listed by `docker ps -a` (`aptitudelab-db`, `documind-db-1`, `chalkmate-postgres`) were left untouched. No container or volume was removed, recreated or reset.

## 3. Exact recovery actions taken

- Read-only inspection only: `netstat`, `docker version`, `docker ps -a`, `docker inspect`, read-only PostgreSQL identity queries using the documented disposable test credentials (host/port/database from conftest; credentials not reproduced in this report).
- No `docker start/stop/run/rm`, no volume operation, no database or role DDL/DML, no migration, no config change, no test execution.

## 4. Database identity and connection verification (read-only)

Using `127.0.0.1:55432/clinicflow_rls_test`:

| Check | Result |
|---|---|
| PostgreSQL version | `PostgreSQL 16.15 (Debian 16.15-1.pgdg13+2)` — matches previously documented 16.15 |
| `current_database()` | `clinicflow_rls_test` |
| `current_user` | `clinicflow_test_admin` (documented disposable admin role) |
| Server port reported by PG | `5432` inside container, published as host `55432` |
| Disposable databases present | `clinicflow_rls_test`, `clinicflow_rls_pytest`, `clinicflow_rls_fresh` |
| Expected roles present | `clinicflow_rls_runtime`, `clinicflow_app`, `clinicflow_definer`, `clinicflow_platform`, `clinicflow_auth`, `clinicflow_auth_worker`, `clinicflow_test_admin` |
| Key tables present | `appointments`, `audit_logs`, `invoices`, `payments`, `queue_entries` |

This confirms the endpoint is the intended disposable environment, with the existing data volume preserved.

## 5. Confirmations

- **Port 5432 was not used as a substitute:** all DB verification used `127.0.0.1:55432`; the host-local 5432 instance (PID 6292) was neither queried nor modified.
- No production database/service contacted.
- No schema, migration, role, grant, RLS policy or definer function change.
- No source/config/credential change; no application tests executed.
- Git before/after: `main` / `6bb269f` / 145 dirty / 0 staged.
- No commits, pushes, deployments or DNS changes.
- Sunrise and ClinicFlow remained separate.

## 6. Remaining blockers

None for environment readiness. Note that Phase 1 DB-backed tests and browser verification were **not** executed in this task and remain to be run separately.

## 7. Recommended next action

Run the blocked Phase 1 verification steps against this disposable DB in a separate, explicitly approved step: the 6 `test_phase1_public_booking_v2.py` cases, existing public booking/idempotency/tenant suites, then browser E2E for Sunrise → v2 API → receptionist visibility. Do not switch the test environment to :5432.
