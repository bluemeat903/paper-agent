"""
Listwise Referee - 小组排序裁判
对小组（N≤5）论文进行整体排序
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, List
import sys
import os

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)


class ListwiseReferee:
    """
    小组排序裁判

    对N≤5篇论文进行整体排序，确保相邻差距≥0.7
    """

    def __init__(self, rubric: Dict):
        """
        Args:
            rubric: 评分规则字典
        """
        self.rubric = rubric
        self.glm_client = get_glm_client()

    async def rank_group(
        self,
        papers: List[Dict],
        prompt_template_path: str = None,
        max_retries: int = 3
    ) -> Dict:
        """
        排序小组论文（带重试机制）

        Args:
            papers: 论文列表（≤5篇）
                每篇包含：
                {
                    'id': str,
                    'title': str,
                    'abstract': str,
                    'evidence': str,
                    'scores': dict,
                    'wps': float
                }
            prompt_template_path: Prompt模板路径
            max_retries: 最大重试次数

        Returns:
            {
                "ranking": [id1, id2, ...],
                "rationales": [
                    {"id": str, "rank": int, "why": str},
                    ...
                ],
                "score_adjustments": [
                    {"id": str, "original_wps": float, "adjusted_wps": float, "reason": str},
                    ...
                ]
            }
        """
        if len(papers) > 5:
            logger.warning(f"Group size {len(papers)} exceeds 5, taking top 5")
            papers = papers[:5]

        # 读取prompt模板
        if prompt_template_path is None:
            prompt_template_path = Path(__file__).parent.parent / "prompts" / "listwise.md"

        with open(prompt_template_path, 'r', encoding='utf-8') as f:
            template = f.read()

        # 构建用户消息
        user_message = self._build_user_message(template, papers)

        messages = [
            {"role": "user", "content": user_message}
        ]

        logger.info(f"Ranking group of {len(papers)} papers")

        # 重试循环
        for attempt in range(max_retries):
            try:
                response = await self.glm_client.chat_json(
                    messages=messages,
                    model="glm-4-plus",
                    temperature=0.3
                )

                # 验证排序结果
                if not self._validate_ranking(response, papers):
                    if attempt < max_retries - 1:
                        logger.warning(f"Invalid ranking on attempt {attempt + 1}, retrying...")
                        await asyncio.sleep(1)
                        continue
                    else:
                        logger.warning("All attempts failed, using fallback")
                        return self._get_fallback_ranking(papers)

                logger.info(f"Ranked {len(papers)} papers (attempt {attempt + 1}): {response.get('ranking', [])}")

                return response

            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"Attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(2)
                else:
                    logger.error(f"All {max_retries} attempts failed: {e}")
                    return self._get_fallback_ranking(papers)

        return self._get_fallback_ranking(papers)

    def _safe_truncate(self, text, max_len=300):
        """安全地截取文本，处理None值"""
        if text is None:
            return 'N/A'
        return str(text)[:max_len] if text else 'N/A'

    def _build_user_message(self, template: str, papers: List[Dict]) -> str:
        """构建用户消息"""
        rubric_priority = " > ".join(self.rubric.get('priority', []))

        # 格式化论文列表
        papers_text = []
        for i, paper in enumerate(papers, 1):
            scores_text = self._format_scores(paper.get('scores', {}))
            papers_text.append(f"""
### 论文 {i}
- **ID**: {paper.get('id', f'paper_{i}')}
- **标题**: {self._safe_truncate(paper.get('title'), 200)}
- **摘要**: {self._safe_truncate(paper.get('abstract'))}...
- **证据**: {self._safe_truncate(paper.get('evidence'))}...
- **单篇评分**:
{scores_text}
- **WPS**: {paper.get('wps', 0):.2f}
""")

        papers_list_text = "\n".join(papers_text)

        message = f"""
请在以下 {len(papers)} 篇论文内输出从高到低的排序，并保证相邻至少差0.7（0~5制）。

给出每篇1句置顶/置底理由。

## Rubric优先级
{rubric_priority}

## 论文列表

{papers_list_text}

---

请严格按照JSON格式输出排序结果。

**排序原则**：
1. 按优先级维度进行层级比较
2. 相邻论文必须有明显区分（分差≥0.7）
3. 如需调整单篇评分以满足分散要求，记录在score_adjustments中
4. 理由必须具体，指向关键证据
"""

        return message

    def _format_scores(self, scores: Dict) -> str:
        """格式化分数"""
        lines = []
        for dim, score in scores.items():
            lines.append(f"  - {dim}: {score:.1f}")
        return "\n".join(lines)

    def _validate_ranking(self, response: Dict, papers: List[Dict]) -> bool:
        """验证排序结果"""
        ranking = response.get('ranking', [])

        # 检查数量
        if len(ranking) != len(papers):
            return False

        # 检查是否包含所有ID
        paper_ids = set(p.get('id', '') for p in papers)
        ranking_ids = set(ranking)

        if paper_ids != ranking_ids:
            return False

        return True

    def _get_fallback_ranking(self, papers: List[Dict]) -> Dict:
        """回退排序（基于WPS）"""
        # 按WPS排序
        sorted_papers = sorted(papers, key=lambda p: p.get('wps', 0), reverse=True)

        ranking = [p.get('id', f'paper_{i}') for i, p in enumerate(sorted_papers)]

        rationales = [
            {
                'id': p.get('id', f'paper_{i}'),
                'rank': i + 1,
                'why': f"WPS={p.get('wps', 0):.2f}（回退排序）"
            }
            for i, p in enumerate(sorted_papers)
        ]

        return {
            'ranking': ranking,
            'rationales': rationales,
            'score_adjustments': []
        }


async def test_listwise_referee():
    """测试函数"""
    from rubric_builder import RubricBuilder

    # 加载rubric
    builder = RubricBuilder()
    rubric = builder.load_rubric('cs.CV')

    # 创建裁判
    referee = ListwiseReferee(rubric)

    # 模拟3篇论文
    papers = [
        {
            'id': 'paper_1',
            'title': 'NEO: Native VLM',
            'abstract': 'Novel architecture...',
            'evidence': 'Native-RoPE...',
            'scores': {'architecture_primitive': 4.5},
            'wps': 3.8
        },
        {
            'id': 'paper_2',
            'title': 'RealDPO',
            'abstract': 'DPO with real videos...',
            'evidence': 'Alignment innovation...',
            'scores': {'alignment_posttrain': 4.0},
            'wps': 3.5
        },
        {
            'id': 'paper_3',
            'title': 'Standard Approach',
            'abstract': 'Fine-tuning...',
            'evidence': 'Standard method...',
            'scores': {'engineering_practicality': 3.5},
            'wps': 3.0
        }
    ]

    # 排序
    result = await referee.rank_group(papers)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    import asyncio
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_listwise_referee())
