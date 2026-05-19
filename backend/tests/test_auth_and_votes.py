"""
Test authentication and user interactions
"""
import pytest
from httpx import AsyncClient
from app import app


@pytest.mark.asyncio
async def test_register_and_login():
    """测试用户注册和登录"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        # 注册
        register_data = {
            "email": f"test_{pytest.__version__}@example.com",
            "password": "TestPassword123!",
            "display_name": "Test User"
        }
        
        response = await client.post("/api/auth/register", json=register_data)
        if response.status_code == 400 and "已被注册" in response.json().get("detail", ""):
            pytest.skip("User already exists")
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        assert "user" in data
        
        # 登录
        login_data = {
            "email": register_data["email"],
            "password": register_data["password"]
        }
        
        response = await client.post("/api/auth/login", json=login_data)
        assert response.status_code == 200
        data = response.json()
        assert "user" in data
        assert "access_token" in response.cookies
        print("✅ Register and login successful")


@pytest.mark.asyncio
async def test_vote_and_favorite():
    """测试点赞和收藏（需要登录）"""
    # 这个测试需要完整的数据库和认证设置
    # 仅作为示例框架
    pytest.skip("Requires full database setup")
