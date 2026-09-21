from pathlib import Path
import os
import unittest

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from fastapi import HTTPException

from app.auth.middleware import require_business_admin, require_business_user, require_developer_admin
from app.auth.models import User


class RoleBoundaryTest(unittest.IsolatedAsyncioTestCase):
    async def test_developer_admin_cannot_enter_business_plane(self):
        user = User(role="developer_admin")
        with self.assertRaises(HTTPException) as error:
            await require_business_user(user)
        self.assertEqual(403, error.exception.status_code)

    async def test_business_admin_cannot_enter_developer_plane(self):
        user = User(role="admin")
        with self.assertRaises(HTTPException) as error:
            await require_developer_admin(user)
        self.assertEqual(403, error.exception.status_code)

    async def test_developer_admin_is_not_business_admin(self):
        user = User(role="developer_admin")
        with self.assertRaises(HTTPException) as error:
            await require_business_admin(user)
        self.assertEqual(403, error.exception.status_code)

    def test_developer_routes_are_separate_from_business_admin_routes(self):
        from app.developer import routes

        paths = {route.path for route in routes.router.routes}
        self.assertIn("/api/developer/users", paths)
        self.assertIn("/api/developer/users/{user_id}/password", paths)

    def test_role_migration_targets_user_and_follows_017(self):
        migration = Path(__file__).parents[1] / "app" / "db" / "migrations" / "versions" / "018_normalize_roles.py"
        source = migration.read_text(encoding="utf-8")
        self.assertIn('down_revision = "017_remove_system_approval"', source)
        self.assertIn("approver", source)
        self.assertIn("viewer", source)
        self.assertIn("user", source)


if __name__ == "__main__":
    unittest.main()