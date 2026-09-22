"""Authentication business logic shared by authentication routes."""
import bcrypt

from app.auth.models import User


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except (ValueError, TypeError, AttributeError):
        return False


def hash_password(plain: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def change_password(user: User, current_password: str, new_password: str) -> None:
    """Validate and replace the current user's password hash."""
    if not verify_password(current_password, user.password_hash):
        raise ValueError("旧密码错误")
    if len(new_password) < 6:
        raise ValueError("新密码至少需要6位")
    if new_password == current_password:
        raise ValueError("新密码不能与旧密码相同")
    user.password_hash = hash_password(new_password)
