# CF-O12 S3-POL-A Phase 1.3 - Dockerfile Non-Root Execution

**Task:** ClinicFlow Security Roadmap Phase 1.3 (owner decision record dated 2026-12-27 signed). Configured the backend application container to run as a dedicated unprivileged user via minimal edits to `backend/Dockerfile` only. Static inspection only; no image build or container execution.

## 1. Initial baseline

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56`.
- **Initial `git status --short` (complete):**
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

## 2. Docker daemon status

CLI `Docker version 29.8.0, build 88096ef`; daemon **OFF** at baseline and after verification (`docker info` failed to connect to `npipe:////./pipe/dockerDesktopLinuxEngine`). Only read-only `docker --version` / `docker info` status checks were used; Docker was not started.

## 3. Dockerfile baseline and runtime requirements

- **Only Dockerfile:** `backend/Dockerfile` (tracked, 15 lines, LF-only). Baseline instruction sequence: `FROM python:3.13-slim`; `ENV PYTHONDONTWRITEBYTECODE=1` and `PYTHONUNBUFFERED=1`; `WORKDIR /app`; `COPY pyproject.toml ./`; `RUN pip install --no-cache-dir .`; `COPY . .`; `EXPOSE 8000`; `CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]`. No `USER`, `COPY --chown`, `RUN --chown`, ownership, capability, or permission instructions existed (runtime identity was root).
- **Build context:** `backend/` (`COPY . .`, no `.dockerignore` in the repository). Package installation uses the existing `pip install --no-cache-dir .` step; base image `python:3.13-slim` is also recorded in `docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9F.md:147`.
- **Entrypoint/command and startup:** no `ENTRYPOINT`; `CMD` runs `alembic upgrade head` then `uvicorn app.main:app --host 0.0.0.0 --port 8000` (container port `8000`, `EXPOSE 8000`). `WORKDIR` is `/app`.
- **Runtime filesystem write requirements (static review of `backend/app`):**
  - `backend/app/tasks/email.py:14-31,40-41`: `FileEmailSender` (returned by `get_email_sender()`) defaults to `Path("var/dev_mail")`, calls `mkdir(parents=True, exist_ok=True)` and `write_text(...)` → requires `/app/var/dev_mail` writable.
  - `backend/app/core/logging.py:45-57`: stdout logging only (no log file).
  - `backend/app/api/v1/health.py:22`: reads `/app/alembic` (read-only); `alembic upgrade head` reads `/app/alembic.ini` and `/app/alembic` (no file writes).
  - `PYTHONDONTWRITEBYTECODE=1` avoids `.pyc` writes under `/app`; `/tmp` remains available for temporary files.
  - `docker-compose.yml` `api` service has **no volume mounts, `user:`, `env_file:`, `cap_add`, `privileged`, `working_dir`, `entrypoint`, or `command` overrides**, so non-root execution does not conflict with any host-mounted volume ownership. The `db` named volume `clinicflow_db` belongs only to the `db` service.

## 4. Proposed and actual changes

Proposed before editing and implemented exactly as planned, in `backend/Dockerfile` only (5 added lines, no deletions):

