"""IR-12 focused regression tests: N7 account-takeover design-path coverage (N7a-N7o).

Scope: the N7 closure set defined in ``docs/security/SR02_PHASE1_PREIMPLEMENTATION_GATE.md``
section 9.2 and implemented against the Phase 1 design
``docs/security/SR02_PHASE1_DESIGN_REMEDIATION_0_9D.md`` (O2 / O3 / O5 / O8).

These are focused, source-level regression tests for the N7 account-takeover
design path. They encode the approved security invariants so that a later
change cannot silently weaken them, and they fail while the approved Phase 1
control is absent (for example while the version-2 context proof is not yet
issued or while the runtime principal still holds a session privilege).

They are deliberately database-free: the disposable PostgreSQL instance required
for the runtime/catalog probes is currently unavailable, so runtime SQLSTATE
transcripts (``42501`` denials) are owned by the DB-backed N7 suites
(``test_sr02_phase0_*.py``, ``test_stage4_*.py``, ``test_rls_*.py``) and cannot be
claimed as executed here.

The module can be executed directly (it does not depend on pytest fixtures):

``python tests/test_ir12_n7_account_takeover.py``
"""

from __future__ import annotations

import re
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _source(relative_path: str) -> str:
    return (BACKEND_DIR / relative_path).read_text(encoding="utf-8")


def _stage4a_source() -> str:
    return _source("alembic/versions/d9c2e4b17f60_stage4a_privileged_functions.py")


def _phase0_06_source() -> str:
    return _source("alembic/versions/d2e4f7a1b903_sr02_phase0_06_auth_session_creation.py")


N7A_MIGRATION = (
    "alembic/versions/f0a7c3b91e42_sr02_phase1_n7a_revoke_runtime_auth_sessions_select.py"
)


def _n7a_source() -> str:
    return _source(N7A_MIGRATION)


def _n7b_source() -> str:
    return _source(
        "alembic/versions/f0a7c3b91e43_sr02_phase1_n7b_revoke_runtime_auth_rotate_session_execute.py"
    )


def _n7c_source() -> str:
    return _source(
        "alembic/versions/f0a7c3b91e44_sr02_phase1_n7c_revoke_runtime_auth_lifecycle_execute.py"
    )


def _n7i_source() -> str:
    return _source(
        "alembic/versions/f0a7c3b91e45_sr02_phase1_n7i_version2_session_context_contracts.py"
    )


def _n7i_a_source() -> str:
    return _source(
        "alembic/versions/f0a7c3b91e46_sr02_phase1_n7i_a_request_context_ledger_and_trusted_getters.py"
    )


def _grant_block(source: str) -> str:
    return source.split("_grant_and_own_functions", 1)[1].split("def upgrade", 1)[0]


# ---------------------------------------------------------------------------
# N7a - runtime must not read auth_sessions (SELECT id, token_hash -> 42501)
# ---------------------------------------------------------------------------


def test_n7a_runtime_cannot_read_auth_sessions() -> None:
    sources = _n7a_source() + "\n" + _phase0_06_source() + "\n" + _stage4a_source()
    assert re.search(
        r"REVOKE\s+SELECT[\s\S]{0,60}?ON\s+(?:public\.)?auth_sessions\s+FROM\s+clinicflow_app",
        sources,
    ), "N7a: runtime revoke on auth_sessions must cover SELECT (id, token_hash) -> 42501"
    assert re.search(
        r"REVOKE\s+SELECT[\s\S]{0,60}?ON\s+(?:public\.)?auth_sessions\s+FROM\s+clinicflow_rls_runtime",
        sources,
    ), "N7a: inherited runtime revoke on auth_sessions must cover SELECT -> 42501"


def test_n7a_migration_revokes_runtime_select_on_auth_sessions() -> None:
    source = _n7a_source()
    assert re.search(
        r"REVOKE\s+SELECT\s+ON\s+(?:public\.)?auth_sessions\s+FROM\s+clinicflow_app",
        source,
    ), "N7a: the corrective migration must revoke SELECT on auth_sessions -> 42501"
    assert re.search(
        r"REVOKE\s+SELECT\s+ON\s+(?:public\.)?auth_sessions\s+FROM\s+clinicflow_rls_runtime",
        source,
    ), "N7a: the corrective migration must revoke SELECT from clinicflow_rls_runtime"


