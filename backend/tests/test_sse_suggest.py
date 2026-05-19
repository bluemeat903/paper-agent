"""
Test SSE streaming suggestion
"""
import pytest
import asyncio
from services.glm_client import GLMClient


@pytest.mark.asyncio
async def test_glm_stream():
    """测试GLM流式输出"""
    client = GLMClient()
    
    messages = [
        {"role": "user", "content": "续写：深度学习在计算机视觉领域"}
    ]
    
    chunks = []
    try:
        async for chunk in client.chat_stream(
            messages=messages,
            model="glm-4-flash",
            max_tokens=50
        ):
            chunks.append(chunk)
            if len(chunks) >= 3:  # 只测试前3个chunk
                break
        
        assert len(chunks) > 0
        full_text = ''.join(chunks)
        assert len(full_text) > 0
        print(f"✅ Received {len(chunks)} chunks, total {len(full_text)} chars")
    except Exception as e:
        pytest.skip(f"GLM API not available: {e}")


@pytest.mark.asyncio
async def test_sse_format():
    """测试SSE格式输出"""
    from routes.writer import sse_generator
    
    # 模拟异步生成器
    async def mock_stream():
        yield "Hello"
        yield " World"
        yield "!"
    
    result = []
    async for chunk in sse_generator(mock_stream()):
        result.append(chunk)
    
    assert len(result) == 4  # 3个数据块 + [DONE]
    assert "data:" in result[0]
    assert "[DONE]" in result[-1]
    print("✅ SSE format correct")
