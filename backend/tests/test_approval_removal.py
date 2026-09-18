"""Regression tests for removing the legacy in-system approval subsystem."""
import os
import unittest
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

from app.db.session import Base


class ApprovalRemovalTest(unittest.TestCase):
    def test_approval_tables_are_not_registered(self):
        removed_tables = {
            "approvals",
            "node_approval_levels",
            "level_approvers",
            "order_current_levels",
            "level_approval_records",
        }

        self.assertTrue(removed_tables.isdisjoint(Base.metadata.tables))

    def test_application_does_not_expose_approval_routes(self):
        from app.main import app

        approval_paths = {
            "/api/orders/{order_id}/approve",
            "/api/orders/{order_id}/approval-flow",
            "/api/orders/{order_id}/approval-flow/nodes/{node_id}/detail",
            "/api/orders/approvals/my",
            "/api/orders/{order_id}/level",
        }
        registered_paths = set(app.openapi()["paths"])

        self.assertTrue(approval_paths.isdisjoint(registered_paths))

    def test_removal_migration_follows_the_actual_previous_revision(self):
        migration = Path(__file__).parents[1] / "app" / "db" / "migrations" / "versions" / "017_remove_system_approval.py"
        self.assertIn('revision = "017_remove_system_approval"', migration.read_text(encoding="utf-8"))
        self.assertIn('down_revision = "016"', migration.read_text(encoding="utf-8"))
    def test_approver_role_guard_is_removed(self):
        from app.auth import middleware

        self.assertFalse(hasattr(middleware, "require_approver"))


if __name__ == "__main__":
    unittest.main()