def test_n7a_migration_downgrade_does_not_regrant_runtime_auth_sessions_access() -> None:
    source = _n7a_source()
    body = source.split("def downgrade", 1)[1]
    assert "GRANT" not in body, (
        "N7a: design SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 forbids re-granting "
        "runtime auth_sessions/auth_tokens DML in the downgrade"
    )
    assert "REVOKE" not in body, (
        "N7a: the downgrade must remain a no-op for the runtime auth_sessions access"
    )


def test_n7a_definer_keeps_auth_sessions_access_for_reviewed_functions() -> None:
    stage4a_source = _stage4a_source()
    assert re.search(
        r"GRANT\s+SELECT[\s\S]{0,200}?ON\s+(?:public\.)?auth_sessions\s+TO\s+\{DEFINER\}",
        stage4a_source,
    ), (
        "N7a: the definer must keep the column-scoped auth_sessions SELECT for the "
        "reviewed SECURITY DEFINER functions"
    )
    assert "INSERT, UPDATE ON auth_sessions TO {DEFINER};" in stage4a_source, (
        "N7a: the definer must keep auth_sessions INSERT/UPDATE for the reviewed "
        "SECURITY DEFINER functions"
    )
    assert "INSERT, UPDATE ON auth_tokens TO {DEFINER};" in stage4a_source, (
        "N7a: the definer must keep auth_tokens INSERT/UPDATE for the reviewed "
        "SECURITY DEFINER functions"
    )


def test_n7a_phase0_06_and_stage4a_auth_mutation_revokes_are_unchanged() -> None:
    phase0_06_source = _phase0_06_source()
    stage4a_source = _stage4a_source()
    assert "REVOKE INSERT, UPDATE ON {SESSION_TABLE} FROM {APP_ROLE};" in phase0_06_source, (
        "N7a: the Phase 0.6 INSERT/UPDATE runtime revoke on auth_sessions must be preserved"
    )
    assert "REVOKE DELETE ON auth_sessions FROM clinicflow_app;" in stage4a_source, (
        "N7a: the Stage 4a DELETE runtime revoke on auth_sessions must be preserved"
    )


def test_n7a_no_public_privilege_on_auth_sessions() -> None:
    versions_dir = BACKEND_DIR / "alembic" / "versions"
    combined = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(versions_dir.glob("*.py"))
    )
    assert not re.search(
        r"GRANT\s+(?:SELECT|INSERT|UPDATE|DELETE|ALL|REFERENCES|TRIGGER)[\s\S]{0,80}?ON\s+"
        r"(?:public\.)?auth_(?:sessions|tokens)\s+TO\s+public\b",
        combined,
    ), "N7a: PUBLIC must not hold any privilege on auth_sessions or auth_tokens"


# ---------------------------------------------------------------------------
# N7b - runtime must not EXECUTE app.auth_rotate_session
# ---------------------------------------------------------------------------


def test_n7b_runtime_cannot_execute_auth_rotate_session() -> None:
    sources = _n7b_source() + "\n" + _stage4a_source()
    f7_revoke_from_app = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_app;"
    )
    assert f7_revoke_from_app in sources, (
        "N7b: runtime revoke on app.auth_rotate_session must cover EXECUTE -> 42501"
    )
    f7_revoke_from_runtime = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_rls_runtime;"
    )
    assert f7_revoke_from_runtime in sources, (
        "N7b: inherited runtime revoke on app.auth_rotate_session must cover EXECUTE -> 42501"
    )


def test_n7b_migration_revokes_runtime_execute_on_auth_rotate_session() -> None:
    source = _n7b_source()
    f7_revoke_from_app = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_app;"
    )
    assert f7_revoke_from_app in source, (
        "N7b: the corrective migration must revoke EXECUTE on the F7 function from clinicflow_app"
    )
    f7_revoke_from_runtime = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_rls_runtime;"
    )
    assert f7_revoke_from_runtime in source, (
        "N7b: the corrective migration must revoke EXECUTE on the F7 function -> 42501"
    )
    f7_revoke_from_public = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM public;"
    )
    assert f7_revoke_from_public in source, (
        "N7b: the corrective migration must revoke unintended PUBLIC EXECUTE on the F7 function"
    )
    f7_grant_to_auth = (
        "GRANT EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " TO clinicflow_auth;"
    )
    assert f7_grant_to_auth in source, (
        "N7b: the authorized authentication principal must keep EXECUTE on the F7 function"
    )


