"""
Chat routes for AI assistant
提供AI助手对话功能的API端点
"""
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    stream: bool = False


class ChatResponse(BaseModel):
    message: str
    role: str = "assistant"


@router.post("/send")
async def chat_with_assistant(request: ChatRequest):
    """
    与AI助手对话

    支持流式和非流式响应
    """
    try:
        # 验证消息
        if not request.messages:
            raise HTTPException(status_code=400, detail="消息不能为空")

        # 构建系统提示词
        system_prompt = """你是Paper Agent平台的AI助手，一个专业、友好的学术研究助手。

你的职责：
1. 帮助用户理解和使用Paper Agent平台的各项功能
2. 回答关于论文评分、写作辅助、论文浏览等功能的问题
3. 提供友好、专业的指导和建议

平台功能介绍：
- 论文评分：使用GLM-4对arXiv论文进行5维度评分（新颖性、技术深度、实证严谨性、清晰度、相关性）
- 写作工具台：提供AI辅助写作，支持文本选择改写、润色、学术化等功能
- 论文浏览：每日更新arXiv最新论文，提供智能筛选和搜索
- 上传评分：支持上传PDF、Word等格式的论文进行质量评估
- 趋势分析：查看论文评分趋势和热门论文

回答要求：
- 简洁明了，不超过3-4句话
- 专业但不失亲和力
- 如果用户问题不相关，友好地引导回平台功能
- 使用emoji让回答更生动（但不要过度使用）
"""

        # 转换消息格式
        messages = [{"role": "system", "content": system_prompt}]
        messages.extend([{"role": msg.role, "content": msg.content} for msg in request.messages])

        # 获取GLM客户端
        client = get_glm_client()

        if request.stream:
            # 流式响应
            async def generate():
                try:
                    async for chunk in client.chat_stream(
                        messages=messages,
                        model="glm-4-flash",
                        temperature=0.7,
                        top_p=0.8,
                        max_tokens=500
                    ):
                        if chunk:
                            yield f"data: {json.dumps({'text': chunk, 'done': False})}\n\n"
                    yield f"data: {json.dumps({'text': '', 'done': True})}\n\n"
                except Exception as e:
                    logger.error(f"Stream error: {e}")
                    yield f"data: {json.dumps({'error': str(e)})}\n\n"

            return StreamingResponse(
                generate(),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
            )
        else:
            # 非流式响应
            response_text = await client.chat(
                messages=messages,
                model="glm-4-flash",
                temperature=0.7,
                top_p=0.8,
                max_tokens=500
            )

            return ChatResponse(message=response_text.strip())

    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")
