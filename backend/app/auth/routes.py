"""Authentication router: login endpoint."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from jose import jwt
from app.db.session import get_db
from app.config import get_settings
from app.auth.models import User
from app.auth.middleware import get_current_user
from app.auth.service import change_password as update_password, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["认证"])


class LoginRequest(BaseModel):
    wecom_userid: str
    password: str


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


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()

    result = await db.execute(
        select(User).where(User.wecom_userid == body.wecom_userid)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")

    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="密码错误")

    if user.wecom_status != 1:
        raise HTTPException(status_code=403, detail="企业微信账号已被禁用，请联系管理员")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被管理员冻结")

    expire = datetime.utcnow() + timedelta(minutes=settings.jwt_expire_minutes)
    token = jwt.encode(
        {
            "user_id": user.id,
            "wecom_userid": user.wecom_userid,
            "role": user.role,
            "exp": expire,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )

    return LoginResponse(
        token=token,
        user=UserInfo(
            id=user.id,
            name=user.display_name,
            role=user.role,
            wecom_userid=user.wecom_userid,
            can_create_orders=user.can_create_orders,
        ),
    )


@router.get("/me", response_model=UserInfo)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return current authenticated user info."""
    return UserInfo(
        id=current_user.id,
        name=current_user.display_name,
        role=current_user.role,
        wecom_userid=current_user.wecom_userid,
        can_create_orders=current_user.can_create_orders,
    )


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
