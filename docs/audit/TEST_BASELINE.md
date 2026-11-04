# TEST_BASELINE

## Environment
- Python: 3.13 (via backend/.venv)
- pytest: 9.1.1
- ruff: 0.17.2
- mypy: not installed
- alembic: 1.20.1
- SQLAlchemy: 2.0.6
- Postgres: docker-compose configured for postgres:17 on 5433, but Docker daemon not running in current environment
- DB URL (from config): postgresql+psycopg://clinicflow:clinicflow@localhost:5432/clinicflow (env files show 5432; docker-compose maps 5433:5432)

## Lint
Command: cd backend && .\.venv\Scripts\python.exe -m ruff check .
Exit code: 1
Result: 50 errors found (23 fixable with --fix, 6 unsafe). See above for sample (includes F811 redefinition in tests/test_security.py, B017 blind exception). Not all errors necessarily blocking tests.

## Tests (attempted)
- pytest tests/test_rls_corrections.py -q: ran, skipped all (14 skipped) - matches skipif requiring TEST_ENV=true. Exit code 0 (skipped).
- pytest tests/test_rls_migration.py -q: timed out (exceeded 120s) - likely needs DB/migrations or heavy setup.
- pytest -q (full suite): timed out (exceeded 120s). Environment blocked or tests require DB/services not available.

## Notes
- Many tests appear to require Postgres/RLS setup or TEST_ENV flags. Some may use SQLite in-memory depending on conftest; need to inspect. Full suite could not complete in this environment due to timeouts/likely missing services.
- Distinction: "environment blocked" vs "failing" - timeouts suggest environment/setup issues (DB not reachable/running, migrations not applied) rather than immediate assertion failures observable.

Exact commands/outputs recorded as above.
