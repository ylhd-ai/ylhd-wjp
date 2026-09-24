"""JWT authentication middleware. Injects current_user into route dependencies."""

from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import User
from app.config import get_settings
from app.db.session import get_db

security = HTTPBearer()
BUSINESS_ROLES = frozenset({"admin", "user", "viewer", "approver"})


async def _get_user_from_token(token: str, db: AsyncSession) -> User:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id: int | None = payload.get("user_id")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"code": "TOKEN_INVALID", "message": "登录信息缺少用户标识"},
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_INVALID", "message": "Token 无效或已过期"},
        )

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_INVALID", "message": "用户不存在"},
        )
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_INVALID", "message": "登录信息已失效，请重新登录"},
        )
    if user.active_session_id != session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "SESSION_REPLACED", "message": "账号已在其他地方登录"},
        )
    now = datetime.utcnow()
    idle_deadline = (
        user.active_session_last_seen_at + timedelta(minutes=settings.session_idle_timeout_minutes)
        if user.active_session_last_seen_at
        else None
    )
    if (
        user.active_session_expires_at and user.active_session_expires_at <= now
    ) or (idle_deadline and idle_deadline <= now):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_INVALID", "message": "会话已过期，请重新登录"},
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


async def require_business_user(current_user: User = Depends(get_current_user)) -> User:
    """Allow business users and business administrators, never technical administrators."""
    if current_user.role == "developer_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="开发者管理员不能访问业务数据")
    if current_user.role not in BUSINESS_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="当前账号未配置业务身份")
    return current_user


async def require_business_admin(current_user: User = Depends(get_current_user)) -> User:
    """Only allow the business administrator plane."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要业务管理员权限")
    return current_user


async def require_developer_admin(current_user: User = Depends(get_current_user)) -> User:
    """Only allow the technical account and runtime administration plane."""
    if current_user.role != "developer_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要开发者管理员权限")
    return current_user


async def require_business_sse_user(current_user: User = Depends(get_sse_current_user)) -> User:
    """Business-plane guard for EventSource requests."""
    if current_user.role == "developer_admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="开发者管理员不能访问业务数据")
    return current_user