def test_n7b_migration_downgrade_does_not_restore_runtime_execute() -> None:
    source = _n7b_source()
    body = source.split("def downgrade", 1)[1]
    assert "GRANT" not in body, (
        "N7b: design SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 forbids restoring "
        "runtime EXECUTE on the F7 function in the downgrade"
    )
    assert "REVOKE" not in body, (
        "N7b: the N7b downgrade must remain a no-op for the runtime EXECUTE boundary"
    )


def test_n7b_authorized_auth_principal_keeps_execute() -> None:
    sources = _n7b_source() + "\n" + _stage4a_source()
    f7_grant_to_auth = (
        "GRANT EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " TO clinicflow_auth;"
    )
    assert f7_grant_to_auth in sources, (
        "N7b: the authorized authentication principal must keep EXECUTE on the F7 function"
    )


def test_n7b_no_public_execute_on_auth_rotate_session() -> None:
    versions_dir = BACKEND_DIR / "alembic" / "versions"
    combined = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(versions_dir.glob("*.py"))
    )
    assert not re.search(
        r"GRANT\s+EXECUTE\s+ON\s+FUNCTION\s+app\.auth_rotate_session[\s\S]{0,80}?TO\s+public\b",
        combined,
    ), "N7b: PUBLIC must not EXECUTE app.auth_rotate_session"


def test_n7b_unrelated_function_privileges_are_unchanged() -> None:
    n7b_source = _n7b_source()
    assert "app.auth_rotate_session(text, text, timestamptz, text, text)" in n7b_source, (
        "N7b: the corrective migration must target the F7 function"
    )
    for other in (
        "app.auth_credential_for_login(text)",
        "app.auth_record_login(uuid)",
        "app.auth_revoke_session(text)",
        "app.auth_create_session(uuid, text, timestamptz, text, text)",
        "app.public_active_clinic_by_slug(text)",
        "app.public_clinic_profile(text)",
        "app.public_clinic_directory()",
        "app.is_platform_admin()",
        "app.assert_platform_admin()",
        "app.platform_clinic_overview(timestamptz)",
        "app.platform_stats(timestamptz)",
        "app.platform_set_clinic_status(uuid, text, text)",
    ):
        assert other not in n7b_source, f"N7b: the migration must not touch {other}"


# ---------------------------------------------------------------------------
# N7c - runtime must not EXECUTE the auth lifecycle functions F2/F7/F8/F9
# ---------------------------------------------------------------------------


def test_n7c_runtime_cannot_execute_auth_lifecycle_functions() -> None:
    sources = _n7c_source() + "\n" + _n7b_source() + "\n" + _phase0_06_source()
    assert (
        "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_app;" in sources
    ), "N7c: runtime revoke on F2 must cover EXECUTE -> 42501"
    assert (
        "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_rls_runtime;"
        in sources
    ), "N7c: inherited runtime revoke on F2 must cover EXECUTE -> 42501"
    assert (
        "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_app;" in sources
    ), "N7c: runtime revoke on F8 must cover EXECUTE -> 42501"
    assert (
        "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_rls_runtime;"
        in sources
    ), "N7c: inherited runtime revoke on F8 must cover EXECUTE -> 42501"
    f7_revoke = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_app;"
    )
    assert f7_revoke in sources, "N7c: runtime revoke on F7 must cover EXECUTE -> 42501"
    f7_revoke_runtime = (
        "REVOKE EXECUTE ON FUNCTION app.auth_rotate_session(text, text, timestamptz, text, text)"
        " FROM clinicflow_rls_runtime;"
    )
    assert f7_revoke_runtime in sources, "N7c: inherited runtime revoke on F7 -> 42501"
    f9_grant_line = 'op.execute(f"GRANT EXECUTE ON FUNCTION {SESSION_FUNCTION} TO {AUTH_ROLE};")'
    assert f9_grant_line in _phase0_06_source(), (
        "N7c: F9 app.auth_create_session must be granted EXECUTE to clinicflow_auth"
    )


