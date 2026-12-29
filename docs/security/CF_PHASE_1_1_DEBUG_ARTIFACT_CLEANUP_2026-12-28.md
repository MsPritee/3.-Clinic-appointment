# CF-O12 S3-POL-A Phase 1.1 - Debug Artifact Cleanup and `.gitignore` Hygiene

**Task:** ClinicFlow Security Roadmap Phase 1.1 (owner decision record dated 2026-12-27 signed). Only confirmed disposable debug/probe artifacts from Task 0.3 F-04 were removed from the current working tree, with narrowly scoped `.gitignore` entries added. No secret value, partial value, connection string, token, or artifact content appears in this report or in terminal output.

## 1. Baseline

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56`.
- **Initial `git status --short` (complete):**
  - `?? docs/security/CF_PHASE_0_1_17_TABLE_CALLER_INVENTORY_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_2_DATABASE_URL_ROLE_MAPPING_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_3_READ_ONLY_SECRETS_SCAN_2026-12-28.md`
- **Docker daemon status:** CLI `Docker version 29.8.0, build 88096ef`; daemon OFF (`docker info` failed to connect to `npipe:////./pipe/dockerDesktopLinuxEngine` before and after the changes). No daemon or container was started.
- **`.gitignore` baseline:** 36 lines, LF-only endings; `git check-ignore -v --no-index` on the three target filenames returned no match.

## 2. Artifact-by-artifact decision and evidence

Metadata-only checks used throughout (path existence, byte size, tracking status, commit list, reference search). Artifact contents were never displayed.

| Artifact | Exists / tracked / size | Commits | References | Decision |
|---|---|---|---|---|
| `backend/_probe_n7o.py` | Yes / tracked / 1,044 bytes | `d854804` only | No operational references; named only in `docs/` historical/status records and one research citation (`docs/architecture-evolution/F5C_COMPLETE_DATABASE_ACCESS_ENFORCEMENT_RESEARCH.md:89`), plus Task 0.3 finding F-04 | **Clearly disposable, unused** - removed from current tree |
| `backend/_err.txt` | Yes / tracked / 3,803 bytes | `d854804` only | No operational references; named only in `docs/` historical/status records, an audit listing (`docs/audits/CLINICFLOW_COMPLETE_SYSTEM_HEALTH_AUDIT.md:167`), and Task 0.3 F-04 | **Clearly disposable, unused** - removed from current tree |
| `backend/_rc4.txt` | Yes / tracked / 63,892 bytes | `d854804` only | No operational references; named only in `docs/` historical/status records, the audit listing, and Task 0.3 F-04 | **Clearly disposable, unused** - removed from current tree |

- **Reference search scope:** `git grep -l -F -e '_probe_n7o.py' -e '_err.txt' -e '_rc4.txt' HEAD --` returned 11 files, all under `docs/` (historical implementation/status records, architecture/health audit notes, research citation, security scope records). A direct scan of all non-`docs/` tracked files returned zero references to any of the three names; no script, CI workflow, Docker configuration, test, or application code references them.
- **No credential validation or harmlessness inference:** credential validity and reuse in real environments were not tested or assessed. Current-tree removal does **not** erase historical exposure in commit `d854804` or later Git history; no history rewrite was attempted.

## 3. Exact files changed or removed

- Removed from working tree (unstaged deletions, no `git rm`): `backend/_probe_n7o.py`, `backend/_err.txt`, `backend/_rc4.txt`.
- Modified: `.gitignore` (5 lines appended).
- Created: `docs/security/CF_PHASE_1_1_DEBUG_ARTIFACT_CLEANUP_2026-12-28.md` (this report).

No other file was edited, removed, ignored, or added. Other debug-like tracked files in `backend/` (`_probe_n7o.out`, `_probe_stage4.out`, `_rc3.txt`, `_tmp_checkport.py`) are **out of scope** and remain untouched and unignored.

