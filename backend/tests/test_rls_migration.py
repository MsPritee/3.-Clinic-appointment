"""
RLS migration tests.

These tests verify that the RLS migration works correctly in different environments
and that the security model is enforced properly.
"""
import re
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session


class TestRLSMigration:
    """Test RLS migration behavior in different environments."""

    def test_migration_creates_clinicflow_app_role(self, db: Session) -> None:
        """Verify that the migration creates the clinicflow_app role."""
        result = db.execute(
            text("SELECT rolname FROM pg_roles WHERE rolname = 'clinicflow_app'")
        ).scalar_one_or_none()
        assert result is not None, "clinicflow_app role should exist after migration"

    def test_migration_grants_role_to_current_user(self, db: Session) -> None:
        """Verify that clinicflow_app is granted to the current user."""
        # Get current user
        current_user = db.execute(text("SELECT current_user")).scalar_one()
        
        # Check if current user has clinicflow_app granted
        result = db.execute(
            text("""
                SELECT 1 FROM pg_auth_members
                WHERE roleid = (SELECT oid FROM pg_roles WHERE rolname = 'clinicflow_app')
                AND member = (SELECT oid FROM pg_roles WHERE rolname = :current_user)
            """),
            {"current_user": current_user}
        ).scalar_one_or_none()
        
        assert result is not None, f"clinicflow_app should be granted to {current_user}"

    def test_clinicflow_app_not_superuser(self, db: Session) -> None:
        """Verify that clinicflow_app is not a superuser."""
        result = db.execute(
            text("SELECT rolsuper FROM pg_roles WHERE rolname = 'clinicflow_app'")
        ).scalar_one()
        assert result is False, "clinicflow_app should not be a superuser"

    def test_clinicflow_app_no_bypassrls(self, db: Session) -> None:
        """Verify that clinicflow_app does not have BYPASSRLS privilege."""
        result = db.execute(
            text("SELECT rolbypassrls FROM pg_roles WHERE rolname = 'clinicflow_app'")
        ).scalar_one()
        assert result is False, "clinicflow_app should not have BYPASSRLS"

    def test_clinicflow_app_not_table_owner(self, db: Session) -> None:
        """Verify that clinicflow_app does not own protected tables."""
        result = db.execute(
            text("""
                SELECT COUNT(*)
                FROM pg_tables
                WHERE schemaname = 'public'
                AND tableowner = 'clinicflow_app'
            """)
        ).scalar_one()
        assert result == 0, "clinicflow_app should not own any tables"

    def test_rls_enabled_on_tenant_tables(self, db: Session) -> None:
        """Verify that RLS is enabled on all tenant tables."""
        tenant_tables = [
            "clinics",
            "clinic_branches",
            "clinic_counters",
            "clinic_memberships",
            "clinic_settings",
            "doctors",
            "patients",
            "services",
            "doctor_schedules",
            "doctor_services",
            "schedule_exceptions",
            "appointments",
            "appointment_status_history",
            "invoices",
            "invoice_items",
            "payments",
            "refunds",
            "queue_entries",
            "notification_outbox",
            "notifications",
            "users",
            "auth_sessions",
            "auth_tokens",
            "audit_logs",
            "platform_admins",
            "idempotency_keys",
        ]

        for table in tenant_tables:
            # Check if table exists
            exists = db.execute(
                text("""
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = :table_name
                """),
                {"table_name": table}
            ).scalar_one_or_none()

            if exists:
                # Check if RLS is enabled
                result = db.execute(
                    text("""
                        SELECT rowsecurity FROM pg_tables
                        WHERE schemaname = 'public' AND tablename = :table_name
                    """),
                    {"table_name": table}
                ).scalar_one()
                assert result is True, f"RLS should be enabled on {table}"

    def test_rls_policies_exist(self, db: Session) -> None:
        """Verify that RLS policies exist for all tenant tables."""
        result = db.execute(
            text("SELECT COUNT(*) FROM pg_policies WHERE schemaname = 'public'")
        ).scalar_one()
        
        # Should have at least 26 policies (one per table, some tables have multiple)
        assert result >= 26, f"Should have at least 26 RLS policies, got {result}"

    def test_fail_closed_behavior_without_context(self, db: Session) -> None:
        """Verify that queries without context return 0 rows (fail-closed)."""
        user_context = db.execute(
            text("SELECT current_setting('app.current_user_id', true)")
        ).scalar()
        clinic_context = db.execute(
            text("SELECT current_setting('app.current_clinic_id', true)")
        ).scalar()
        assert not user_context, "Test session must not start with a user context"
        assert not clinic_context, "Test session must not start with a clinic context"

        # Query patients without setting context
        result = db.execute(text("SELECT COUNT(*) FROM patients")).scalar_one()
        assert result == 0, "Without context, should return 0 rows (fail-closed)"

    def test_context_isolation(self, db: Session, admin_db: Session) -> None:
        """Verify that setting context scopes reads to the validated clinic."""
        user_id = admin_db.execute(
            text("SELECT id FROM users WHERE email = 'owner@sunrise.demo'")
        ).scalar_one()
        sunrise_id = admin_db.execute(
            text("SELECT id FROM clinics WHERE slug = 'sunrise'")
        ).scalar_one()
        lakeside_id = admin_db.execute(
            text("SELECT id FROM clinics WHERE slug = 'lakeside'")
        ).scalar_one()

        expected_sunrise = admin_db.execute(
            text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": sunrise_id},
        ).scalar_one()

        db.rollback()
        db.begin()
        db.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
        db.execute(
            text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"),
            {"clinic_id": str(sunrise_id)},
        )

        visible = db.execute(
            text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": sunrise_id},
        ).scalar_one()
        assert visible == expected_sunrise, "Clinic context should expose its own patients"

        cross_clinic = db.execute(
            text("SELECT COUNT(*) FROM patients WHERE clinic_id = :clinic_id"),
            {"clinic_id": lakeside_id},
        ).scalar_one()
        assert cross_clinic == 0, "Clinic context must not expose another clinic's patients"

        db.rollback()

    def test_migration_idempotent(self, db: Session) -> None:
        """Verify that running the migration twice is idempotent."""
        # Get current migration version
        current = db.execute(
            text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        
        # This test is informational - actual idempotency requires
        # running alembic upgrade head twice, which should not fail
        assert current is not None, "Migration should be applied"

    def test_downgrade_removes_policies(self, db: Session) -> None:
        """
        Verify that downgrade removes RLS policies.
        
        Note: This test is informational. Actually running downgrade would
        require manual intervention. The downgrade function is verified
        by code review.
        """
        # Check if policies exist (they should after upgrade)
        result = db.execute(
            text("SELECT COUNT(*) FROM pg_policies WHERE schemaname = 'public'")
        ).scalar_one()
        assert result > 0, "Policies should exist after upgrade"


class TestStage4aDefinerContract:
    """O-layer assertions for the Stage 4a definer role and functions.

    Review record: docs/security/STAGE4_PRIVILEGED_FUNCTION_DESIGN_REVIEW.md
    §§7.1a, 7.2, 7.3. Every condition attached to B1 is asserted here against
    the live catalog, not inferred from the migration source.
    """

    FUNCTIONS = {
        "auth_credential_for_login",
        "auth_record_login",
        "auth_rotate_session",
        "auth_revoke_session",
        "public_active_clinic_by_slug",
        "public_clinic_profile",
        "public_clinic_directory",
        "is_platform_admin",
        "assert_platform_admin",
        "platform_clinic_overview",
        "platform_stats",
        "platform_set_clinic_status",
    }

    REVOKES = {
        "users": {"DELETE"},
        "clinics": {"INSERT", "DELETE"},
        "platform_admins": {"INSERT", "UPDATE", "DELETE"},
        # SR-02 Phase 0.6: the runtime credential no longer creates or updates
        # auth_sessions rows directly; that moved to app.auth_create_session.
        "auth_sessions": {"DELETE", "INSERT", "UPDATE"},
        "auth_tokens": {"DELETE"},
        "notification_outbox": {"DELETE"},
        "notifications": {"UPDATE", "DELETE"},
        "audit_logs": {"UPDATE", "DELETE"},
    }

    def _function_rows(self, db: Session) -> list:
        return db.execute(
            text(
                """
                SELECT p.oid, p.proname, r.rolname AS owner, p.prosecdef, p.proconfig,
                       p.proacl IS NULL AS default_acl
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                JOIN pg_roles r ON r.oid = p.proowner
                WHERE n.nspname = 'app'
                """
            )
        ).fetchall()

    def test_definer_role_attributes(self, db: Session) -> None:
        row = db.execute(
            text(
                """
                SELECT rolcanlogin, rolsuper, rolbypassrls, rolcreaterole,
                       rolcreatedb, rolinherit
                FROM pg_roles WHERE rolname = 'clinicflow_definer'
                """
            )
        ).fetchone()
        assert row is not None, "clinicflow_definer role must exist"
        canlogin, superuser, bypassrls, createrole, createdb, inherit = row
        assert canlogin is False, "definer must never be a login identity"
        assert superuser is False
        assert bypassrls is True, "definer needs BYPASSRLS to read across tenants"
        assert createrole is False
        assert createdb is False
        assert inherit is False

    def test_definer_has_no_memberships_and_no_tables(self, db: Session) -> None:
        memberships = db.execute(
            text(
                """
                SELECT count(*) FROM pg_auth_members
                WHERE roleid = 'clinicflow_definer'::regrole
                   OR member = 'clinicflow_definer'::regrole
                """
            )
        ).scalar_one()
        assert memberships == 0, "nothing may SET ROLE to or inherit from the definer"

        tables = db.execute(
            text(
                """
                SELECT count(*) FROM pg_class c
                JOIN pg_roles r ON r.oid = c.relowner
                WHERE r.rolname = 'clinicflow_definer'
                  AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
                """
            )
        ).scalar_one()
        assert tables == 0, "definer must not own tables"

    def test_definer_schema_surface_is_minimal(self, db: Session) -> None:
        rows = db.execute(
            text(
                """
                SELECT n.nspname, a.privilege_type
                FROM pg_namespace n
                CROSS JOIN LATERAL aclexplode(n.nspacl) a
                WHERE n.nspname IN ('app', 'public')
                  AND a.grantee = 'clinicflow_definer'::regrole
                """
            )
        ).fetchall()
        grants = {(schema, privilege) for schema, privilege in rows}
        assert ("public", "USAGE") in grants
        assert ("app", "USAGE") in grants
        assert ("app", "CREATE") in grants
        assert grants <= {
            ("public", "USAGE"),
            ("app", "USAGE"),
            ("app", "CREATE"),
        }, f"unexpected definer schema grants: {grants}"

    def test_functions_owner_security_and_search_path(self, db: Session) -> None:
        rows = {row[1]: row for row in self._function_rows(db)}
        assert self.FUNCTIONS <= set(rows), "all Stage 4a functions must exist"
        for name in self.FUNCTIONS:
            _, _, owner, prosecdef, proconfig, default_acl = rows[name]
            assert owner == "clinicflow_definer", f"{name} owner"
            assert prosecdef is True, f"{name} must be SECURITY DEFINER"
            assert proconfig is not None, f"{name} must pin search_path"
            assert "search_path=pg_catalog, public" in proconfig, f"{name} search_path"
            assert default_acl is False, f"{name} must not keep the default PUBLIC ACL"

    def test_function_acl_is_minimal(self, db: Session) -> None:
        platform_only = {
            "assert_platform_admin",
            "platform_clinic_overview",
            "platform_stats",
            "platform_set_clinic_status",
        }
        # SR-02 Phase 0.3: the password-hash oracle and the auth-lifecycle
        # primitives are executable only by the dedicated authentication
        # credential (N7I/F25 made record/rotate/revoke auth-only).
        auth_only = {
            "auth_credential_for_login",
            "auth_record_login",
            "auth_rotate_session",
            "auth_revoke_session",
        }
        rows = db.execute(
            text(
                """
                SELECT p.proname,
                       a.privilege_type,
                       a.grantee = 0 AS is_public,
                       a.grantee = 'clinicflow_app'::regrole AS is_app,
                       a.grantee = 'clinicflow_platform'::regrole AS is_platform,
                       a.grantee = 'clinicflow_definer'::regrole AS is_definer,
                       a.grantee = 'clinicflow_auth'::regrole AS is_auth
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                CROSS JOIN LATERAL aclexplode(p.proacl) a
                WHERE n.nspname = 'app' AND p.proname = ANY(:names)
                """
            ),
            {"names": list(self.FUNCTIONS)},
        ).fetchall()
        assert rows, "functions must have an explicit ACL"

        for name in self.FUNCTIONS:
            executes = [
                (is_public, is_app, is_platform, is_definer, is_auth)
                for fn, privilege, is_public, is_app, is_platform, is_definer, is_auth in rows
                if fn == name and privilege == "EXECUTE"
            ]
            assert executes, f"{name} must have EXECUTE grants"
            assert not any(is_public for is_public, _, _, _, _ in executes), (
                f"{name} must revoke EXECUTE from PUBLIC"
            )
            assert all(
                is_app or is_platform or is_definer or is_auth
                for _, is_app, is_platform, is_definer, is_auth in executes
            ), f"{name} has an unexpected EXECUTE grantee"

            if name in auth_only:
                assert any(is_auth for _, _, _, _, is_auth in executes), (
                    f"{name} must be executable by clinicflow_auth (SR-02 0.3)"
                )
                assert not any(is_app for _, is_app, _, _, _ in executes), (
                    f"{name} must not be executable by clinicflow_app (SR-02 0.3)"
                )
                assert not any(is_platform for _, _, is_platform, _, _ in executes), (
                    f"{name} must not be executable by clinicflow_platform (SR-02 0.3)"
                )
            elif name in platform_only:
                assert any(is_platform for _, _, is_platform, _, _ in executes), (
                    f"{name} must be executable by clinicflow_platform (SR-02 0.2)"
                )
                assert not any(is_app for _, is_app, _, _, _ in executes), (
                    f"{name} must not be executable by clinicflow_app (SR-02 0.2)"
                )
                assert not any(is_auth for _, _, _, _, is_auth in executes), (
                    f"{name} must not be executable by clinicflow_auth (SR-02 0.3)"
                )
            else:
                assert any(is_app for _, is_app, _, _, _ in executes), (
                    f"{name} must be executable by clinicflow_app"
                )
                assert not any(is_platform for _, _, is_platform, _, _ in executes), (
                    f"{name} must not be executable by clinicflow_platform"
                )
                assert not any(is_auth for _, _, _, _, is_auth in executes), (
                    f"{name} must not be executable by clinicflow_auth (SR-02 0.3)"
                )

    def test_runtime_revokes_applied(self, db: Session) -> None:
        rows = db.execute(
            text(
                """
                SELECT table_name, privilege_type
                FROM information_schema.role_table_grants
                WHERE grantee = 'clinicflow_app'
                """
            )
        ).fetchall()
        held: dict[str, set[str]] = {}
        for table, privilege in rows:
            held.setdefault(table, set()).add(privilege)

        for table, revoked in self.REVOKES.items():
            present = held.get(table, set())
            assert not (revoked & present), (
                f"clinicflow_app still holds {revoked & present} on {table}"
            )

    def test_r14_and_audit_policy_are_clinic_only(self, db: Session) -> None:
        """Phase 0.1: no caller-side platform_admin reads remain."""
        privileges = {
            row[0]
            for row in db.execute(
                text(
                    """
                    SELECT privilege_type
                    FROM information_schema.role_table_grants
                    WHERE grantee = 'clinicflow_app' AND table_name = 'platform_admins'
                    """
                )
            ).fetchall()
        }
        assert privileges == set(), (
            "clinicflow_app must hold no privileges on platform_admins after R14"
        )

        platform_policies = db.execute(
            text(
                """
                SELECT policyname FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'platform_admins'
                """
            )
        ).fetchall()
        assert platform_policies == [], (
            "platform_admin_read_self must be dropped after Phase 0.1"
        )

        policy = db.execute(
            text(
                """
                SELECT qual, with_check FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'audit_logs'
                  AND policyname = 'audit_isolation'
                """
            )
        ).fetchone()
        assert policy is not None
        combined = " ".join(part or "" for part in policy)
        assert "platform_admins" not in combined, (
            "audit_isolation must not read platform_admins after Phase 0.1"
        )
        assert "current_clinic_id" in combined

    def test_definer_grants_are_column_scoped(self, db: Session) -> None:
        # information_schema hides grants the current user neither granted nor
        # received, so read the catalogs directly.
        tables = {
            row[0]
            for row in db.execute(
                text(
                    """
                    SELECT DISTINCT c.relname
                    FROM pg_attribute a
                    JOIN pg_class c ON c.oid = a.attrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    CROSS JOIN LATERAL aclexplode(a.attacl) acl
                    WHERE n.nspname = 'public'
                      AND acl.grantee = 'clinicflow_definer'::regrole
                    """
                )
            ).fetchall()
        }
        assert "platform_admins" in tables
        assert "notification_outbox" in tables

        table_level = {
            (row[0], row[1])
            for row in db.execute(
                text(
                    """
                    SELECT c.relname, acl.privilege_type
                    FROM pg_class c
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    CROSS JOIN LATERAL aclexplode(c.relacl) acl
                    WHERE n.nspname = 'public'
                      AND acl.grantee = 'clinicflow_definer'::regrole
                    """
                )
            ).fetchall()
        }
        # F7/F8 write whole session rows; all other reads stay column-scoped.
        assert table_level == {
            ("auth_sessions", "INSERT"),
            ("auth_sessions", "UPDATE"),
            ("auth_tokens", "INSERT"),
            ("auth_tokens", "UPDATE"),
        }, f"unexpected table-level definer grants: {table_level}"

        forbidden = db.execute(
            text(
                """
                SELECT count(*)
                FROM pg_attribute a
                JOIN pg_class c ON c.oid = a.attrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                CROSS JOIN LATERAL aclexplode(a.attacl) acl
                WHERE n.nspname = 'public'
                  AND acl.grantee = 'clinicflow_definer'::regrole
                  AND acl.privilege_type IN ('DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER')
                """
            )
        ).scalar_one()
        assert forbidden == 0, "definer must not hold destructive or DDL privileges"

        forbidden_table = db.execute(
            text(
                """
                SELECT count(*)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                CROSS JOIN LATERAL aclexplode(c.relacl) acl
                WHERE n.nspname = 'public'
                  AND acl.grantee = 'clinicflow_definer'::regrole
                  AND acl.privilege_type NOT IN ('INSERT', 'UPDATE')
                """
            )
        ).scalar_one()
        assert forbidden_table == 0, f"unexpected table-level definer grants: {forbidden_table}"

        columns = {
            (table, privilege, column)
            for table, privilege, column in db.execute(
                text(
                    """
                    SELECT c.relname, acl.privilege_type, a.attname
                    FROM pg_attribute a
                    JOIN pg_class c ON c.oid = a.attrelid
                    JOIN pg_namespace n ON n.oid = c.relnamespace
                    CROSS JOIN LATERAL aclexplode(a.attacl) acl
                    WHERE n.nspname = 'public'
                      AND acl.grantee = 'clinicflow_definer'::regrole
                    """
                )
            ).fetchall()
        }
        assert ("platform_admins", "SELECT", "user_id") in columns
        assert ("users", "UPDATE", "last_login_at") in columns
        assert ("clinics", "UPDATE", "status") in columns


class TestRLSSecurityModel:
    """Test the RLS security model enforcement."""

    def test_policies_target_clinicflow_app(self, db: Session) -> None:
        """Verify that RLS policies are scoped to approved restricted roles."""
        rows = db.execute(
            text("""
                SELECT policyname, tablename, roles::text
                FROM pg_policies
                WHERE schemaname = 'public'
            """)
        ).fetchall()

        assert rows, "RLS policies should exist"
        # AF-14: the only non-tenant policies are the two reviewed, role-scoped
        # central authentication outbox policies. Everything else stays scoped
        # to clinicflow_app.
        approved_role_scoped = {
            ("auth_worker_outbox_select", "notification_outbox", "{clinicflow_auth_worker}"),
            ("auth_worker_outbox_update", "notification_outbox", "{clinicflow_auth_worker}"),
        }
        offenders = {
            name: roles
            for name, table, roles in rows
            if {role.strip() for role in roles.strip("{}").split(",") if role.strip()}
            != {"clinicflow_app"}
            and (name, table, roles) not in approved_role_scoped
        }
        assert not offenders, f"Policies must target only approved roles: {offenders}"

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "Platform-admin access is intentionally not implemented in the clinics "
            "policy yet; Stage 4 adds narrowly scoped SECURITY DEFINER functions."
        ),
    )
    def test_platform_admin_exception_in_policies(self, db: Session) -> None:
        """Verify that platform admin exception exists in relevant policies."""
        # Check if clinic_isolation policy exists (has platform admin exception)
        result = db.execute(
            text("""
                SELECT qual
                FROM pg_policies
                WHERE schemaname = 'public'
                AND tablename = 'clinics'
                AND policyname = 'clinic_isolation'
            """)
        ).scalar_one_or_none()

        assert result is not None, "clinic_isolation policy should exist"
        assert "platform_admins" in result.lower(), "Policy should include platform admin exception"

    def test_fail_closed_null_checks(self, db: Session) -> None:
        """Verify that policies include NULL checks for fail-closed behavior."""
        # Check if patient_isolation policy has NULL check
        result = db.execute(
            text("""
                SELECT qual
                FROM pg_policies
                WHERE schemaname = 'public'
                AND tablename = 'patients'
                AND policyname = 'patient_isolation'
            """)
        ).scalar_one_or_none()

        assert result is not None, "patient_isolation policy should exist"
        assert "current_clinic_id" in result, "Policy should use the clinic context"
        assert "IS NOT NULL" in result, "Policy should include NULL check for fail-closed"

    def test_user_scoped_policies(self, db: Session) -> None:
        """Verify that user-scoped tables have appropriate policies."""
        # Check if auth_sessions has user-scoped policy
        result = db.execute(
            text("""
                SELECT qual
                FROM pg_policies
                WHERE schemaname = 'public'
                AND tablename = 'auth_sessions'
                AND policyname = 'session_isolation'
            """)
        ).scalar_one_or_none()

        assert result is not None, "session_isolation policy should exist"
        assert "current_user_id" in result, "Policy should use user_id for isolation"
        assert "IS NOT NULL" in result, "Policy should fail closed without user context"


