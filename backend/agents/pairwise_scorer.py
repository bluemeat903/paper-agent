"""
Pairwise comparison scorer for papers within each category
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import asyncio
import logging
from typing import Dict, List, Tuple
from itertools import combinations
from services.glm_client import get_glm_client
from agents.prompts import get_pairwise_prompt
from agents.config import MODEL_NAME, MODEL_TEMPERATURE

logger = logging.getLogger(__name__)


async def compare_pair(
    paper_a: Dict,
    paper_b: Dict,
    use_cache: bool = True
) -> Dict:
    """
    Compare two papers and determine which is better

    Args:
        paper_a: Paper metadata dict
        paper_b: Paper metadata dict
        use_cache: Whether to use cached results

    Returns:
        Dictionary with winner, margin, and reasons
    """
    client = get_glm_client()

    # Build prompt
    prompt = get_pairwise_prompt(paper_a, paper_b)

    messages = [
        {"role": "user", "content": prompt}
    ]

    try:
        # Call GLM API (using glm-4-plus for better quality)
        result = await client.chat_json(
            messages,
            model=MODEL_NAME,
            temperature=MODEL_TEMPERATURE,
            max_tokens=1024
        )

        # Add paper IDs
        result["paper_a_id"] = paper_a.get("paper_id", "")
        result["paper_b_id"] = paper_b.get("paper_id", "")

        logger.info(f"Compared {paper_a.get('paper_id', 'A')} vs {paper_b.get('paper_id', 'B')}: {result.get('winner', 'unknown')} wins ({result.get('margin', 'unknown')})")

        return result

    except Exception as e:
        logger.error(f"Error comparing papers: {e}")
        # Return tie on error
        return {
            "winner": "A",
            "margin": "slight",
            "reasons": [],
            "paper_a_id": paper_a.get("paper_id", ""),
            "paper_b_id": paper_b.get("paper_id", ""),
            "error": str(e)
        }


async def compare_all_pairs(
    papers_meta: List[Dict],
    max_concurrent: int = 3
) -> List[Dict]:
    """
    Compare all pairs of papers in a category

    Args:
        papers_meta: List of paper metadata dicts
        max_concurrent: Maximum concurrent API calls

    Returns:
        List of comparison results
    """
    # Generate all pairs
    pairs = list(combinations(range(len(papers_meta)), 2))

    logger.info(f"Comparing {len(pairs)} pairs from {len(papers_meta)} papers")

    semaphore = asyncio.Semaphore(max_concurrent)

    async def compare_with_limit(i, j):
        async with semaphore:
            return await compare_pair(papers_meta[i], papers_meta[j])

    tasks = [compare_with_limit(i, j) for i, j in pairs]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Filter out exceptions
    valid_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            logger.error(f"Failed comparison {pairs[i]}: {result}")
            # Add default tie result
            idx_a, idx_b = pairs[i]
            valid_results.append({
                "winner": "A",
                "margin": "slight",
                "paper_a_id": papers_meta[idx_a].get("paper_id", ""),
                "paper_b_id": papers_meta[idx_b].get("paper_id", ""),
                "error": str(result)
            })
        else:
            valid_results.append(result)

    return valid_results


def convert_comparisons_to_btl_format(
    comparisons: List[Dict],
    paper_ids: List[str]
) -> List[Tuple[int, int, float]]:
    """
    Convert pairwise comparison results to BTL format

    Args:
        comparisons: List of comparison results from compare_all_pairs
        paper_ids: Ordered list of paper IDs

    Returns:
        List of (winner_idx, loser_idx, margin) tuples
        margin: 1=slight, 2=clear, 3=strong
    """
    # Create ID to index mapping
    id_to_idx = {pid: i for i, pid in enumerate(paper_ids)}

    btl_comparisons = []

    margin_map = {
        "slight": 1.0,
        "clear": 2.0,
        "strong": 3.0,
    }

    for comp in comparisons:
        paper_a_id = comp.get("paper_a_id", "")
        paper_b_id = comp.get("paper_b_id", "")
        winner = comp.get("winner", "A")
        margin = comp.get("margin", "slight")

        if paper_a_id not in id_to_idx or paper_b_id not in id_to_idx:
            logger.warning(f"Unknown paper ID in comparison: {paper_a_id} or {paper_b_id}")
            continue

        idx_a = id_to_idx[paper_a_id]
        idx_b = id_to_idx[paper_b_id]
        margin_value = margin_map.get(margin, 1.0)

        if winner == "A":
            btl_comparisons.append((idx_a, idx_b, margin_value))
        elif winner == "B":
            btl_comparisons.append((idx_b, idx_a, margin_value))
        else:
            # Tie - add both directions with slight margin
            btl_comparisons.append((idx_a, idx_b, 0.5))
            btl_comparisons.append((idx_b, idx_a, 0.5))

    return btl_comparisons
