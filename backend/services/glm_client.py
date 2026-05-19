"""
GLM-4V API client for synchronous and streaming chat completions
"""
import httpx
import logging
import json
import asyncio
from typing import Optional, AsyncGenerator
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class GLMClient:
    """Client for GLM-4V API"""

    def __init__(self):
        self.endpoint = settings.glm_endpoint
        self.api_key = settings.glm_api_key
        self.timeout = settings.glm_timeout

    async def chat(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        retry_on_error: bool = True
    ) -> str:
        """
        Send chat completion request to GLM-4V API

        Args:
            messages: List of message dicts with role and content
            model: Model name (default: glm-4v-flash)
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter
            max_tokens: Maximum tokens to generate
            retry_on_error: Whether to retry once on error

        Returns:
            Assistant's text response

        Raises:
            httpx.HTTPError: On API error
            ValueError: If API key is not set
        """
        if not self.api_key:
            raise ValueError("GLM_API_KEY is not set in environment")

        model = model or settings.glm_model
        temperature = temperature if temperature is not None else settings.glm_temperature
        top_p = top_p if top_p is not None else settings.glm_top_p
        max_tokens = max_tokens or settings.glm_max_tokens

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json; charset=UTF-8"
        }

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "stream": False
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.info(f"Calling GLM API with model {model}")
                response = await client.post(
                    self.endpoint,
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()

                # Check finish reason
                finish_reason = data.get("choices", [{}])[0].get("finish_reason", "")
                if finish_reason in ["sensitive", "network_error"]:
                    logger.warning(f"GLM API returned finish_reason: {finish_reason}")
                    if retry_on_error:
                        logger.info("Retrying with lower temperature...")
                        return await self.chat(
                            messages,
                            model,
                            temperature=max(0.1, temperature - 0.1),
                            top_p=top_p,
                            max_tokens=max_tokens,
                            retry_on_error=False
                        )

                # Extract content
                content = data["choices"][0]["message"]["content"]

                # Handle list format (multimodal response)
                if isinstance(content, list):
                    text = "".join([
                        item.get("text", "")
                        for item in content
                        if item.get("type") == "text"
                    ])
                else:
                    text = str(content)

                logger.info(f"GLM API response received, length: {len(text)}")
                return text

        except httpx.HTTPError as e:
            logger.error(f"GLM API error: {e}")
            if retry_on_error and hasattr(e, 'response') and e.response is not None:
                logger.info("Retrying once after HTTP error...")
                return await self.chat(
                    messages,
                    model,
                    temperature,
                    top_p,
                    max_tokens,
                    retry_on_error=False
                )
            raise

    def _extract_json_from_text(self, text: str) -> str:
        """
        Extract JSON from various text formats

        Handles:
        - Plain JSON
        - JSON in ```json...``` blocks
        - JSON in ```...``` blocks
        - JSON with leading/trailing text
        """
        text = text.strip()

        # Try to extract from markdown code blocks first
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end != -1:
                return text[start:end].strip()

        if "```" in text:
            start = text.find("```") + 3
            # Skip language identifier if present
            newline = text.find("\n", start)
            if newline != -1 and newline < start + 20:
                start = newline + 1
            end = text.find("```", start)
            if end != -1:
                return text[start:end].strip()

        # Try to find JSON object boundaries
        # Look for { ... } that might be the JSON
        first_brace = text.find("{")
        if first_brace != -1:
            # Find the matching closing brace
            brace_count = 0
            for i in range(first_brace, len(text)):
                if text[i] == "{":
                    brace_count += 1
                elif text[i] == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        return text[first_brace:i+1].strip()

        # Return as is if nothing worked
        return text

    async def chat_json(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        **kwargs
    ) -> dict:
        """
        Chat and parse response as JSON

        Returns:
            Parsed JSON dict

        Raises:
            json.JSONDecodeError: If response is not valid JSON
        """
        text = await self.chat(messages, model, **kwargs)

        # Extract JSON from text
        json_text = self._extract_json_from_text(text)

        # Fix common JSON issues from GLM responses
        # Replace Chinese quotation marks with standard quotes
        json_text = json_text.replace('「', '"').replace('」', '"')
        json_text = json_text.replace('"', '"').replace('"', '"')

        # Fix malformed array syntax: ["a"], ["b"] -> ["a", "b"]
        # This commonly occurs in evidence_spans, highlights, and risks fields
        import re
        json_text = re.sub(r'"\s*\]\s*,\s*\[\s*"', '", "', json_text)

        try:
            return json.loads(json_text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON. Raw response: {text}")
            logger.error(f"Extracted JSON: {json_text}")
            logger.error(f"JSON parse error: {e}")
            raise

    async def chat_stream(
        self,
        messages: list[dict],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_tokens: Optional[int] = None,
        retry_on_error: bool = True,
        max_retries: int = 2
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion from GLM-4V API

        Args:
            messages: List of message dicts with role and content
            model: Model name (default: glm-4-flash for streaming)
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter
            max_tokens: Maximum tokens to generate
            retry_on_error: Whether to retry on error
            max_retries: Maximum retry attempts

        Yields:
            Text chunks as they arrive

        Raises:
            httpx.HTTPError: On API error
            ValueError: If API key is not set
        """
        if not self.api_key:
            raise ValueError("GLM_API_KEY is not set in environment")

        model = model or "glm-4-flash"  # 流式推荐 flash 模型
        temperature = temperature if temperature is not None else 0.2
        top_p = top_p if top_p is not None else 0.6
        max_tokens = max_tokens or 2048

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json; charset=UTF-8"
        }

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "stream": True,
            "do_sample": False  # 确定性生成
        }

        retry_count = 0
        last_error = None

        while retry_count <= max_retries:
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    logger.info(f"Starting GLM streaming with model {model} (attempt {retry_count + 1})")

                    async with client.stream(
                        "POST",
                        self.endpoint,
                        headers=headers,
                        json=payload
                    ) as response:
                        response.raise_for_status()

                        # 逐行读取 SSE 流
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if not line or line == "data: [DONE]":
                                continue

                            if line.startswith("data: "):
                                data_str = line[6:]  # 去掉 "data: "
                                try:
                                    data = json.loads(data_str)
                                    choices = data.get("choices", [])
                                    if choices:
                                        delta = choices[0].get("delta", {})
                                        content = delta.get("content", "")

                                        # 处理多模态内容
                                        if isinstance(content, list):
                                            text = "".join([
                                                item.get("text", "")
                                                for item in content
                                                if item.get("type") == "text"
                                            ])
                                        else:
                                            text = str(content) if content else ""

                                        if text:
                                            yield text

                                        # 检查 finish_reason
                                        finish_reason = choices[0].get("finish_reason")
                                        if finish_reason:
                                            logger.info(f"Stream finished: {finish_reason}")
                                            if finish_reason in ["sensitive", "network_error"]:
                                                raise Exception(f"Stream error: {finish_reason}")
                                            return  # 正常结束

                                except json.JSONDecodeError as e:
                                    logger.warning(f"Failed to parse SSE chunk: {data_str[:100]}")
                                    continue

                        # 流正常结束
                        return

            except Exception as e:
                last_error = e
                logger.warning(f"Stream error (attempt {retry_count + 1}/{max_retries + 1}): {e}")

                if retry_count < max_retries and retry_on_error:
                    retry_count += 1
                    await asyncio.sleep(1.2)  # 等待后重试
                    # 降温重试
                    temperature = max(0.1, temperature - 0.1)
                    payload["temperature"] = temperature
                else:
                    raise Exception(f"Stream failed after {retry_count + 1} attempts: {last_error}")


# Global client instance
_client: Optional[GLMClient] = None


def get_glm_client() -> GLMClient:
    """Get or create global GLM client instance"""
    global _client
    if _client is None:
        _client = GLMClient()
    return _client