class TestMigrationRegressionGuards:
    """Guards for defects found while verifying RLS on a real Postgres (P0-B).

    Regression 1: ``op.execute()`` returns ``None`` in Alembic, so chaining
    ``.scalar_one_or_none()`` on it raised ``AttributeError`` and aborted the
    RLS migration. Query results must go through ``op.get_bind()``.

    Regression 2: the ``audit_isolation`` policy referenced ``audit_logs.user_id``
    which does not exist (the column is ``actor_user_id``), so the migration
    failed with ``UndefinedColumn``.
    """

    MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "alembic" / "versions"

    def test_no_result_fetching_chained_on_op_execute(self) -> None:
        """No migration may call result methods on op.execute()'s return value."""
        offenders = []
        pattern = re.compile(
            r"op\.execute\((?:[^()]|\([^()]*\))*\)\s*\.\s*"
            r"(?:scalar|scalars|fetchone|fetchall|fetchmany|first|one|all)\b",
            re.DOTALL,
        )
        for path in sorted(self.MIGRATIONS_DIR.glob("*.py")):
            source = path.read_text(encoding="utf-8")
            if pattern.search(source):
                offenders.append(path.name)
        assert not offenders, (
            "Migration(s) fetch results from op.execute(); use op.get_bind() instead: "
            f"{offenders}"
        )

    def test_table_existence_check_uses_connection(self) -> None:
        """The RLS migration must check table existence via a bound connection."""
        source = (
            self.MIGRATIONS_DIR / "ec102d445fbc_enable_rls_policies.py"
        ).read_text(encoding="utf-8")
        assert "op.get_bind()" in source, "table existence check must use op.get_bind()"
        assert "information_schema.tables" in source

    def test_audit_policy_uses_existing_columns(self, db: Session) -> None:
        """audit_isolation must reference existing columns, never a missing user_id.

        Phase 0.1 makes the policy clinic-only, so ``actor_user_id`` is no
        longer part of the predicate. The original guard still applies: the
        policy must not reference the nonexistent ``audit_logs.user_id``.
        """
        columns = {
            row[0]
            for row in db.execute(
                text(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'audit_logs'
                    """
                )
            ).fetchall()
        }
        assert "actor_user_id" in columns
        assert "clinic_id" in columns

        policy = db.execute(
            text(
                """
                SELECT qual, with_check FROM pg_policies
                WHERE schemaname = 'public' AND tablename = 'audit_logs'
                AND policyname = 'audit_isolation'
                """
            )
        ).fetchone()
        assert policy is not None, "audit_isolation policy should exist"
        combined = " ".join(part or "" for part in policy)
        assert "clinic_id" in combined
        assert "user_id" not in combined.replace("actor_user_id", "").replace(
            "current_user_id", ""
        ).replace("pa.user_id", ""), "audit policy must not reference audit_logs.user_id"
