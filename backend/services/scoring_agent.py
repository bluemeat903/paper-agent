"""
Paper scoring agent using GLM-4V with 100-point scale and structured output
"""
import json
import logging
import asyncio
from typing import Optional
from schemas import Paper, ScoreDetail, PaperScore
from services.glm_client import get_glm_client
from settings import get_settings
from datetime import datetime

logger = logging.getLogger(__name__)
settings = get_settings()

SCORING_PROMPT_TEMPLATE_V2 = """你是顶级学术评审专家（NeurIPS/ICLR 水准）。请用简体中文对以下论文进行全面评估。

**论文标题**：{title}

**论文摘要**：
{abstract}

**评分标尺（100分制）**：
- 0-40分：明显不足，存在严重问题
- 41-59分：低于基线，需要重大改进
- **60分：合格基线**（可发表的最低标准）
- 61-79分：良好水平，有一定贡献
- **80分：强接受门槛**（优秀论文）
- 81-94分：卓越贡献，值得重点关注
- **≥95分：领域亮点**（开创性工作）

**评估要求**：
1. 五个维度（novelty、technical_depth、empirical_rigor、clarity、relevance），每个维度评分 **0-100 分（整数）**
2. 每个维度必须提供简洁理由（用中文，2-3句话）
3. highlights：列出论文的 3-5 个亮点（用中文）
4. risks：列出 2-4 个潜在问题或风险（用中文）
5. overall_comment：总体评价（用中文，3-5句话）
6. recommendation：必须是以下之一：accept、weak-accept、borderline、reject
7. evidence_spans：从摘要中引用的关键证据片段（保留英文原文，2-4个短引用）
8. confidence：你对此评分的信心程度（0-100，整数）

**所有文本字段（reason、highlights、risks、overall_comment）必须用简体中文输出，evidence_spans 保留英文原文。**

**仅输出与此 JSON Schema 完全一致的 JSON（不得包含多余文本、注释或代码块标记）**：

{{
  "schema_version": "2.0",
  "paper_id": "{paper_id}",
  "scores": {{
    "novelty": {{"score": <0-100整数>, "reason": "<简体中文理由>"}},
    "technical_depth": {{"score": <0-100整数>, "reason": "<简体中文理由>"}},
    "empirical_rigor": {{"score": <0-100整数>, "reason": "<简体中文理由>"}},
    "clarity": {{"score": <0-100整数>, "reason": "<简体中文理由>"}},
    "relevance": {{"score": <0-100整数>, "reason": "<简体中文理由>"}}
  }},
  "highlights": ["<中文亮点1>", "<中文亮点2>", "..."],
  "risks": ["<中文风险1>", "..."],
  "overall_comment": "<简体中文总体评价>",
  "recommendation": "<accept|weak-accept|borderline|reject>",
  "evidence_spans": ["<English quote1>", "<English quote2>", "..."],
  "confidence": <0-100整数>
}}

请严格按照上述 JSON 格式输出，确保 score 和 confidence 为 0-100 的整数。"""


def convert_5_to_100_scale(score_data: dict) -> dict:
    """
    将旧版5分制评分转换为100分制（向下兼容）

    Args:
        score_data: 旧版5分制评分数据

    Returns:
        转换后的100分制评分数据
    """
    if score_data.get("schema_version") == "2.0":
        # 已经是 2.0 版本，无需转换
        return score_data

    logger.info(f"Converting score from 5-scale to 100-scale for paper {score_data.get('paper_id')}")

    # 创建新的数据结构
    converted = {
        "schema_version": "2.0",
        "paper_id": score_data.get("paper_id", ""),
        "scores": {},
        "highlights": score_data.get("highlights", []),
        "risks": score_data.get("risks", []),
        "overall_comment": score_data.get("overall_comment", ""),
        "recommendation": score_data.get("recommendation", "borderline"),
        "evidence_spans": score_data.get("evidence_spans", []),
        "confidence": 80,  # 默认信心值
        "migrated_from_5_scale": True  # 标记为转换数据
    }

    # 转换每个维度的分数（× 20）
    for dimension, dim_data in score_data.get("scores", {}).items():
        if isinstance(dim_data, dict) and "score" in dim_data:
            old_score = dim_data["score"]
            new_score = int(round(old_score * 20))  # 5分制 → 100分制
            new_score = max(0, min(100, new_score))  # 限制在 0-100

            converted["scores"][dimension] = {
                "score": new_score,
                "reason": dim_data.get("reason", "")
            }

    return converted


