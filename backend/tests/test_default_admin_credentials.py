"""Regression tests for the default administrator migration."""
import importlib.util
import unittest
from pathlib import Path

from app.auth.routes import verify_password


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "app"
    / "db"
    / "migrations"
    / "versions"
    / "021_seed_default_admin_password.py"
)


def load_migration():
    spec = importlib.util.spec_from_file_location("default_admin_migration", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load default admin migration")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DefaultAdminCredentialsTest(unittest.TestCase):
    def test_migration_hash_accepts_requested_default_password_without_plaintext(self):
        migration = load_migration()
        source = MIGRATION_PATH.read_text(encoding="utf-8")

        self.assertTrue(verify_password("123456", migration.DEFAULT_ADMIN_PASSWORD_HASH))
        self.assertNotIn('"123456"', source)
        self.assertNotIn("'123456'", source)

    def test_migration_is_chained_after_current_schema(self):
        migration = load_migration()

        self.assertEqual("021_seed_default_admin_password", migration.revision)
        self.assertEqual("020_add_inquiry_customer_fields", migration.down_revision)
        self.assertIn("password_hash IS NULL OR password_hash = ''", migration.SET_EMPTY_PASSWORD_SQL)
