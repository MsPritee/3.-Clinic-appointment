"""
Tests for RLS pre-migration corrections.

These tests verify:
1. Session context uses set_config instead of SET LOCAL with parameters
2. Role name validation works correctly
3. Migration role grant uses safe identifier quoting
4. Downgrade behavior is documented and safe for test environments
5. Transaction lifecycle ensures context is set correctly
"""
import os
from pathlib import Path

import pytest


# Skip if not in test environment
pytestmark = pytest.mark.skipif(
    os.environ.get('TEST_ENV', 'false').lower() != 'true',
    reason="These tests require TEST_ENV=true"
)


class TestSessionContextSetting:
    """Test that session context uses set_config correctly."""

    def test_set_config_syntax_in_get_db_with_rls(self):
        """Verify get_db_with_rls uses set_config, not SET LOCAL with parameters."""
        session_path = Path("app/db/session.py")
        if not session_path.exists():
            pytest.skip("Session file not found")
            return
        
        source = session_path.read_text()
        
        # Should use set_config
        assert "set_config" in source, "Should use set_config for RLS context"
        
        # Should not use SET LOCAL = :parameter pattern
        assert "SET LOCAL app.current_user_id = :user_id" not in source, \
            "Should not use parameterized SET LOCAL"
        assert "SET LOCAL app.current_clinic_id = :clinic_id" not in source, \
            "Should not use parameterized SET LOCAL"

    def test_set_config_syntax_in_rls_context(self):
        """Verify RLSContext uses set_config, not SET LOCAL with parameters."""
        session_path = Path("app/db/session.py")
        if not session_path.exists():
            pytest.skip("Session file not found")
            return
        
        source = session_path.read_text()
        
        # Find RLSContext class
        rls_start = source.find("class RLSContext")
        if rls_start == -1:
            pytest.skip("RLSContext class not found")
            return
        
        rls_section = source[rls_start:rls_start + 500]
        
        # Should use set_config
        assert "set_config" in rls_section, "Should use set_config for RLS context"
        
        # Should not use SET LOCAL = :parameter pattern
        assert "SET LOCAL app.current_user_id = :user_id" not in rls_section, \
            "Should not use parameterized SET LOCAL"
        assert "SET LOCAL app.current_clinic_id = :clinic_id" not in rls_section, \
            "Should not use parameterized SET LOCAL"

    def test_transaction_begin_when_context_set(self):
        """Verify transaction is explicitly begun when setting context."""
        session_path = Path("app/db/session.py")
        if not session_path.exists():
            pytest.skip("Session file not found")
            return
        
        source = session_path.read_text()
        
        # Should call db.begin() when context is set
        assert "db.begin()" in source, "Should explicitly begin transaction when setting context"


class TestRoleNameValidation:
    """Test role name validation function."""

    def test_validate_role_name_function_exists(self):
        """Verify _validate_role_name function exists in migration."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        assert "_validate_role_name" in source, \
            "Migration should have _validate_role_name function"

    def test_role_name_validation_logic(self):
        """Verify role name validation logic is present."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Should have validation logic
        assert "re.match" in source, "Should use regex for validation"
        assert "^[a-zA-Z_]" in source, "Should validate role name starts with letter or underscore"
        assert "raise ValueError" in source, "Should raise ValueError for invalid names"


class TestMigrationDowngradeSafety:
    """Test that downgrade is documented and safe for test environments."""

    def test_downgrade_has_warning_comment(self):
        """Verify downgrade has warning about production use."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Find downgrade function
        downgrade_start = source.find("def downgrade()")
        if downgrade_start == -1:
            pytest.skip("Downgrade function not found")
            return
        
        downgrade_section = source[downgrade_start:downgrade_start + 500]
        
        # Should have warning comment
        assert "WARNING" in downgrade_section or "IMPORTANT" in downgrade_section, \
            "Downgrade should have warning comment"
        assert "production" in downgrade_section.lower(), \
            "Downgrade should mention production"
        assert "disposable" in downgrade_section.lower() or "test" in downgrade_section.lower(), \
            "Downgrade should mention test/disposable environment"

    def test_downgrade_validates_role_name(self):
        """Verify downgrade also validates role name before use."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Find downgrade function
        downgrade_start = source.find("def downgrade()")
        if downgrade_start == -1:
            pytest.skip("Downgrade function not found")
            return
        
        downgrade_section = source[downgrade_start:]
        
        # Should validate role name
        assert "_validate_role_name" in downgrade_section, \
            "Downgrade should validate role name"