| Order | Instruction | Purpose |
|---|---|---|
| Before `WORKDIR` | `RUN groupadd --system --gid 10001 clinicflow \` / `&& useradd --system --uid 10001 --gid 10001 --no-create-home --home-dir /app clinicflow` | Create dedicated unprivileged group/user before any ownership operations |
| After `COPY . .` | `RUN mkdir -p /app/var/dev_mail \` / `&& chown -R clinicflow:clinicflow /app/var` | Create and narrowly assign ownership of the runtime-writable dev mail directory |
| Before `EXPOSE`/`CMD` | `USER clinicflow` | Final runtime identity switches to the dedicated non-root user |

No other Dockerfiles exist or were modified; `docker-compose.yml`, `.gitignore`, `.env.example`, application code, migrations, RLS policies, database roles, CI workflows, and environment files were untouched.

## 5. User/group identity and UID/GID

- **Group:** `clinicflow`, `--system --gid 10001`.
- **User:** `clinicflow`, `--system --uid 10001 --gid 10001 --no-create-home --home-dir /app`.
- Stable explicit numeric UID/GID `10001:10001` (unprivileged system range, outside typical host/system UIDs); no password login, sudo, administrative group membership, capabilities, or privileged flag. Base-image utility choice: Debian `groupadd`/`useradd` (standard `passwd` package in `python:3.13-slim`), avoiding Alpine-only `adduser`/`addgroup`.

## 6. Directory ownership and permission decisions

- **`/app/var` (including `/app/var/dev_mail`):** owned recursively by `clinicflow:clinicflow` so `FileEmailSender` can create the directory and write `.eml` files as the non-root user. This is the only ownership change.
- **`/app` application code and `/app/alembic*`:** remain root-owned with default read permissions (`COPY . .`), preserving read access while avoiding broad code writability.
- **Installed Python dependencies (`/usr/local/lib/python3.13/site-packages`):** remain root-owned and world-readable from the unchanged `pip install --no-cache-dir .` step.
- No filesystem-wide `chown`, no `chmod -R 777`, no broad permission relaxation.

## 7. Startup and build compatibility review

- **Build ordering:** user/group creation occurs before `WORKDIR`/`COPY`/`pip install`; `pip install` and other privileged operations stay before the final `USER`; the narrow ownership change occurs immediately before `USER clinicflow`. No instruction follows `USER` that switches back to root.
- **Startup compatibility:** `ENV`, `WORKDIR /app`, `COPY`, `RUN pip install`, `EXPOSE 8000`, and `CMD` are byte-for-byte unchanged; `alembic upgrade head` and `uvicorn app.main:app --host 0.0.0.0 --port 8000` remain identical and bind to the same configured container host/port. No shell wrapper or startup redesign introduced.
- **Compose compatibility:** no `docker-compose.yml` or volume changes needed; the `api` service inherits the Dockerfile's non-root user automatically.

## 8. Static verification results

- `git diff -- backend/Dockerfile`: exactly 5 insertions, 0 deletions; no other file changed by this task.
- Confirmed dedicated `groupadd`/`useradd` creation at lines 6-7, `mkdir`/`chown` on `/app/var` at lines 16-17, and single final `USER clinicflow` at line 19; no subsequent `USER root`/`USER 0`, no `chmod`, `sudo`, `cap_add`, or `privileged`.
- Confirmed instruction order `RUN (create) < WORKDIR < COPY < RUN pip install < COPY < RUN (chown) < USER < EXPOSE < CMD`; `FROM python:3.13-slim`, `ENV`, `WORKDIR /app`, `EXPOSE 8000`, and `CMD` unchanged from `HEAD`.
- Confirmed `backend/Dockerfile` LF-only line endings (23 lines). Only local, non-executing static checks were performed; no secret values were present in the Dockerfile or diff.

## 9. Final branch, HEAD, and complete Git status

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56` (unchanged).
- **Final `git status --short`:**
  - ` M .gitignore`
  - ` D backend/_err.txt`
  - ` D backend/_probe_n7o.py`
  - ` D backend/_rc4.txt`
  - ` M backend/Dockerfile`
  - ` M docker-compose.yml`
  - `?? .env.example`
  - `?? docs/security/CF_PHASE_0_1_17_TABLE_CALLER_INVENTORY_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_2_DATABASE_URL_ROLE_MAPPING_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_3_READ_ONLY_SECRETS_SCAN_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_1_DEBUG_ARTIFACT_CLEANUP_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_2_COMPOSE_LOCALHOST_AND_ENV_SECRETS_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_3_DOCKERFILE_NONROOT_2026-12-28.md`
- **Baseline comparison:** every pre-existing modified, deleted, and untracked file is preserved; the only deltas are the `backend/Dockerfile` edit and this single new report. Nothing staged, committed, or pushed.

## 10. Explicit confirmations

No `docker build`, `docker compose build`, `docker run`, `docker compose up`, image pull, container, Docker service start, database connection, external service, test workflow, application workflow, credential operation, or Git write operation (stage, commit, push, branch change, history rewrite) occurred. No secret was printed or exposed.

## 11. Unresolved limitations and owner actions

- **Runtime verification deferred:** because Docker execution and image pulls are prohibited in this task, the built image was not executed; successful `groupadd`/`useradd` availability in `python:3.13-slim`, `alembic upgrade head`, `uvicorn` startup, and `/app/var/dev_mail` writes as UID `10001` remain **not runtime-verified**. Owner should validate via an authorized build/run in a later task.
- **Dev mail sink is ephemeral:** `/app/var/dev_mail` is inside the container with no Compose volume mount (unchanged by Phase 1.3); generated `.eml` files do not persist across container replacement.
- **Pre-existing build-context note:** no `.dockerignore` exists, so `COPY . .` includes all files in `backend/` (including any local `backend/.env`); this was not modified in Phase 1.3 and is outside its scope.

No Phase 1.4 or later task was started; awaiting owner review.