def calculate_weighted_score(scores: dict, weights: dict[str, float]) -> float:
    """
    Calculate weighted total score (100-point scale)

    Args:
        scores: Dict with dimension scores (each has 'score' key, 0-100)
        weights: Dict with dimension weights (sum to 1.0)

    Returns:
        Weighted total score (0-100 range)
    """
    total = 0.0
    for dimension, weight in weights.items():
        if dimension in scores:
            dimension_score = scores[dimension].get("score", 0)
            total += dimension_score * weight
    return round(total, 1)  # 保留一位小数


def validate_score_data_v2(score_data: dict, paper_id: str, auto_fix: bool = True) -> bool:
    """
    验证评分数据的完整性和合法性（100分制）

    如果 auto_fix=True，会自动补充缺失的维度（使用默认值）

    Args:
        score_data: GLM 返回的评分数据
        paper_id: 论文 ID
        auto_fix: 是否自动修复缺失的维度

    Returns:
        True if valid, False otherwise
    """
    try:
        # Check required fields
        required_fields = ["schema_version", "paper_id", "scores", "highlights",
                          "risks", "overall_comment", "recommendation", "evidence_spans"]

        for field in required_fields:
            if field not in score_data:
                logger.warning(f"Missing required field: {field} for paper {paper_id}")
                # Auto-fix for some fields
                if auto_fix:
                    if field == "highlights":
                        score_data["highlights"] = ["待补充亮点"]
                    elif field == "risks":
                        score_data["risks"] = ["待补充风险"]
                    elif field == "overall_comment":
                        score_data["overall_comment"] = "整体评价待补充"
                    elif field == "recommendation":
                        score_data["recommendation"] = "borderline"
                    elif field == "evidence_spans":
                        score_data["evidence_spans"] = ["No specific evidence cited"]
                    else:
                        return False
                else:
                    return False

        # Validate scores structure
        required_dimensions = ["novelty", "technical_depth", "empirical_rigor",
                              "clarity", "relevance"]

        for dim in required_dimensions:
            if dim not in score_data["scores"]:
                logger.warning(f"Missing score dimension: {dim} for paper {paper_id}")
                # Auto-fix: use average of other dimensions
                if auto_fix and len(score_data["scores"]) > 0:
                    avg_score = sum([d["score"] for d in score_data["scores"].values() if "score" in d]) / len(score_data["scores"])
                    score_data["scores"][dim] = {
                        "score": int(round(avg_score)),
                        "reason": f"该维度评分已自动补充（基于其他维度平均值）"
                    }
                    logger.info(f"Auto-fixed missing dimension {dim} with score {int(round(avg_score))} for paper {paper_id}")
                else:
                    return False

            dim_data = score_data["scores"][dim]
            if "score" not in dim_data or "reason" not in dim_data:
                logger.warning(f"Missing score/reason for dimension: {dim} for paper {paper_id}")
                return False

            # Validate score range (0-100)
            score = dim_data["score"]
            if not isinstance(score, (int, float)) or score < 0 or score > 100:
                logger.warning(f"Invalid score {score} for dimension: {dim} (must be 0-100)")
                return False

            # Validate reason is not empty
            reason = dim_data["reason"]
            if not reason or len(reason.strip()) < 5:
                logger.warning(f"Invalid reason for dimension: {dim} for paper {paper_id}")
                return False

        # Validate confidence (if present)
        if "confidence" in score_data:
            confidence = score_data["confidence"]
            if not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 100:
                logger.warning(f"Invalid confidence {confidence} (must be 0-100)")
                return False

        # Validate lists
        if not isinstance(score_data["highlights"], list) or len(score_data["highlights"]) == 0:
            logger.warning(f"Invalid highlights for paper {paper_id}")
            return False

        if not isinstance(score_data["risks"], list) or len(score_data["risks"]) == 0:
            logger.warning(f"Invalid risks for paper {paper_id}")
            return False

        if not isinstance(score_data["evidence_spans"], list) or len(score_data["evidence_spans"]) == 0:
            logger.warning(f"Invalid evidence_spans for paper {paper_id}")
            return False

        # Validate overall_comment
        if not score_data["overall_comment"] or len(score_data["overall_comment"].strip()) < 10:
            logger.warning(f"Invalid overall_comment for paper {paper_id}")
            return False

        # Validate recommendation
        valid_recommendations = ["accept", "weak-accept", "borderline", "reject"]
        if score_data["recommendation"] not in valid_recommendations:
            logger.warning(f"Invalid recommendation: {score_data['recommendation']} for paper {paper_id}")
            return False

        return True

    except Exception as e:
        logger.error(f"Error validating score data for paper {paper_id}: {e}")
        return False