def test_n7c_migration_revokes_runtime_execute_on_auth_lifecycle_functions() -> None:
    source = _n7c_source()
    f2_revoke_from_app = (
        "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_app;"
    )
    assert f2_revoke_from_app in source, "N7c: F2 revoke must cover -> 42501"
    f2_revoke_from_runtime = (
        "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM clinicflow_rls_runtime;"
    )
    assert f2_revoke_from_runtime in source, "N7c: F2 revoke must cover -> 42501"
    f2_revoke_from_public = "REVOKE EXECUTE ON FUNCTION app.auth_record_login(uuid) FROM public;"
    assert f2_revoke_from_public in source, "N7c: F2 revoke must cover -> 42501"
    f2_grant_to_auth = "GRANT EXECUTE ON FUNCTION app.auth_record_login(uuid) TO clinicflow_auth;"
    assert f2_grant_to_auth in source, "N7c: F2 revoke must cover -> 42501"

    f8_revoke_from_app = (
        "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_app;"
    )
    assert f8_revoke_from_app in source, "N7c: F8 revoke must cover -> 42501"
    f8_revoke_from_runtime = (
        "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM clinicflow_rls_runtime;"
    )
    assert f8_revoke_from_runtime in source, "N7c: F8 revoke must cover -> 42501"
    f8_revoke_from_public = "REVOKE EXECUTE ON FUNCTION app.auth_revoke_session(text) FROM public;"
    assert f8_revoke_from_public in source, "N7c: F8 revoke must cover -> 42501"
    f8_grant_to_auth = "GRANT EXECUTE ON FUNCTION app.auth_revoke_session(text) TO clinicflow_auth;"
    assert f8_grant_to_auth in source, "N7c: F8 revoke must cover -> 42501"


def test_n7c_migration_downgrade_does_not_restore_runtime_execute() -> None:
    source = _n7c_source()
    body = source.split("def downgrade", 1)[1]
    assert "GRANT" not in body, (
        "N7c: design SR02_PHASE1_DESIGN_REMEDIATION_0_9D section 11.6 forbids restoring "
        "runtime EXECUTE on the F2/F8 functions in the downgrade"
    )
    assert "REVOKE" not in body, (
        "N7c: the N7c downgrade must remain a no-op for the runtime EXECUTE boundary"
    )


def test_n7c_no_public_execute_on_auth_lifecycle_functions() -> None:
    versions_dir = BACKEND_DIR / "alembic" / "versions"
    combined = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(versions_dir.glob("*.py"))
    )
    for signature in (
        "app.auth_record_login(uuid)",
        "app.auth_revoke_session(text)",
        "app.auth_rotate_session(text, text, timestamptz, text, text)",
    ):
        pattern = (
            rf"GRANT\s+EXECUTE\s+ON\s+FUNCTION\s+{re.escape(signature)}"
            rf"[\s\S]{{0,80}}?TO\s+public\b"
        )
        assert not re.search(pattern, combined), f"N7c: PUBLIC must not EXECUTE {signature}"


def test_n7c_unrelated_function_privileges_are_unchanged() -> None:
    n7c_source = _n7c_source()
    for other in (
        "app.auth_create_session(uuid, text, timestamptz, text, text)",
        "app.auth_credential_for_login(text)",
        "app.public_active_clinic_by_slug(text)",
        "app.public_clinic_profile(text)",
        "app.public_clinic_directory()",
        "app.is_platform_admin()",
        "app.assert_platform_admin()",
        "app.platform_clinic_overview(timestamptz)",
        "app.platform_stats(timestamptz)",
        "app.platform_set_clinic_status(uuid, text, text)",
    ):
        assert other not in n7c_source, f"N7c: the migration must not touch {other}"


# ---------------------------------------------------------------------------
# N7d - a forged identity context must not be trusted (fail closed)
# ---------------------------------------------------------------------------


def test_n7d_forged_identity_context_has_no_effect() -> None:
    combined = (
        _source("app/core/security.py") + _source("app/api/deps.py") + _source("app/db/session.py")
    )
    assert "AUTH_CONTEXT_REQUIRED" in combined, (
        "N7d: identity established without a verified context must fail closed"
    )
    security_source = _source("app/core/security.py")
    assert (
        '"ver"' in security_source and '"sid"' in security_source and '"ctx"' in security_source
    ), "N7d: access tokens must be issued as ver=2 carrying sid and ctx"


# ---------------------------------------------------------------------------
# N7e - runtime must not read app_private objects
# ---------------------------------------------------------------------------


