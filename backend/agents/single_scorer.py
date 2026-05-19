"""
Single paper scorer
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import asyncio
import logging
from typing import Dict
from services.glm_client import get_glm_client
from agents.prompts import get_single_score_prompt
from agents.config import DIMENSION_WEIGHTS, DIMENSIONS, MODEL_NAME, MODEL_TEMPERATURE, MODEL_MAX_TOKENS

logger = logging.getLogger(__name__)


async def score_single(
    paper_meta: Dict[str, str],
    category: str,
    use_cache: bool = True
) -> Dict:
    """
    Score a single paper across 6 dimensions

    Args:
        paper_meta: Dictionary with title, abstract, evidence
        category: Paper category (cs.CV, math.PR, etc.)
        use_cache: Whether to use cached results

    Returns:
        Dictionary with scores, WPS, takeaway, etc.
    """
    client = get_glm_client()

    # Build prompt
    prompt = get_single_score_prompt(
        category=category,
        title=paper_meta.get("title", ""),
        abstract=paper_meta.get("abstract", ""),
        evidence=paper_meta.get("evidence", "")
    )

    messages = [
        {"role": "user", "content": prompt}
    ]

    try:
        # Call GLM API (using glm-4-plus for better quality)
        result = await client.chat_json(
            messages,
            model=MODEL_NAME,
            temperature=MODEL_TEMPERATURE,
            max_tokens=MODEL_MAX_TOKENS
        )

        # Calculate weighted score (WPS)
        weights = DIMENSION_WEIGHTS.get(category, DIMENSION_WEIGHTS["cs.CV"])
        scores = result.get("scores", {})

        wps = sum(
            scores.get(dim, 0.0) * weights.get(dim, 0.0)
            for dim in DIMENSIONS
        )

        # Add WPS to result
        result["WPS"] = round(wps, 2)
        result["category"] = category
        result["paper_id"] = paper_meta.get("paper_id", "")

        logger.info(f"Scored {paper_meta.get('paper_id', 'unknown')}: WPS={wps:.2f}")

        return result

    except Exception as e:
        logger.error(f"Error scoring paper {paper_meta.get('paper_id', 'unknown')}: {e}")
        # Return default scores on error
        default_scores = {dim: 2.5 for dim in DIMENSIONS}
        return {
            "scores": default_scores,
            "WPS": 2.5,
            "takeaway": "评分失败",
            "strengths": [],
            "weaknesses": ["评分过程出错"],
            "evidence_used": [],
            "paper_id": paper_meta.get("paper_id", "unknown"),
            "category": category,
            "error": str(e)
        }


async def score_batch(
    papers_meta: list[Dict],
    category: str,
    max_concurrent: int = 5
) -> list[Dict]:
    """
    Score multiple papers concurrently

    Args:
        papers_meta: List of paper metadata dicts
        category: Category for all papers
        max_concurrent: Maximum concurrent API calls

    Returns:
        List of scoring results
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def score_with_limit(meta):
        async with semaphore:
            return await score_single(meta, category)

    tasks = [score_with_limit(meta) for meta in papers_meta]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Filter out exceptions
    valid_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Failed to score paper {papers_meta[i].get('paper_id', 'unknown')}: {result}")
            # Add default result
            valid_results.append({
                "scores": {dim: 2.5 for dim in DIMENSIONS},
                "WPS": 2.5,
                "paper_id": papers_meta[i].get("paper_id", "unknown"),
                "category": category,
                "takeaway": "评分失败",
                "strengths": [],
                "weaknesses": ["评分过程出错"],
                "evidence_used": [],
                "error": str(result)
            })
        else:
            valid_results.append(result)

    return valid_results
