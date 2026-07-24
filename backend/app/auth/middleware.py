"""JWT authentication middleware. Injects current_user into route dependencies."""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import get_settings
from app.db.session import get_db
from app.auth.models import User

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
        user_id: int = payload.get("user_id")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token 中缺少 user_id",
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token 无效或已过期",
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账号已被冻结",
        )
    return user


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Only allow admin role."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user


async def require_admin_or_viewer(current_user: User = Depends(get_current_user)) -> User:
    """Allow admin or viewer role."""
    if current_user.role not in ("admin", "viewer"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员或观察者权限")
    return current_user


async def require_approver(current_user: User = Depends(get_current_user)) -> User:
    """Only allow approver or admin role."""
    if current_user.role not in ("approver", "admin", "viewer"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要审批权限，请先分配审批节点")
    return current_user