## 4. `.gitignore` additions and rationale

Appended after the existing `# Editors / OS` section:

```gitignore
# Disposable debug/probe artifacts (Phase 1.1)
backend/_probe_n7o.py
backend/_err.txt
backend/_rc4.txt
```

**Rationale:** three exact repository-relative paths prevent recurrence of precisely these confirmed artifacts without broad wildcards such as `backend/_*`, `*.txt`, or `*.out`, which could hide legitimate application files, fixtures, logs, or future diagnostics. Existing ignore rules were unchanged; `.gitignore` retained its LF-only line endings (41 lines).

## 5. Diff and verification summary

- `git diff -- .gitignore` showed exactly 5 added lines (blank line, comment, three exact paths) and no deletions.
- `git diff --stat` showed 4 changed tracked files: `.gitignore` (`5 +`), `backend/_err.txt` (`77 -`), `backend/_probe_n7o.py` (`14 -`), `backend/_rc4.txt` (`1437 -`); 1528 total deletions, all confined to the three disposable artifacts. Deletion content was not printed or inspected.
- `git check-ignore -v --no-index -- backend/_probe_n7o.py backend/_err.txt backend/_rc4.txt` matched `.gitignore:39`, `:40`, `:41` respectively (exact-path rules).
- `git check-ignore -v --no-index` on `backend/_probe_n7o.out`, `backend/_probe_stage4.out`, `backend/_rc3.txt`, `backend/_tmp_checkport.py`, `backend/app/main.py`, `backend/.env.example`, and `backend/tests/conftest.py` returned no matches, confirming no broad exclusion of unrelated files.
- Only local, non-executing Git diff/status/ignore-rule checks and metadata-only file checks were run; no tests or application workflows were executed. All terminal output was free of secret values.

## 6. Final branch, HEAD, and Git status

- **Branch:** `dev-27-12-26` (`## dev-27-12-26...origin/dev-27-12-26`).
- **HEAD:** `d85480404b2c9acbeea3db5c56199ebfd72b5b56` (unchanged).
- **Final `git status --short`:**
  - ` M .gitignore`
  - ` D backend/_err.txt`
  - ` D backend/_probe_n7o.py`
  - ` D backend/_rc4.txt`
  - `?? docs/security/CF_PHASE_0_1_17_TABLE_CALLER_INVENTORY_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_2_DATABASE_URL_ROLE_MAPPING_2026-12-28.md`
  - `?? docs/security/CF_PHASE_0_3_READ_ONLY_SECRETS_SCAN_2026-12-28.md`
  - `?? docs/security/CF_PHASE_1_1_DEBUG_ARTIFACT_CLEANUP_2026-12-28.md`
- **Baseline comparison:** all three pre-existing untracked notes are preserved unchanged; the only differences are the three intended unstaged artifact deletions, the 5-line `.gitignore` addition, and this single new report. Nothing is staged, committed, or pushed.

## 7. Unresolved credential-exposure concerns (no values)

- Task 0.3 F-04 classified the committed debug-artifact password literals as suspected local disposable test credentials; whether any such value is reused in a real, shared, staging, or production environment remains **unverified** and no credential was tested. Owner-directed investigation or rotation may still be required if reuse is confirmed.
- Historical exposure in commit `d854804` (and any descendant history) remains intact because Git history was not rewritten; repository privacy or history-remediation decisions remain owner matters, outside Phase 1.1.
- Other Task 0.3 findings (F-01, F-03, F-06) regarding possible real-environment reuse of public development/test/demo literals likewise remain unresolved and unactioned here.

## 8. Explicit confirmations

No database connection, external service, Docker daemon/container start, application process, test workflow, credential test/validation/rotation/revocation, staging, commit, push, merge, stash, reset, clean, branch creation/switch, Git-history rewrite, or repository-setting change occurred. Docker daemon remained OFF throughout. No secret value was printed, copied, logged, or included in this report.
