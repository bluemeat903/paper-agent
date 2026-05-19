"""
Pairwise Referee - 成对比较裁判
比较两篇论文，判定优劣和差距
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, Tuple
import sys
import os

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)


# 差距档位对应的权重
MARGIN_WEIGHTS = {
    'slight': 1,
    'clear': 2,
    'strong': 3
}


class PairwiseReferee:
    """
    成对比较裁判

    比较两篇论文，基于rubric优先级判定胜者
    """

    def __init__(self, rubric: Dict):
        """
        Args:
            rubric: 评分规则字典
        """
        self.rubric = rubric
        self.glm_client = get_glm_client()

    async def compare(
        self,
        paper_A: Dict,
        paper_B: Dict,
        prompt_template_path: str = None,
        max_retries: int = 3
    ) -> Dict:
        """
        比较两篇论文（带重试机制）

        Args:
            paper_A: 论文A的pack
                {
                    'id': str,
                    'title': str,
                    'abstract': str,
                    'evidence': str,
                    'scores': dict  # 单篇评分结果
                }
            paper_B: 论文B的pack
            prompt_template_path: Prompt模板路径
            max_retries: 最大重试次数

        Returns:
            {
                "winner": "A"|"B",
                "margin": "slight"|"clear"|"strong",
                "reasons": [
                    {"dimension": str, "evidence": str},
                    ...
                ],
                "caveats": str
            }
        """
        # 读取prompt模板
        if prompt_template_path is None:
            prompt_template_path = Path(__file__).parent.parent / "prompts" / "pairwise.md"

        with open(prompt_template_path, 'r', encoding='utf-8') as f:
            template = f.read()

        # 构建用户消息
        user_message = self._build_user_message(template, paper_A, paper_B)

        messages = [
            {"role": "user", "content": user_message}
        ]

        logger.info(f"Comparing {paper_A.get('id', 'A')} vs {paper_B.get('id', 'B')}")

        # 重试循环
        for attempt in range(max_retries):
            try:
                response = await self.glm_client.chat_json(
                    messages=messages,
                    model="glm-4-plus",
                    temperature=0.3
                )

                # 验证响应有效性
                if not self._is_valid_response(response):
                    if attempt < max_retries - 1:
                        logger.warning(f"Invalid response on attempt {attempt + 1}, retrying...")
                        await asyncio.sleep(1)  # 短暂延迟后重试
                        continue
                    else:
                        logger.error(f"All attempts failed, using default comparison")
                        return self._get_default_comparison(paper_A, paper_B)

                # 添加权重
                response['margin_weight'] = MARGIN_WEIGHTS.get(response.get('margin', 'slight'), 1)

                logger.info(
                    f"Comparison result (attempt {attempt + 1}): {response.get('winner')} wins "
                    f"with {response.get('margin')} margin"
                )

                return response

            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"Attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(2)  # 延迟后重试
                else:
                    logger.error(f"All {max_retries} attempts failed: {e}")
                    return self._get_default_comparison(paper_A, paper_B)

        return self._get_default_comparison(paper_A, paper_B)

    def _is_valid_response(self, response: Dict) -> bool:
        """验证响应是否有效"""
        if not response:
            return False

        winner = response.get('winner')
        margin = response.get('margin')

        # 检查必需字段
        if not winner or winner not in ['A', 'B']:
            logger.warning(f"Invalid winner: {winner}")
            return False

        if not margin or margin not in ['slight', 'clear', 'strong']:
            logger.warning(f"Invalid margin: {margin}")
            return False

        return True

    def _safe_truncate(self, text, max_len=500):
        """安全地截取文本，处理None值"""
        if text is None:
            return 'N/A'
        return str(text)[:max_len] if text else 'N/A'

    def _build_user_message(self, template: str, paper_A: Dict, paper_B: Dict) -> str:
        """构建用户消息"""
        rubric_priority = " > ".join(self.rubric.get('priority', []))

        # 格式化分数
        scores_A_text = self._format_scores(paper_A.get('scores', {}))
        scores_B_text = self._format_scores(paper_B.get('scores', {}))

        message = f"""
请比较论文A与论文B，按维度优先级判定谁更优，并给出"差距档位"与3条证据化理由。

## Rubric优先级
{rubric_priority}