class TestMigrationPolicyReview:
    """Review policies against schema and business rules."""

    def test_all_policies_target_clinicflow_app(self):
        """Verify all policies target clinicflow_app role."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Count CREATE POLICY statements
        policy_count = source.count("CREATE POLICY")
        
        # Count TO clinicflow_app
        target_count = source.count("TO clinicflow_app")
        
        assert policy_count == target_count, \
            f"All {policy_count} policies should target clinicflow_app"

    def test_all_tenant_policies_have_with_check(self):
        """Verify tenant-scoped policies have WITH CHECK clauses."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Policies that should have WITH CHECK (FOR ALL or FOR UPDATE/INSERT)
        tenant_policies = [
            "branch_isolation",
            "counter_isolation",
            "membership_isolation",
            "settings_isolation",
            "doctor_isolation",
            "patient_isolation",
            "service_isolation",
            "schedule_isolation",
            "doctor_service_isolation",
            "exception_isolation",
            "appointment_isolation",
            "history_isolation",
            "invoice_isolation",
            "invoice_item_isolation",
            "payment_isolation",
            "refund_isolation",
            "queue_isolation",
            "outbox_isolation",
            "notification_isolation",
            "users_update_self",
            "session_isolation",
            "token_isolation",
            "audit_isolation",
            "platform_admin_isolation",
            "idempotency_scope",
        ]
        
        for policy in tenant_policies:
            assert policy in source, f"Policy {policy} should exist"
            # Find the policy definition
            policy_start = source.find(f"CREATE POLICY {policy}")
            policy_end = source.find('"""', policy_start + 100) if policy_start > -1 else -1
            policy_text = source[policy_start:policy_end] if policy_end > -1 else ""
            
            # Should have WITH CHECK (except users_read_self which is SELECT only)
            if policy != "users_read_self":
                assert "WITH CHECK" in policy_text, \
                    f"Policy {policy} should have WITH CHECK clause"

    def test_no_unrestricted_users_policy(self):
        """Verify unrestricted users_select_all is removed."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Should not have unrestricted policy
        assert "users_select_all" not in source, \
            "Unrestricted users_select_all should be removed"
        
        # Should have users_read_self instead
        assert "users_read_self" in source, \
            "Should have users_read_self policy"

    def test_platform_admin_policy_no_recursion(self):
        """Verify platform_admin policy does not query itself recursively."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Find platform_admin_isolation policy
        policy_start = source.find("CREATE POLICY platform_admin_isolation")
        policy_end = source.find('"""', policy_start + 100) if policy_start > -1 else -1
        policy_text = source[policy_start:policy_end] if policy_end > -1 else ""
        
        # Should use direct user_id check
        assert "user_id = app.current_user_id()" in policy_text, \
            "Platform admin policy should use direct user_id check"
        
        # Should not query platform_admins within the policy
        assert "FROM platform_admins" not in policy_text, \
            "Platform admin policy should not query platform_admins recursively"

    def test_idempotency_policy_uses_scope_column(self):
        """Verify idempotency policy uses scope column correctly."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Find idempotency_scope policy
        policy_start = source.find("CREATE POLICY idempotency_scope")
        policy_end = source.find('"""', policy_start + 100) if policy_start > -1 else -1
        policy_text = source[policy_start:policy_end] if policy_end > -1 else ""
        
        # Should use scope column
        assert "scope" in policy_text, \
            "Idempotency policy should use scope column"
        
        # Should have user: and clinic: scoping
        assert "user:" in policy_text, \
            "Idempotency policy should scope by user"
        assert "clinic:" in policy_text, \
            "Idempotency policy should scope by clinic"
        
        # Should allow global scope
        assert "global" in policy_text, \
            "Idempotency policy should allow global scope"


class TestSchemaVerification:
    """Test that migration verifies schema before enabling RLS."""

    def test_migration_checks_table_existence(self):
        """Verify migration checks that all tables exist before enabling RLS."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        # Should check information_schema.tables
        assert "information_schema.tables" in source, \
            "Migration should check table existence"
        
        # Should raise error if table not found
        assert "not found in schema" in source, \
            "Migration should raise error if table missing"

    def test_migration_lists_all_expected_tables(self):
        """Verify migration lists all 26 expected tables."""
        migration_path = Path("alembic/versions/ec102d445fbc_enable_rls_policies.py")
        if not migration_path.exists():
            pytest.skip("Migration file not found")
            return
        
        source = migration_path.read_text()
        
        expected_tables = [
            "clinics", "clinic_branches", "clinic_counters",
            "clinic_memberships", "clinic_settings", "doctors",
            "patients", "services", "doctor_schedules",
            "doctor_services", "schedule_exceptions", "appointments",
            "appointment_status_history", "invoices", "invoice_items",
            "payments", "refunds", "queue_entries",
            "notification_outbox", "notifications", "users",
            "auth_sessions", "auth_tokens", "audit_logs",
            "platform_admins", "idempotency_keys",
        ]
        
        for table in expected_tables:
            assert f'"{table}"' in source or f"'{table}'" in source, \
                f"Expected table '{table}' should be in migration"
