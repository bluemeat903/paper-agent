"""
Tests for writer suggest endpoint (SSE streaming)
"""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient


@pytest.mark.asyncio
async def test_suggest_stream():
    """Test streaming suggest endpoint"""
    from app import app
    from services.glm_client import GLMClient

    # Mock GLM stream response
    async def mock_stream(*args, **kwargs):
        yield "这是"
        yield "一个"
        yield "测试"
        yield "建议"

    with patch.object(GLMClient, 'chat_stream', new=mock_stream):
        client = TestClient(app)

        response = client.post(
            "/api/suggest",
            json={
                "mode": "doc",
                "tone": "academic_rigorous",
                "cursor_context": "这是一段测试文本"
            },
            headers={"Accept": "text/event-stream"}
        )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        # 检查SSE格式
        content = response.text
        assert "data:" in content
        assert "[DONE]" in content


@pytest.mark.asyncio
async def test_suggest_invalid_mode():
    """Test suggest with invalid mode"""
    from app import app
    client = TestClient(app)

    response = client.post(
        "/api/suggest",
        json={
            "mode": "invalid",
            "tone": "academic_rigorous",
            "cursor_context": "test"
        }
    )

    assert response.status_code == 400
    assert "mode" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_suggest_invalid_tone():
    """Test suggest with invalid tone"""
    from app import app
    client = TestClient(app)

    response = client.post(
        "/api/suggest",
        json={
            "mode": "doc",
            "tone": "invalid_tone",
            "cursor_context": "test"
        }
    )

    assert response.status_code == 400
    assert "tone" in response.json()["detail"].lower()
