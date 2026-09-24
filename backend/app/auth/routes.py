"""Authentication router: login endpoint."""

import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from jose import jwt
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.middleware import get_current_user
from app.auth.models import User
from app.auth.service import change_password as update_password, hash_password, verify_password
from app.config import get_settings
from app.db.session import get_db

router = APIRouter(prefix="/api/auth", tags=["认证"])


class LoginRequest(BaseModel):
    wecom_userid: str
    password: str
    force: bool = False


class UserInfo(BaseModel):
    id: int
    name: str
    role: str
    wecom_userid: str
    can_create_orders: bool = False


class LoginResponse(BaseModel):
    token: str
    user: UserInfo


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class PasswordChangeResponse(BaseModel):
    detail: str


class LogoutResponse(BaseModel):
    detail: str


class SessionStatusResponse(BaseModel):
    status: str
    last_seen_at: datetime | None = None


class SessionTouchResponse(BaseModel):
    token: str
    last_seen_at: datetime


def _user_info(user: User) -> UserInfo:
    return UserInfo(
        id=user.id,
        name=user.display_name,
        role=user.role,
        wecom_userid=user.wecom_userid,
        can_create_orders=user.can_create_orders,
    )


def _issue_token(user: User, session_id: str, expires_at: datetime) -> str:
    settings = get_settings()
    return jwt.encode(
        {
            "user_id": user.id,
            "wecom_userid": user.wecom_userid,
            "role": user.role,
            "session_id": session_id,
            "exp": expires_at,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    user = await db.scalar(select(User).where(User.wecom_userid == body.wecom_userid).with_for_update())
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="密码错误")
    if user.wecom_status != 1:
        raise HTTPException(status_code=403, detail="企业微信账号已被禁用，请联系管理员")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被冻结")

    now = datetime.utcnow()
    if (
        user.active_session_id
        and user.active_session_expires_at
        and user.active_session_expires_at > now
        and not body.force
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ACTIVE_SESSION_EXISTS",
                "message": "该账号已有其他地方登录，是否强行登录",
                "last_seen_at": user.active_session_last_seen_at.isoformat() if user.active_session_last_seen_at else None,
            },
        )

    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    idle_deadline = now + timedelta(minutes=settings.session_idle_timeout_minutes)
    session_id = secrets.token_urlsafe(32)
    user.active_session_id = session_id
    user.active_session_expires_at = idle_deadline
    user.active_session_last_seen_at = now
    await db.flush()
    token = _issue_token(user, session_id, expire)
    return LoginResponse(token=token, user=_user_info(user))


@router.get("/me", response_model=UserInfo)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return current authenticated user info."""
    return _user_info(current_user)


@router.get("/session-status", response_model=SessionStatusResponse)
async def session_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return SessionStatusResponse(status="active", last_seen_at=current_user.active_session_last_seen_at)


@router.post("/session-touch", response_model=SessionTouchResponse)
async def session_touch(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    now = datetime.utcnow()
    current_user.active_session_last_seen_at = now
    current_user.active_session_expires_at = now + timedelta(minutes=settings.session_idle_timeout_minutes)
    await db.flush()
    token = _issue_token(
        current_user,
        current_user.active_session_id,
        now + timedelta(minutes=settings.jwt_expire_minutes),
    )
    return SessionTouchResponse(token=token, last_seen_at=now)


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.active_session_id = None
    current_user.active_session_expires_at = None
    current_user.active_session_last_seen_at = None
    await db.flush()
    return LogoutResponse(detail="已退出登录")


@router.put("/password", response_model=PasswordChangeResponse)
async def change_password(
    body: PasswordChangeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the current user's local password."""
    try:
        update_password(current_user, body.current_password, body.new_password)
        await db.flush()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return PasswordChangeResponse(detail="密码修改成功")
