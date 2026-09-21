"""Bootstrap one developer administrator from deployment environment variables.

Usage:
    DEVELOPER_ADMIN_USERID=developer_admin \
    DEVELOPER_ADMIN_NAME="开发者管理员" \
    DEVELOPER_ADMIN_PASSWORD="..." \
    python -m scripts.create_developer_admin

The command is intentionally manual. It never changes an existing account and
never prints the password.
"""
import asyncio
import os

from sqlalchemy import select

from app.auth.models import User
from app.auth.routes import hash_password
from app.db.session import async_session


async def create_developer_admin() -> None:
    userid = os.environ.get("DEVELOPER_ADMIN_USERID", "").strip()
    display_name = os.environ.get("DEVELOPER_ADMIN_NAME", "").strip()
    password = os.environ.get("DEVELOPER_ADMIN_PASSWORD", "")
    if not userid or not display_name or len(password) < 6:
        raise SystemExit(
            "DEVELOPER_ADMIN_USERID、DEVELOPER_ADMIN_NAME 和至少 6 位 DEVELOPER_ADMIN_PASSWORD 必须通过环境变量提供"
        )

    async with async_session() as db:
        existing = await db.scalar(select(User).where(User.wecom_userid == userid))
        if existing is not None:
            raise SystemExit("目标账号已存在；请由开发者管理员在账号管理页面维护，不自动覆盖现有身份")
        db.add(User(
            wecom_userid=userid,
            display_name=display_name,
            password_hash=hash_password(password),
            role="developer_admin",
            is_active=True,
            wecom_status=1,
            can_create_orders=False,
        ))
        await db.commit()
    print(f"开发者管理员账号已创建：{userid}")


if __name__ == "__main__":
    asyncio.run(create_developer_admin())