## 论文A
**标题**：{self._safe_truncate(paper_A.get('title'), 200)}
**摘要**：{self._safe_truncate(paper_A.get('abstract'))}
**证据片段**：{self._safe_truncate(paper_A.get('evidence'))}
**单篇评分**：
{scores_A_text}

## 论文B
**标题**：{self._safe_truncate(paper_B.get('title'), 200)}
**摘要**：{self._safe_truncate(paper_B.get('abstract'))}
**证据片段**：{self._safe_truncate(paper_B.get('evidence'))}
**单篇评分**：
{scores_B_text}

---

**差距档位定义**：
- `slight`: 小幅领先（分差约0.3-0.7）
- `clear`: 明显领先（分差约0.7-1.5）
- `strong`: 显著领先（分差>1.5）

**判定原则**：
1. 按优先级顺序比较各维度
2. 高优先级维度的显著差异可主导结果
3. 必须基于具体证据，不能空泛陈述

**输出要求**：请严格按照以下JSON格式输出，不要添加任何其他文字：

{{
    "winner": "A",
    "margin": "clear",
    "reasons": [
        {{"dimension": "innovation", "evidence": "论文A提出了全新的XXX方法"}},
        {{"dimension": "experiment", "evidence": "论文A的实验结果显示YYY提升"}},
        {{"dimension": "clarity", "evidence": "论文A的表述更清晰，结构更合理"}}
    ],
    "caveats": "论文B在ZZZ方面也有一定优势"
}}

注意：
- winner必须是"A"或"B"，不能是其他值
- margin必须是"slight"、"clear"或"strong"之一
- reasons必须包含至少3条理由
- 请确保输出的JSON格式完全正确，可以被直接解析
"""

        return message

    def _format_scores(self, scores: Dict) -> str:
        """格式化分数"""
        lines = []
        for dim, score in scores.items():
            lines.append(f"  - {dim}: {score:.1f}")
        return "\n".join(lines)

    def _get_default_comparison(self, paper_A: Dict, paper_B: Dict) -> Dict:
        """返回默认比较结果（基于单篇分数）"""
        wps_A = paper_A.get('wps', 2.5)
        wps_B = paper_B.get('wps', 2.5)

        if wps_A > wps_B:
            winner = 'A'
            diff = wps_A - wps_B
        else:
            winner = 'B'
            diff = wps_B - wps_A

        if diff < 0.5:
            margin = 'slight'
        elif diff < 1.0:
            margin = 'clear'
        else:
            margin = 'strong'

        return {
            'winner': winner,
            'margin': margin,
            'margin_weight': MARGIN_WEIGHTS[margin],
            'reasons': [
                {
                    'dimension': 'overall',
                    'evidence': f'基于单篇评分，{winner}的WPS为{wps_A if winner == "A" else wps_B:.2f}'
                }
            ],
            'caveats': '比较失败，使用默认逻辑'
        }


async def test_pairwise_referee():
    """测试函数"""
    from rubric_builder import RubricBuilder

    # 加载rubric
    builder = RubricBuilder()
    rubric = builder.load_rubric('cs.CV')

    # 创建裁判
    referee = PairwiseReferee(rubric)

    # 模拟两篇论文
    paper_A = {
        'id': 'paper_A',
        'title': 'NEO: Native Vision-Language Model',
        'abstract': 'We propose a novel architecture...',
        'evidence': '[METHOD] Native-RoPE and two-stage organization...',
        'scores': {
            'architecture_primitive': 4.5,
            'alignment_posttrain': 3.0,
            'reasoning_method': 3.5,
            'engineering_practicality': 3.0,
            'evidence_repro': 4.0,
            'responsibility_fairness': 3.0
        },
        'wps': 3.8
    }

    paper_B = {
        'id': 'paper_B',
        'title': 'Standard VLM Approach',
        'abstract': 'We fine-tune existing models...',
        'evidence': '[METHOD] Standard fine-tuning...',
        'scores': {
            'architecture_primitive': 2.5,
            'alignment_posttrain': 3.5,
            'reasoning_method': 3.0,
            'engineering_practicality': 4.0,
            'evidence_repro': 3.5,
            'responsibility_fairness': 3.0
        },
        'wps': 3.2
    }

    # 比较
    result = await referee.compare(paper_A, paper_B)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    import asyncio
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_pairwise_referee())
