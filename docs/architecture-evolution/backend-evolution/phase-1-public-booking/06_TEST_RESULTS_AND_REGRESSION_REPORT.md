# 06 — Test Results and Regression Report

## Commands and outcomes actually executed
| Command | Result |
|---|---|
| `python -m py_compile` on all changed backend files | PASS |
| `python -m ruff check` on changed backend files | PASS |
| `python -m pytest backend/tests/test_phase1_public_booking_v2.py --collect-only -q` | 6 tests collected |
| `python -m pytest .../test_v2_booking_returns_minimal_confirmation_only -q` (with disposable DB env) | **BLOCKED** — timed out after 90 s connecting to `127.0.0.1:55432`; no listener; test body did not run |
| Sunrise `npm run build` (`tsc --noEmit && vite build`) | PASS |
| ClinicFlow `npm run lint` | PASS |
| ClinicFlow `npm run build` | PASS (pre-existing chunk-size warning) |

## Tests written but NOT executed
`backend/tests/test_phase1_public_booking_v2.py` (6 tests): minimal field set / no forbidden fields; v1-v2 same booking compatibility; replay; idempotency mismatch; receptionist visibility; invalid slug and cross-tenant ids.

## Regression suites not executed
Existing public booking, booking idempotency, Req9/Req10, queue, billing and staff appointment suites were not run because they require the disposable DB. **No database-backed test result is claimed.**

## Frontend manual tests not executed
No browser session was used in this phase. Confirmation rendering, mobile viewport, network failure and duplicate-click behaviour were verified only by static/diff review and build, not by execution.
