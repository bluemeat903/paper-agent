"""
User authentication routes
"""
import logging
from fastapi import APIRouter, HTTPException, Response, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr
import bleach

from db import get_session
from models import User
from middlewares.auth import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_current_user
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    display_name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/register")
async def register(
    request: RegisterRequest,
    session: AsyncSession = Depends(get_session)
):
    """用户注册"""
    # 检查邮箱是否已存在
    stmt = select(User).where(User.email == request.email)
    result = await session.execute(stmt)
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(status_code=400, detail="该邮箱已被注册")

    # 清洗display_name
    clean_name = bleach.clean(request.display_name, tags=[], strip=True)[:50]

    # 创建用户
    hashed_password = get_password_hash(request.password)
    new_user = User(
        email=request.email,
        password_hash=hashed_password,
        display_name=clean_name,
        role="user"
    )

    session.add(new_user)
    await session.commit()
    await session.refresh(new_user)

    logger.info(f"New user registered: {request.email}")

    return {
        "success": True,
        "user": {
            "id": new_user.id,
            "email": new_user.email,
            "display_name": new_user.display_name
        }
    }


@router.post("/login")
async def login(
    request: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session)
):
    """用户登录"""
    # 查找用户
    stmt = select(User).where(User.email == request.email)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")

    # 生成JWT
    access_token = create_access_token(data={
        "sub": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role
    })

    # 设置httpOnly Cookie
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=7 * 24 * 3600,  # 7 days
        samesite="lax"
    )

    logger.info(f"User logged in: {user.email}")

    return {
        "success": True,
        "user": {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "role": user.role
        }
    }


@router.post("/logout")
async def logout(response: Response):
    """用户登出"""
    response.delete_cookie("access_token")
    return {"success": True}


@router.get("/me")
async def get_current_user_info(request: Request):
    """获取当前用户信息"""
    user = await get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="未登录")

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role
    }
