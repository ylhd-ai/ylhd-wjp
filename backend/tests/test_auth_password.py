"""Tests for self-service password changes."""
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite+aiosqlite://"

import bcrypt
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.models import User
from app.auth import service
from app.db.session import Base


class AuthPasswordTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def asyncTearDown(self):
        await self.engine.dispose()

    async def _seed_user(self):
        async with self.sessions() as db:
            user = User(
                wecom_userid="password-user",
                display_name="Password User",
                password_hash=bcrypt.hashpw(b"old-password", bcrypt.gensalt()).decode(),
                role="user",
                can_create_orders=True,
            )
            db.add(user)
            await db.commit()
            return user.id

    async def test_correct_current_password_updates_only_password_hash(self):
        user_id = await self._seed_user()
        async with self.sessions() as db:
            user = await db.get(User, user_id)
            original = (user.display_name, user.wecom_userid, user.role, user.can_create_orders)

            service.change_password(user, "old-password", "new-password")

            self.assertTrue(bcrypt.checkpw(b"new-password", user.password_hash.encode()))
            self.assertEqual(original, (user.display_name, user.wecom_userid, user.role, user.can_create_orders))

    async def test_wrong_current_password_is_rejected(self):
        user_id = await self._seed_user()
        async with self.sessions() as db:
            user = await db.get(User, user_id)
            with self.assertRaises(ValueError):
                service.change_password(user, "wrong-password", "new-password")

    async def test_short_new_password_is_rejected(self):
        user_id = await self._seed_user()
        async with self.sessions() as db:
            user = await db.get(User, user_id)
            with self.assertRaises(ValueError):
                service.change_password(user, "old-password", "short")

    async def test_same_password_is_rejected(self):
        user_id = await self._seed_user()
        async with self.sessions() as db:
            user = await db.get(User, user_id)
            with self.assertRaises(ValueError):
                service.change_password(user, "old-password", "old-password")
