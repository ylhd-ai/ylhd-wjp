"""JWT authentication middleware. Injects current_user into route dependencies."""
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import get_settings
from app.db.session import get_db
from app.auth.models import User

security = HTTPBearer()


async def _get_user_from_token(token: str, db: AsyncSession) -> User:
    settings = get_settings()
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


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    return await _get_user_from_token(credentials.credentials, db)


async def get_sse_current_user(
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate EventSource requests that cannot send Authorization headers."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="SSE 请求缺少 Token",
        )
    return await _get_user_from_token(token, db)


async def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Only allow admin role."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")
    return current_user


async def require_approver(current_user: User = Depends(get_current_user)) -> User:
    """Approver and viewer accounts may enter approval endpoints; admins may not."""
    if current_user.role not in ("approver", "viewer"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前角色不能执行审批")
    return current_user
