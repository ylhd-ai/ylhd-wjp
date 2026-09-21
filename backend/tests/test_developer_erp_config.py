import inspect
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite://")

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.db.session import Base
from app.developer import routes as developer_routes


class DeveloperErpConfigTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.sessions() as db:
            developer = User(
                wecom_userid="erp-config-developer",
                display_name="ERP Config Developer",
                password_hash="",
                role="developer_admin",
            )
            db.add(developer)
            await db.commit()
            self.developer_id = developer.id

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def test_developer_can_update_persistent_erp_runtime_config(self):
        async with self.sessions() as db:
            developer = await db.get(User, self.developer_id)
            body = SimpleNamespace(
                erp_enabled=True,
                status_sync_interval_minutes=5,
                material_sync_interval_minutes=20,
                material_sync_scan_seconds=45,
            )
            saved = await developer_routes.update_erp_config(
                body=body,
                db=db,
                developer=developer,
            )
            self.assertTrue(saved.erp_enabled)
            self.assertEqual(5, saved.status_sync_interval_minutes)
            reread = await developer_routes.get_erp_config(db=db, developer=developer)
            self.assertEqual(20, reread.material_sync_interval_minutes)
            self.assertEqual(45, reread.material_sync_scan_seconds)

    def test_runtime_config_write_requires_developer_admin(self):
        endpoint = developer_routes.update_erp_config
        dependencies = [
            parameter.default.dependency
            for parameter in inspect.signature(endpoint).parameters.values()
            if hasattr(parameter.default, "dependency")
        ]
        from app.auth.middleware import require_developer_admin
        self.assertIn(require_developer_admin, dependencies)


if __name__ == "__main__":
    unittest.main()