"""Authentication router: login endpoint."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import bcrypt
from jose import jwt
from app.db.session import get_db
from app.config import get_settings
from app.auth.models import User
from app.auth.middleware import get_current_user

router = APIRouter(prefix="/api/auth", tags=["认证"])


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except (ValueError, TypeError, AttributeError):
        return False


def hash_password(plain: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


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