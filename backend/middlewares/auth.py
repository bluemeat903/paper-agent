"""
JWT Authentication middleware
"""
import jwt
import logging
from datetime import datetime, timedelta
from typing import Optional
from fastapi import HTTPException, Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from passlib.context import CryptContext
from models import User
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# JWT设置
SECRET_KEY = settings.jwt_secret if hasattr(settings, 'jwt_secret') else "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7


def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Bcrypt has a maximum password length of 72 bytes
    # Truncate password to 72 bytes to match hashing behavior
    password_bytes = plain_password.encode('utf-8')
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
        plain_password = password_bytes.decode('utf-8', errors='ignore')
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    # Bcrypt has a maximum password length of 72 bytes
    # Truncate password to 72 bytes to avoid errors
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        password_bytes = password_bytes[:72]
        password = password_bytes.decode('utf-8', errors='ignore')
    return pwd_context.hash(password)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None


async def get_current_user(request: Request) -> Optional[User]:
    """
    从请求中获取当前用户（通过JWT）
    支持Cookie和Authorization header两种方式
    """
    token = None

    # 1. 尝试从Cookie获取
    token = request.cookies.get("access_token")

    # 2. 尝试从Authorization header获取
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]

    if not token:
        return None

    payload = decode_access_token(token)
    if not payload:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    # 从数据库获取用户（简化版，实际应该注入session）
    # 这里返回一个简单的User对象
    return User(
        id=int(user_id),
        email=payload.get("email", ""),
        display_name=payload.get("display_name", ""),
        role=payload.get("role", "user"),
        password_hash="",
        created_at=datetime.utcnow()
    )


async def require_login(request: Request) -> User:
    """
    要求用户登录（依赖项）
    """
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    return user


async def require_admin(request: Request) -> User:
    """
    要求管理员权限
    """
    user = await require_login(request)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