async def score_paper(
    paper: Paper,
    weights: Optional[dict[str, float]] = None,
    max_retries: int = 3
) -> PaperScore:
    """
    Score a paper using GLM-4V with 100-point scale and structured output

    重试策略：
    1. 第一次尝试：glm-4-flash, temperature=0.2, do_sample=False（确定性）
    2. 第二次尝试：glm-4v-plus-0111, temperature=0.2
    3. 第三次尝试：glm-4v-plus-0111, temperature=0.3（稍宽松）
    4. 每次重试之间等待 1.5 秒

    Args:
        paper: Paper object to score
        weights: Optional custom weights for dimensions
        max_retries: Maximum number of retry attempts (default: 3)

    Returns:
        PaperScore with detailed scores (0-100 scale) and weighted total

    Raises:
        Exception: If all retry attempts fail
    """
    # Use default weights if not provided
    if weights is None:
        weights = settings.default_weights

    # Validate weights sum to 1
    total_weight = sum(weights.values())
    if not (0.99 <= total_weight <= 1.01):
        raise ValueError(f"Weights must sum to 1.0, got {total_weight}")

    # Build prompt
    prompt = SCORING_PROMPT_TEMPLATE_V2.format(
        title=paper.title,
        abstract=paper.summary,
        paper_id=paper.arxiv_id
    )

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    # Retry configuration
    retry_configs = [
        {"model": "glm-4-flash", "temperature": 0.2, "top_p": 0.6},
        {"model": "glm-4v-plus-0111", "temperature": 0.2, "top_p": 0.6},
        {"model": "glm-4v-plus-0111", "temperature": 0.3, "top_p": 0.7},
    ]

    last_error = None

    for attempt in range(max_retries):
        try:
            config = retry_configs[min(attempt, len(retry_configs) - 1)]
            logger.info(f"Scoring paper {paper.arxiv_id} - Attempt {attempt + 1}/{max_retries} "
                       f"(model={config['model']}, temp={config['temperature']})")

            # Get GLM client
            client = get_glm_client()

            # Call GLM API with retry config
            score_data = await client.chat_json(
                messages,
                model=config["model"],
                temperature=config["temperature"],
                top_p=config.get("top_p", 0.6)
            )

            # Validate score data
            if not validate_score_data_v2(score_data, paper.arxiv_id):
                raise ValueError("Score data validation failed (v2.0 schema)")

            # Calculate weighted total (0-100)
            weighted_total = calculate_weighted_score(score_data["scores"], weights)

            # Create PaperScore
            paper_score = PaperScore(
                arxiv_id=paper.arxiv_id,
                scores=score_data,
                weights=weights,
                weighted_total=weighted_total,
                created_at=datetime.utcnow()
            )

            logger.info(f"Successfully scored paper {paper.arxiv_id}: {weighted_total}/100 "
                       f"(attempt {attempt + 1}, schema v2.0)")
            return paper_score

        except json.JSONDecodeError as e:
            last_error = e
            logger.warning(f"JSON parsing error for {paper.arxiv_id} on attempt {attempt + 1}: {e}")

        except ValueError as e:
            last_error = e
            logger.warning(f"Validation error for {paper.arxiv_id} on attempt {attempt + 1}: {e}")

        except Exception as e:
            last_error = e
            logger.warning(f"Error scoring paper {paper.arxiv_id} on attempt {attempt + 1}: {e}")

        # Wait before retry (except on last attempt)
        if attempt < max_retries - 1:
            wait_time = 1.5
            logger.info(f"Waiting {wait_time}s before retry...")
            await asyncio.sleep(wait_time)

    # All retries exhausted
    logger.error(f"All {max_retries} attempts failed for paper {paper.arxiv_id}")
    raise Exception(f"Failed to score paper {paper.arxiv_id} after {max_retries} attempts: {last_error}")
