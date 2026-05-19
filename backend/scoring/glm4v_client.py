"""
GLM-4V 多模态客户端
支持图片+文本的联合理解，用于论文评分
"""

import base64
import logging
from typing import List, Dict, Optional
from pathlib import Path

try:
    from zhipuai import ZhipuAI
    HAS_ZHIPUAI = True
except ImportError:
    HAS_ZHIPUAI = False
    logging.warning("zhipuai not available, GLM-4V features disabled")

logger = logging.getLogger(__name__)


class GLM4VClient:
    """
    GLM-4V 多模态客户端

    功能：
    - 支持图片URL和Base64两种输入
    - 支持多轮对话
    - 支持流式和非流式输出
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "glm-4v-plus-0111",  # 或 "glm-4v-flash" (免费但不支持base64)
        temperature: float = 0.8,
        max_tokens: int = 2000
    ):
        """
        初始化GLM-4V客户端

        Args:
            api_key: API密钥（如果不提供，从环境变量读取）
            model: 模型名称
                - glm-4v-plus-0111: 支持5张图片+视频+base64（推荐用于本地图片）
                - glm-4v-flash: 免费，单图，仅支持URL（不支持base64）
            temperature: 采样温度 [0.0, 1.0]
            max_tokens: 最大输出tokens
        """
        if not HAS_ZHIPUAI:
            raise ImportError("Please install: pip install zhipuai")

        import os
        if api_key is None:
            api_key = os.getenv("ZHIPUAI_API_KEY")
            if not api_key:
                raise ValueError("未提供api_key，请通过参数或环境变量提供")

        self.client = ZhipuAI(api_key=api_key)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        logger.info(f"GLM-4V Client initialized with model: {model}")

    def encode_image_base64(self, image_path: str) -> str:
        """
        将图片编码为base64 data URI

        Args:
            image_path: 图片路径

        Returns:
            base64编码的data URI字符串 (e.g., "data:image/png;base64,iVBORw0...")
        """
        import imghdr

        # 检测图片类型
        img_type = imghdr.what(image_path)
        if img_type is None:
            # 从扩展名推断
            ext = Path(image_path).suffix.lower().lstrip('.')
            img_type = ext if ext in ['png', 'jpg', 'jpeg', 'gif', 'webp'] else 'png'

        # 标准化MIME类型
        mime_map = {
            'jpg': 'jpeg',
            'jpeg': 'jpeg',
            'png': 'png',
            'gif': 'gif',
            'webp': 'webp'
        }
        mime_type = mime_map.get(img_type, 'png')

        with open(image_path, 'rb') as img_file:
            b64_data = base64.b64encode(img_file.read()).decode('utf-8')
            return f"data:image/{mime_type};base64,{b64_data}"

    def create_image_content(
        self,
        image_source: str,
        is_url: bool = True
    ) -> Dict:
        """
        创建图片content块

        Args:
            image_source: 图片URL或本地路径
            is_url: True表示URL，False表示本地路径(会转base64)

        Returns:
            图片content字典
        """
        if is_url:
            return {
                "type": "image_url",
                "image_url": {
                    "url": image_source
                }
            }
        else:
            # 本地图片转base64 data URI
            img_data_uri = self.encode_image_base64(image_source)
            return {
                "type": "image_url",
                "image_url": {
                    "url": img_data_uri  # data:image/png;base64,<base64_string>
                }
            }

    def chat(
        self,
        text: str,
        images: Optional[List[str]] = None,
        images_are_urls: bool = True,
        stream: bool = False
    ) -> str:
        """
        单轮对话（图片+文本）

        Args:
            text: 文本提示
            images: 图片列表（URL或本地路径）
            images_are_urls: True表示images是URL列表
            stream: 是否流式输出

        Returns:
            模型响应文本
        """
        # 构建content
        content = []

        # 添加图片
        if images:
            for img in images:
                content.append(
                    self.create_image_content(img, is_url=images_are_urls)
                )

        # 添加文本
        content.append({
            "type": "text",
            "text": text
        })

        # 调用API
        messages = [
            {
                "role": "user",
                "content": content
            }
        ]

        return self._call_api(messages, stream=stream)

    def multi_turn_chat(
        self,
        messages: List[Dict],
        stream: bool = False
    ) -> str:
        """
        多轮对话

        Args:
            messages: 消息列表，格式见GLM-4V文档
            stream: 是否流式输出

        Returns:
            模型响应文本
        """
        return self._call_api(messages, stream=stream)

    def _call_api(
        self,
        messages: List[Dict],
        stream: bool = False
    ) -> str:
        """
        调用GLM-4V API

        Args:
            messages: 消息列表
            stream: 是否流式输出

        Returns:
            模型响应文本
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=stream
            )

            if stream:
                # 流式输出
                result = []
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        result.append(chunk.choices[0].delta.content)
                return ''.join(result)
            else:
                # 非流式
                return response.choices[0].message.content

        except Exception as e:
            logger.error(f"GLM-4V API call failed: {e}")
            raise

    def analyze_paper_figures(
        self,
        figure_paths: List[str],
        paper_title: str,
        paper_abstract: str
    ) -> Dict[str, str]:
        """
        分析论文图表

        Args:
            figure_paths: 图表图片路径列表
            paper_title: 论文标题
            paper_abstract: 论文摘要

        Returns:
            分析结果字典 {
                'overall_analysis': '总体分析',
                'figure_insights': ['图1洞察', '图2洞察', ...],
                'technical_depth': '技术深度评估',
                'innovation_signals': '创新性信号'
            }
        """
        if not figure_paths:
            return {
                'overall_analysis': 'No figures provided',
                'figure_insights': [],
                'technical_depth': 'Unknown',
                'innovation_signals': 'No visual evidence'
            }

        # 构建分析prompt
        prompt = f"""# 论文视觉分析任务

**论文标题**: {paper_title}

**摘要**: {paper_abstract[:500]}...

请分析提供的论文图表，回答以下问题：

1. **总体印象**: 图表质量、专业性、清晰度如何？
2. **技术深度**: 从图表复杂度、实验设计、数学公式等推断技术深度
3. **创新性信号**:
   - 是否有新颖的架构图/流程图？
   - 实验结果是否显示显著提升？
   - 是否有消融实验或详细对比？
4. **实验质量**:
   - 数据集规模和多样性
   - 对比方法的全面性
   - 结果的置信区间/误差棒

请以JSON格式输出：
{{
    "overall_analysis": "总体评价（1-2句话）",
    "technical_depth": "high | medium | low",
    "innovation_signals": ["信号1", "信号2", ...],
    "experiment_quality": "excellent | good | fair | poor",
    "key_findings": ["发现1", "发现2", ...]
}}
"""

        # 调用GLM-4V
        try:
            response = self.chat(
                text=prompt,
                images=figure_paths,
                images_are_urls=False,  # 本地路径
                stream=False
            )

            # 尝试解析JSON
            import json
            try:
                result = json.loads(response)
                return result
            except json.JSONDecodeError:
                # 如果不是有效JSON，返回原始文本
                return {
                    'overall_analysis': response[:200],
                    'figure_insights': [response],
                    'technical_depth': 'medium',
                    'innovation_signals': 'See overall_analysis'
                }

        except Exception as e:
            logger.error(f"Figure analysis failed: {e}")
            return {
                'overall_analysis': f'Analysis failed: {str(e)}',
                'figure_insights': [],
                'technical_depth': 'unknown',
                'innovation_signals': 'Error'
            }


def get_glm4v_client(
    api_key: Optional[str] = None,
    model: str = "glm-4v-plus-0111"  # 默认使用plus版本（支持base64本地图片）
) -> GLM4VClient:
    """
    获取GLM-4V客户端实例

    Args:
        api_key: API密钥
        model: 模型名称
            - glm-4v-plus-0111: 支持本地图片base64（推荐）
            - glm-4v-flash: 免费但仅支持URL

    Returns:
        GLM4VClient实例
    """
    return GLM4VClient(api_key=api_key, model=model)


# 示例用法
if __name__ == "__main__":
    # 测试
    client = get_glm4v_client()

    # 单图分析
    response = client.chat(
        text="请描述这个图表的主要内容",
        images=["path/to/figure1.png"],
        images_are_urls=False
    )
    print(response)
