"""
简单评分模块 - 用于网站的单篇论文评分
使用GLM-4进行快速评分，不涉及leaderboard_scoring_hanszhao的复杂逻辑
"""
import json
import logging
import asyncio
from typing import Optional, Dict
from datetime import datetime

from services.glm_client import get_glm_client
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# 简化版评分提示词
SIMPLE_SCORING_PROMPT = """你是一位资深学术论文评审专家，以严格和批判性著称。请对以下论文进行客观、严格的评分。

**论文标题**: {title}

**论文摘要**:
{abstract}

**评分原则**:
1. **保持怀疑态度**: 主动寻找论文的不足、局限性和潜在问题
2. **使用完整评分范围**: 大部分论文应在60-78分，只有少数优秀论文能达到85+
3. **区分度要求**: 不同论文应有明显分数差异，避免集中在某个分数段
4. **批判性思维**: 质疑论文的假设、方法选择、实验设计和结论

**评分维度详细标准** (0-100分，请充分利用整个评分区间):

1. **novelty（创新性）**:
   - 60-65分: 在现有方法上做微小改进，缺乏新意
   - 66-72分: 有一定创新但思路较常规，改进幅度有限
   - 73-79分: 提出了新的视角或方法组合，但核心思想不够突破性
   - 80-85分: 有明显的方法创新或新的问题视角
   - 86-92分: 提出重要的新方法或开辟新研究方向
   - 93-100分: 开创性工作，可能改变领域研究范式

2. **technical_depth（技术深度）**:
   - 60-65分: 方法较为简单，技术含量不高，理论分析浅显
   - 66-72分: 使用常规技术，缺乏深入的技术创新
   - 73-79分: 技术实现较为完善，但缺少理论深度或数学洞察
   - 80-85分: 技术方法复杂且合理，有一定理论支撑
   - 86-92分: 技术方法精巧且有深刻的理论分析
   - 93-100分: 技术方法极其深入，理论贡献重大

3. **empirical_rigor（实证严谨性）**:
   - 60-65分: 实验设计简单，数据集单一，缺少消融实验或对比不充分
   - 66-72分: 基本实验完整但不够全面，缺少关键的对比或分析
   - 73-79分: 实验较为完善，但在某些方面存在明显不足
   - 80-85分: 实验设计合理，结果充分，消融实验和对比较完整
   - 86-92分: 实验非常全面，多数据集验证，分析深入
   - 93-100分: 实验设计无懈可击，覆盖多种场景，分析极其深入

4. **clarity（清晰度）**:
   - 60-65分: 表达不够清晰，关键概念定义模糊，逻辑有跳跃
   - 66-72分: 基本清楚但组织不够好，部分内容理解困难
   - 73-79分: 表达较清晰，但在复杂部分可能不够明确
   - 80-85分: 表达清晰，逻辑流畅，易于理解
   - 86-92分: 表达非常清晰，组织优秀，技术细节充分
   - 93-100分: 表达完美，即使复杂内容也能让人轻松理解

5. **relevance（相关性）**:
   - 60-65分: 问题比较边缘，实用价值有限，应用场景狭窄
   - 66-72分: 问题有一定意义但不够重要，影响范围有限
   - 73-79分: 解决了领域内的常见问题，有实际应用价值
   - 80-85分: 针对重要问题，对领域有明显推动作用
   - 86-92分: 解决关键问题，对领域发展有重要意义
   - 93-100分: 解决根本性问题，可能带来广泛影响

**总分范围参考**:
- 60-69分 (borderline): 刚达到发表门槛，有明显不足 - **大约30%的论文应在此范围**
- 70-79分 (weak_accept): 中等偏上水平，有价值但不突出 - **大约50%的论文应在此范围**
- 80-87分 (weak_accept): 良好水平，有明确贡献 - **大约15%的论文应在此范围**
- 88-94分 (accept): 优秀论文，重要创新 - **仅约4%的论文应在此范围**
- 95-100分 (accept): 杰出论文，可能改变领域 - **极其罕见，<1%**

**评分时必须做到**:
1. 在每个维度主动寻找至少2个具体不足或局限性
2. 不要因为论文"看起来不错"就给高分，要找出具体的卓越之处
3. 质疑论文的方法选择：为什么用这个方法？有没有更好的选择？
4. 关注论文没有做的事情：缺少哪些关键实验？没有对比哪些重要baseline？
5. 考虑泛化性：这个方法能否推广到其他问题？局限性在哪里？
6. 使用整个评分区间，大胆给出60-65分的评分（如果论文确实平平无奇）

**推荐标准** (严格遵守):
- **accept**: 加权总分 ≥ 88，必须有重大创新或突破，实验极其充分
- **weak_accept**: 加权总分 70-87，有价值但存在不足
- **borderline**: 加权总分 60-69，勉强达标，明显不足
- **reject**: 加权总分 < 60，不建议发表

请严格按照以下JSON格式输出（不要包含任何其他文本）:

{{
  "novelty": {{
    "score": <0-100整数>,
    "reason": "<简体中文评分理由>"
  }},
  "technical_depth": {{
    "score": <0-100整数>,
    "reason": "<简体中文评分理由>"
  }},
  "empirical_rigor": {{
    "score": <0-100整数>,
    "reason": "<简体中文评分理由>"
  }},
  "clarity": {{
    "score": <0-100整数>,
    "reason": "<简体中文评分理由>"
  }},
  "relevance": {{
    "score": <0-100整数>,
    "reason": "<简体中文评分理由>"
  }},
  "overall_assessment": "<简体中文总体评价，2-3句话>",
  "recommendation": "<accept|weak_accept|borderline|reject>",
  "highlights": ["<论文亮点1>", "<论文亮点2>", "<论文亮点3>"],
  "risks": ["<潜在风险或局限性1>", "<潜在风险或局限性2>"],
  "evidence_spans": ["<支持评分的关键证据片段1>", "<支持评分的关键证据片段2>"]
}}

注意：
- highlights应包含2-3个论文的主要创新点和优势
- risks应包含1-2个论文的潜在问题、局限性或需要改进的地方
- evidence_spans应包含1-2个从摘要中提取的关键信息片段，支持你的评分
"""