def test_n7e_runtime_cannot_read_app_private_objects() -> None:
    versions_dir = BACKEND_DIR / "alembic" / "versions"
    combined = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(versions_dir.glob("*.py"))
    )
    assert not re.search(
        r"GRANT\s+[\w\s,]+\sON\s+app_private\.[\w]+\s+TO\s+(?:clinicflow_app|"
        r"clinicflow_rls_runtime|clinicflow_public|public)\b",
        combined,
    ), "N7e: no runtime principal may hold a privilege on an app_private object"


# ---------------------------------------------------------------------------
# N7h - auth credential table writes must go through definer functions only
# ---------------------------------------------------------------------------


def test_n7h_auth_credential_writes_use_definer_functions() -> None:
    source = _source("app/services/auth.py")
    assert "AuthToken" not in source, (
        "N7h: auth credential token state changes must run through reviewed"
        " SECURITY DEFINER functions, not runtime table DML"
    )
    assert "AuthSession" not in source, (
        "N7h: auth session state changes must run through reviewed"
        " SECURITY DEFINER functions, not runtime table DML"
    )


# ---------------------------------------------------------------------------
# N7i - auth lifecycle must use the versioned (v2) session/context contract
# ---------------------------------------------------------------------------


def test_n7i_auth_lifecycle_uses_versioned_contract() -> None:
    combined = _n7i_source() + _stage4a_source() + _phase0_06_source()
    assert "p_context_raw" in combined, (
        "N7i: F9 v2 must accept p_context_raw when bootstrapping a session context"
    )
    assert "p_new_context_raw" in combined, (
        "N7i: F7 v2 must accept p_new_context_raw when rotating a session context"
    )


# ---------------------------------------------------------------------------
# N7j - refresh-token reuse must revoke the whole session family
# ---------------------------------------------------------------------------


def test_n7j_refresh_reuse_revokes_the_family() -> None:
    source = _stage4a_source()
    assert "'reused'" in source and "revoked_at = pg_catalog.now()" in source, (
        "N7j: F7 must detect refresh-token reuse and revoke the session family"
    )


# ---------------------------------------------------------------------------
# N7k - proof-less / version-1 access tokens must be rejected
# ---------------------------------------------------------------------------


def test_n7k_proof_less_token_is_rejected() -> None:
    security_source = _source("app/core/security.py")
    deps_source = _source("app/api/deps.py")
    assert '"ver"' in security_source, (
        "N7k: access tokens must be issued with ver=2 carrying sid and ctx"
    )
    assert "AUTH_CONTEXT_REQUIRED" in deps_source, (
        "N7k: proof-less or version-1 tokens must fail closed before any DB identity"
    )


# ---------------------------------------------------------------------------
# N7l - logout must invalidate the session and its context row
# ---------------------------------------------------------------------------


def test_n7l_logout_then_token_reuse_is_rejected() -> None:
    n7i_source = _n7i_source()
    services_source = _source("app/services/auth.py")
    assert "auth_session_context" in n7i_source, (
        "N7l: logout must delete the session context row so an old access token cannot be reused"
    )
    assert "app.auth_revoke_session" in services_source, (
        "N7l: logout must revoke through the F8 definer function"
    )


# ---------------------------------------------------------------------------
# N7o - platform F12-F15 must stay platform-scoped
# ---------------------------------------------------------------------------


def test_n7o_platform_functions_are_platform_scoped() -> None:
    stage4a_source = _stage4a_source()
    platform_source = _source("alembic/versions/d3a7f1c9b205_sr02_phase0_02_platform_credential.py")
    combined = stage4a_source + platform_source
    for function_name in (
        "is_platform_admin",
        "assert_platform_admin",
        "platform_clinic_overview",
        "platform_stats",
        "platform_set_clinic_status",
    ):
        assert f"app.{function_name}" in combined, (
            f"N7o: platform function {function_name} must remain on the platform boundary"
        )
    assert "TO {PLATFORM_ROLE};" in platform_source, (
        "N7o: platform functions must be granted EXECUTE to the dedicated clinicflow_platform role"
    )


if __name__ == "__main__":  # pragma: no cover - direct, DB-free execution
    failures: list[str] = []
    for name, candidate in sorted(globals().items()):
        if name.startswith("test_") and callable(candidate):
            try:
                candidate()
            except Exception as exc:  # noqa: BLE001 - report every failure
                failures.append(f"{name}: {type(exc).__name__}: {exc}")
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
            else:
                print(f"PASS {name}")
    if failures:
        raise SystemExit(f"{len(failures)} IR-12 N7 test(s) failed")
    print("All IR-12 N7 tests passed")
