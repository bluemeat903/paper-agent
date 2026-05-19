"""
Single Scorer - 单篇论文评分器
对单篇论文进行6维度评分，支持文本和视觉模式
"""

import json
import logging
from pathlib import Path
from typing import Dict, Optional
import sys
import os

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)


class SingleScorer:
    """
    单篇论文评分器

    根据rubric对单篇论文进行6维度评分
    """

    def __init__(self, rubric: Dict, use_vision: bool = True):
        """
        Args:
            rubric: 评分规则字典
            use_vision: 是否使用视觉模型
        """
        self.rubric = rubric
        self.use_vision = use_vision
        self.glm_client = get_glm_client()

    async def score_single(
        self,
        paper_data: Dict,
        category: str,
        prompt_template_path: str = None
    ) -> Dict:
        """
        评分单篇论文

        Args:
            paper_data: 论文数据（来自reader）
                {
                    'title': str,
                    'abstract': str,
                    'evidence_snippets': str,
                    'page_images': List[str],  # base64
                    'metadata': dict
                }
            category: 子类名称
            prompt_template_path: Prompt模板路径

        Returns:
            {
                "scores": {
                    "architecture_primitive": float,
                    "alignment_posttrain": float,
                    "reasoning_method": float,
                    "engineering_practicality": float,
                    "evidence_repro": float,
                    "responsibility_fairness": float
                },
                "WPS": float,
                "takeaway": str,
                "risk_flags": List[str],
                "audit": {
                    "evidence_used": List[str],
                    "uncertainties": str
                }
            }
        """
        # 读取prompt模板
        if prompt_template_path is None:
            prompt_template_path = Path(__file__).parent.parent / "prompts" / "single_score.md"

        with open(prompt_template_path, 'r', encoding='utf-8') as f:
            template = f.read()

        # 构建消息
        messages = self._build_messages(template, paper_data, category)

        # 选择模型
        model = "glm-4v-plus" if self.use_vision and paper_data.get('page_images') else "glm-4-plus"

        logger.info(f"Scoring paper with model {model}")

        try:
            response = await self.glm_client.chat_json(
                messages=messages,
                model=model,
                temperature=0.4
            )

            # 计算加权总分
            if 'WPS' not in response or response['WPS'] == 0:
                response['WPS'] = self._calculate_wps(response.get('scores', {}))

            # 添加模型信息
            response['_model_used'] = model

            logger.info(f"Scored paper: WPS={response.get('WPS', 0):.2f}")

            return response

        except Exception as e:
            logger.error(f"Failed to score paper: {e}")
            return self._get_default_score()

    def _build_messages(self, template: str, paper_data: Dict, category: str) -> list:
        """
        构建消息列表

        Args:
            template: Prompt模板
            paper_data: 论文数据
            category: 子类

        Returns:
            消息列表
        """
        # 提取维度定义
        dimension_defs = self._format_dimension_defs()

        # 提取正面证据模式
        positive_patterns = self._format_positive_patterns()

        # 构建用户消息文本
        user_text = f"""
【子类】{category}

【论文元信息】
- 标题：{paper_data.get('title', 'N/A')}
- 摘要：{paper_data.get('abstract', 'N/A')}

【高价值证据片段】
{paper_data.get('evidence_snippets', 'N/A')}

【你应寻找的证据模式（只读，不要复述）】
{positive_patterns}

---

请严格按照JSON格式输出评分结果。
"""

        # 如果有图像且使用视觉模型
        if self.use_vision and paper_data.get('page_images'):
            # 构建多模态消息
            content = [{"type": "text", "text": user_text}]

            # 添加图像（最多5张）
            for img_b64 in paper_data['page_images'][:5]:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_b64}"
                    }
                })

            messages = [
                {"role": "system", "content": self._extract_system_prompt(template, dimension_defs)},
                {"role": "user", "content": content}
            ]
        else:
            # 纯文本消息
            messages = [
                {"role": "system", "content": self._extract_system_prompt(template, dimension_defs)},
                {"role": "user", "content": user_text}
            ]

        return messages

    def _extract_system_prompt(self, template: str, dimension_defs: str) -> str:
        """从模板中提取SYSTEM部分"""
        if "## SYSTEM" in template:
            parts = template.split("## 评分维度")
            system_part = parts[0].replace("# Single Paper Scoring Prompt", "").replace("## SYSTEM", "").strip()
            return system_part + "\n\n## 评分维度\n" + dimension_defs
        return template

    def _format_dimension_defs(self) -> str:
        """格式化维度定义"""
        defs = []
        for dim in self.rubric.get('dimension_defs', []):
            defs.append(f"- **{dim['name']}** (权重: {dim.get('weight_hint', 0):.2f}): {dim['description']}")
        return "\n".join(defs)

    def _format_positive_patterns(self) -> str:
        """格式化正面证据模式"""
        patterns = self.rubric.get('positive_evidence_patterns', {})
        result = []
        for dim, patterns_list in patterns.items():
            result.append(f"**{dim}**:")
            for p in patterns_list:
                result.append(f"  - {p}")
        return "\n".join(result)

    def _calculate_wps(self, scores: Dict[str, float]) -> float:
        """
        计算加权总分 (WPS)

        Args:
            scores: 各维度分数

        Returns:
            加权总分 (0-5)
        """
        total = 0.0
        total_weight = 0.0

        for dim in self.rubric.get('dimension_defs', []):
            dim_name = dim['name']
            weight = dim.get('weight_hint', 1.0 / 6)
            score = scores.get(dim_name, 0.0)

            total += score * weight
            total_weight += weight

        if total_weight > 0:
            return total / total_weight
        else:
            return sum(scores.values()) / max(len(scores), 1)

    def _get_default_score(self) -> Dict:
        """返回默认分数（评分失败时）"""
        return {
            "scores": {
                "architecture_primitive": 2.5,
                "alignment_posttrain": 2.5,
                "reasoning_method": 2.5,
                "engineering_practicality": 2.5,
                "evidence_repro": 2.5,
                "responsibility_fairness": 2.5
            },
            "WPS": 2.5,
            "takeaway": "评分失败，使用默认分数",
            "risk_flags": ["scoring_failed"],
            "audit": {
                "evidence_used": [],
                "uncertainties": "评分失败"
            }
        }


async def test_single_scorer():
    """测试函数"""
    from rubric_builder import RubricBuilder

    # 加载rubric
    builder = RubricBuilder()
    rubric = builder.load_rubric('cs.CV')

    # 创建评分器
    scorer = SingleScorer(rubric, use_vision=False)

    # 模拟论文数据
    paper_data = {
        'title': 'Test Paper on Vision Language Models',
        'abstract': 'This paper proposes a novel architecture for vision-language understanding...',
        'evidence_snippets': '[METHOD] We introduce a new two-stage training approach...',
        'page_images': [],
        'metadata': {}
    }

    # 评分
    result = await scorer.score_single(paper_data, 'cs.CV')
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    import asyncio
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_single_scorer())