async def score_paper_simple(
    title: str,
    abstract: str,
    arxiv_id: str = "",
    weights: Optional[Dict[str, float]] = None,
    max_retries: int = 2
) -> Dict:
    """
    使用GLM-4对单篇论文进行简单评分

    Args:
        title: 论文标题
        abstract: 论文摘要
        arxiv_id: arXiv ID（可选）
        weights: 自定义权重（可选，默认使用配置）
        max_retries: 最大重试次数

    Returns:
        评分结果字典，包含:
        - scores: 各维度分数和理由
        - weighted_score: 加权总分 (0-100)
        - overall_assessment: 总体评价
        - recommendation: 推荐决策
        - arxiv_id: 论文ID
    """
    # 使用默认权重
    if weights is None:
        weights = settings.default_weights

    # 验证权重
    total_weight = sum(weights.values())
    if not (0.99 <= total_weight <= 1.01):
        logger.warning(f"Weights sum to {total_weight}, normalizing...")
        weights = {k: v / total_weight for k, v in weights.items()}

    # 构建提示词
    prompt = SIMPLE_SCORING_PROMPT.format(
        title=title,
        abstract=abstract
    )

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    # 重试配置
    retry_configs = [
        {"model": "glm-4-flash", "temperature": 0.2},
        {"model": "glm-4-flash", "temperature": 0.3},
    ]

    last_error = None

    for attempt in range(max_retries):
        try:
            config = retry_configs[min(attempt, len(retry_configs) - 1)]
            logger.info(f"Simple scoring for '{title[:50]}...' - Attempt {attempt + 1}/{max_retries}")

            # 调用GLM API
            client = get_glm_client()
            result = await client.chat_json(
                messages,
                model=config["model"],
                temperature=config["temperature"]
            )

            # 验证结果
            required_dimensions = ["novelty", "technical_depth", "empirical_rigor", "clarity", "relevance"]
            for dim in required_dimensions:
                if dim not in result:
                    raise ValueError(f"Missing dimension: {dim}")
                if "score" not in result[dim] or "reason" not in result[dim]:
                    raise ValueError(f"Invalid dimension structure: {dim}")

                # 验证分数范围
                score = result[dim]["score"]
                if not isinstance(score, (int, float)) or score < 0 or score > 100:
                    raise ValueError(f"Invalid score for {dim}: {score}")

            # 计算加权总分
            weighted_score = sum(
                result[dim]["score"] * weights[dim]
                for dim in required_dimensions
            )
            weighted_score = round(weighted_score, 1)

            # 构建返回结果
            response = {
                "arxiv_id": arxiv_id,
                "scores": {
                    dim: {
                        "score": result[dim]["score"],
                        "reason": result[dim]["reason"]
                    }
                    for dim in required_dimensions
                },
                "weighted_score": weighted_score,
                "overall_assessment": result.get("overall_assessment", ""),
                "recommendation": result.get("recommendation", "borderline"),
                "highlights": result.get("highlights", []),
                "risks": result.get("risks", []),
                "evidence_spans": result.get("evidence_spans", []),
                "weights": weights,
                "scored_at": datetime.utcnow().isoformat()
            }

            logger.info(f"Successfully scored paper: {weighted_score}/100")
            return response

        except json.JSONDecodeError as e:
            last_error = e
            logger.warning(f"JSON parsing error on attempt {attempt + 1}: {e}")
        except ValueError as e:
            last_error = e
            logger.warning(f"Validation error on attempt {attempt + 1}: {e}")
        except Exception as e:
            last_error = e
            logger.warning(f"Error on attempt {attempt + 1}: {e}")

        # 等待后重试
        if attempt < max_retries - 1:
            await asyncio.sleep(1.0)

    # 所有重试失败
    logger.error(f"Failed to score paper after {max_retries} attempts")
    raise Exception(f"Failed to score paper: {last_error}")


async def batch_score_papers_simple(
    papers: list[Dict[str, str]],
    weights: Optional[Dict[str, float]] = None,
    delay_between_papers: float = 2.0
) -> list[Dict]:
    """
    批量评分多篇论文（串行处理，避免API限流）

    Args:
        papers: 论文列表，每项包含 title, abstract, arxiv_id
        weights: 自定义权重
        delay_between_papers: 论文之间的延迟秒数

    Returns:
        评分结果列表
    """
    results = []

    for i, paper in enumerate(papers):
        try:
            logger.info(f"Batch scoring {i+1}/{len(papers)}: {paper.get('arxiv_id', 'unknown')}")

            result = await score_paper_simple(
                title=paper["title"],
                abstract=paper["abstract"],
                arxiv_id=paper.get("arxiv_id", ""),
                weights=weights
            )

            results.append({
                "success": True,
                "arxiv_id": paper.get("arxiv_id", ""),
                "result": result
            })

            # 延迟避免限流
            if i < len(papers) - 1:
                await asyncio.sleep(delay_between_papers)

        except Exception as e:
            logger.error(f"Failed to score paper {paper.get('arxiv_id', 'unknown')}: {e}")
            results.append({
                "success": False,
                "arxiv_id": paper.get("arxiv_id", ""),
                "error": str(e)
            })

    return results
