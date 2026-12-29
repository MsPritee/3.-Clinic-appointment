# CF-O12 S3-POL-A Phase 1.4 - CI Workflow for Development Branches

**Task:** ClinicFlow Security Roadmap Phase 1.4 (owner decision record dated 2026-12-27 signed). Added `dev-*` push coverage to the existing GitHub Actions CI workflow with a single-line branch-filter edit. Static inspection and local parsing only; no workflow run triggered.

## 1. Initial baseline

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56`.
- **Initial `git status --short` (complete):**
  - ` M .gitignore`
  - ` M backend/Dockerfile`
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
  - `?? docs/security/CF_PHASE_1_3_DOCKERFILE_NONROOT_2026-12-28.md`

## 2. Docker daemon status

CLI `Docker version 29.8.0, build 88096ef`; daemon **OFF** (`docker info` failed to connect to `npipe:////./pipe/dockerDesktopLinuxEngine` at baseline; only read-only `docker --version` / `docker info` status checks were used). Docker was not started.

## 3. Existing workflow path and trigger behavior

- **Workflow files:** only `.github/workflows/ci.yml` (tracked, 156 lines, LF-only, workflow `name: CI`). No other `.yml`/`.yaml` workflow files exist under `.github/`.
- **Existing `on:` triggers (lines 3-7):**
  - `push.branches: [main, develop]` (exact branch names; `dev-*` was **not** covered, including current branch `dev-27-12-26`).
  - `pull_request.branches: [main, develop]` (PR target-branch filters).
  - No `workflow_dispatch` trigger exists (no manual-dispatch behavior to preserve; not added). No tag filters and no deployment/release triggers exist.
- **Jobs and runners:** `backend` (display name `Backend`), `frontend` (`Frontend`), `security-scan` (`Security Scan`); all `runs-on: ubuntu-latest`; no `needs:` dependencies between jobs.
- **Permissions, concurrency, environment, secrets:**
  - No top-level `permissions:`, `concurrency:`, or workflow-level `env:` blocks exist.
  - Step/service `env:` blocks exist at lines 17, 66, 73, 80, 127 with variable names only: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DATABASE_URL`, `SECRET_KEY`, `ENVIRONMENT`, `VITE_API_URL` (all public CI test/placeholder settings per Task 0.3 F-01/F-02; values not repeated here).
  - Zero `${{ secrets.* }}` or other `${{ ... }}` expressions in the workflow; no secrets were accessed or printed.
  - Single conditional `if: always()` at line 154 on the SARIF upload step.
- **Existing CI commands:**
  - `backend`: `pip install` (`python -m pip install --upgrade pip`, `pip install -e .[dev]`), `ruff check .`, `ruff format --check .`, `pg_isready` loop, `alembic upgrade head`, `alembic check`, `pytest -v --cov=app --cov-report=xml --cov-report=term`, coverage upload via `codecov/codecov-action@v4`.
  - `frontend`: `npm ci`, `npm run lint` (ESLint), `npm test` (unit tests), `npx tsc --noEmit` (TypeScript), `npm run build` (Vite build), Lighthouse CI (`npm install -g @lhci/cli@0.14.x`, `lhci autorun`).
  - `security-scan`: Trivy filesystem vulnerability scan (`aquasecurity/trivy-action@master`, `scan-type: 'fs'`, SARIF output) and `github/codeql-action/upload-sarif@v3` upload (`if: always()`). Security checks are job commands, not triggers.

## 4. Exact proposed and actual changes

- **File changed:** `.github/workflows/ci.yml` only (one line).
- **Proposed and actual (line 5):**
  - Before: `    branches: [main, develop]`
  - After: `    branches: [main, develop, "dev-*"]`
- Line 7 `pull_request` filter (`    branches: [main, develop]`) and all other lines are byte-identical to `HEAD`. No `workflow_dispatch` trigger, deployment trigger, or release automation added; `dev-*` not added to `pull_request` branch filters so existing PR target-branch behavior is preserved.

## 5. Trigger compatibility assessment

- **Push coverage:** `dev-*` now triggers on pushes to matching branches such as `dev-27-12-26` (verified with glob matching); existing `main` and `develop` push branches remain unchanged and in original order.
- **Pull requests:** unchanged (`main` and `develop` targets only).
- **Manual dispatch:** none existed and none added — existing behavior preserved exactly.
- **Deployment/release behavior:** none exists and none added.
- **Workflow style:** inline flow-list syntax matching existing `branches: [...]` style; `"dev-*"` double-quoted per GitHub Actions convention.

## 6. Static verification results

- `git diff -- .github/workflows/ci.yml` shows a 1-line change on line 5 only (`+` / `-` pair); byte-level line comparison confirms line 5 is the sole changed line out of 156.
- Local YAML parser check using already-installed PyYAML `6.0.3` (`yaml.safe_load`): parsed keys `push` and `pull_request` under `on` (PyYAML YAML 1.1 reads `on` as boolean `True` key, handled in the check); `push.branches == ['main', 'develop', 'dev-*']`, `pull_request.branches == ['main', 'develop']`, and `jobs` contains `backend` (`Backend`, `ubuntu-latest`), `frontend` (`Frontend`, `ubuntu-latest`), `security-scan` (`Security Scan`, `ubuntu-latest`). `fnmatch` confirms `dev-27-12-26` matches a push branch pattern.
- Jobs, step `env:` blocks, `if:` conditions, permissions, concurrency settings (absent), secret references (none), and all commands are unchanged (lines 8-156 byte-identical).
- Line endings unchanged (LF-only, 0 CRLF). Pre-existing trailing whitespace on line 13 in `HEAD` is preserved byte-for-byte (not an unrelated change). No workflow executed locally or remotely; GitHub credentials/secrets not accessed.

## 7. Final branch, HEAD, and complete Git status

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56` (unchanged).
- **Final `git status --short`:**
  - ` M .github/workflows/ci.yml`
  - ` M .gitignore`
  - ` M backend/Dockerfile`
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
  - `?? docs/security/CF_PHASE_1_3_DOCKERFILE_NONROOT_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_4_CI_DEV_BRANCH_WORKFLOW_2026-12-28.md`
- **Baseline comparison:** all pre-existing modified, deleted, and untracked files are preserved; the only deltas are the 1-line `.github/workflows/ci.yml` edit and this report. Nothing staged, committed, or pushed.

## 8. Confirmation

No workflow run was triggered (locally or on GitHub); no tests, application processes, Docker services/containers, database commands, or external service calls occurred; GitHub credentials or secrets were not accessed. No Git write operation (stage, commit, push, branch creation/switch, history rewrite), repository-setting change, branch-protection change, or secret change occurred.

## 9. Unresolved limitations and owner actions

- **No live CI verification:** GitHub Actions behavior was verified statically only; push coverage takes effect once changes are committed and pushed by the owner (this task does not commit or push).
- **PR targeting `dev-*` not added:** `pull_request` still targets `main`/`develop` only, preserving existing PR triggers as instructed. If the owner also wants pull requests opened **against** `dev-*` branches to run CI, that would be a separate, explicitly authorized edit to line 7.
- **Pre-existing CI security-scan note:** Trivy action uses `@master` (`aquasecurity/trivy-action@master`) — unchanged here (pinned-action hardening is outside Phase 1.4 scope).

No Phase 2 or later task was started; awaiting owner review.
