"""
Main scoring pipeline for paper ranking
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import asyncio
import json
import logging
from pathlib import Path
from typing import Dict, List
import numpy as np

from agents.reader import extract_text_from_pdf, extract_evidence_snippets, get_paper_metadata
from agents.single_scorer import score_single, score_batch
from agents.pairwise_scorer import compare_all_pairs, convert_comparisons_to_btl_format
from agents.rank_aggregator import fuse_scores, cross_category_align, create_global_ranking, fit_btl
from agents.config import CALIBRATION_DATA, DIMENSION_WEIGHTS, ALPHA, MIN_GAP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def categorize_papers(papers_dir: str) -> Dict[str, List[str]]:
    """
    Categorize papers based on arXiv ID patterns and calibration data

    Since we don't have metadata, we'll use the calibration data to assign categories
    """
    papers_path = Path(papers_dir)

    # Check if papers_path exists, if not try ../papers
    if not papers_path.exists():
        papers_path = Path("..") / papers_dir
    if not papers_path.exists():
        papers_path = Path(".") / papers_dir

    all_papers = sorted([p.name.replace('.pdf', '') for p in papers_path.glob('*.pdf')])
    logger.info(f"Found {len(all_papers)} total papers in {papers_path}")

    # Build category map from calibration data
    category_map = {}
    for cat, papers in CALIBRATION_DATA.items():
        for p in papers:
            category_map[p["paper_id"]] = cat

    # Categorize papers
    categorized = {
        "cs.CV": [],
        "math.PR": [],
        "cs.CL": [],
        "quant-ph": [],
        "cs.SE": [],
    }

    # First, assign papers from calibration data
    unknown = []
    for paper_id in all_papers:
        cat = category_map.get(paper_id, "unknown")
        if cat == "unknown":
            unknown.append(paper_id)
        else:
            categorized[cat].append(paper_id)

    logger.info(f"Assigned {len(all_papers) - len(unknown)} papers from calibration data")
    logger.info(f"Unknown papers: {len(unknown)}")

    # Distribute unknown papers
    # cs.CL should have 8 total, others 10 each
    target_counts = {
        "cs.CL": 8,
        "cs.CV": 10,
        "math.PR": 10,
        "quant-ph": 10,
        "cs.SE": 10,
    }

    for cat in ["cs.CL", "cs.CV", "math.PR", "quant-ph", "cs.SE"]:
        current = len(categorized[cat])
        needed = target_counts[cat] - current
        if needed > 0 and unknown:
            categorized[cat].extend(unknown[:needed])
            unknown = unknown[needed:]

    logger.info("Paper distribution:")
    for cat, papers in categorized.items():
        logger.info(f"  {cat}: {len(papers)} papers")
        logger.info(f"    {papers}")

    return categorized


async def extract_all_papers(papers_dir: str, categorized: Dict[str, List[str]]) -> Dict[str, List[Dict]]:
    """
    Extract text and metadata from all papers

    Returns:
        {category: [paper_meta_dicts]}
    """
    papers_path = Path(papers_dir)

    # Check if papers_path exists, if not try ../papers
    if not papers_path.exists():
        papers_path = Path("..") / papers_dir
    if not papers_path.exists():
        papers_path = Path(".") / papers_dir

    extracted = {}

    for cat, paper_ids in categorized.items():
        cat_papers = []
        for paper_id in paper_ids:
            pdf_path = papers_path / f"{paper_id}.pdf"
            if not pdf_path.exists():
                logger.warning(f"PDF not found: {pdf_path}")
                continue

            try:
                # Extract text
                text_data = extract_text_from_pdf(str(pdf_path))

                # Build metadata
                meta = {
                    "paper_id": paper_id,
                    "title": text_data.get("title", f"Paper {paper_id}"),
                    "abstract": text_data.get("abstract", ""),
                    "evidence": extract_evidence_snippets(text_data),
                    "category": cat,
                }

                cat_papers.append(meta)
                logger.info(f"Extracted {paper_id} ({cat})")

            except Exception as e:
                logger.error(f"Error extracting {paper_id}: {e}")

        extracted[cat] = cat_papers

    return extracted


async def score_all_papers(papers_by_cat: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    """
    Score all papers by category

    Returns:
        {category: [scoring_results]}
    """
    results = {}

    for cat, papers in papers_by_cat.items():
        logger.info(f"Scoring {len(papers)} papers in {cat}...")
        cat_results = await score_batch(papers, cat, max_concurrent=3)
        results[cat] = cat_results
        logger.info(f"Completed scoring {cat}")

    return results


async def pairwise_compare_category(papers_by_cat: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
    """
    Perform pairwise comparisons within each category

    Returns:
        {category: [comparison_results]}
    """
    comparisons = {}

    for cat, papers in papers_by_cat.items():
        if len(papers) < 2:
            logger.warning(f"Category {cat} has fewer than 2 papers, skipping pairwise comparison")
            comparisons[cat] = []
            continue

        logger.info(f"Pairwise comparing {len(papers)} papers in {cat}...")
        cat_comparisons = await compare_all_pairs(papers, max_concurrent=5)
        comparisons[cat] = cat_comparisons
        logger.info(f"Completed {len(cat_comparisons)} comparisons for {cat}")

    return comparisons


def rank_within_category(
    scores: List[Dict],
    comparisons: List[Dict],
    alpha: float = ALPHA,
    min_gap: float = MIN_GAP
) -> List[Dict]:
    """
    Rank papers within a category using fusion of WPS and BTL scores

    Args:
        scores: List of scoring results with WPS
        comparisons: List of pairwise comparison results
        alpha: Fusion weight (alpha * WPS + (1-alpha) * BTL)
        min_gap: Minimum gap between adjacent papers

    Returns:
        Ranked list with adjusted scores
    """
    if not scores:
        return []

    # Extract WPS scores
    paper_ids = [s.get("paper_id", s.get("id", "")) for s in scores]
    wps_array = np.array([s.get("WPS", 2.5) for s in scores])

    # If we have comparisons, use BTL model
    if comparisons and len(comparisons) > 0:
        logger.info(f"Using BTL model with {len(comparisons)} pairwise comparisons")
        btl_comparisons = convert_comparisons_to_btl_format(comparisons, paper_ids)
        btl_scores = fit_btl(btl_comparisons, len(paper_ids))

        # Fuse WPS and BTL scores
        fused_scores = fuse_scores(wps_array, btl_scores, alpha=alpha, min_gap=min_gap)
    else:
        logger.info("No pairwise comparisons, using WPS scores only")
        # Sort and enforce minimum gap on WPS alone
        sorted_indices = np.argsort(-wps_array)
        sorted_wps = wps_array[sorted_indices]

        # Enforce gap
        adjusted = np.zeros_like(sorted_wps)
        adjusted[0] = min(sorted_wps[0], 5.0)
        for i in range(1, len(sorted_wps)):
            max_allowed = adjusted[i-1] - min_gap
            adjusted[i] = min(sorted_wps[i], max_allowed)
            adjusted[i] = max(adjusted[i], 0.0)

        # Map back
        fused_scores = np.zeros_like(wps_array)
        fused_scores[sorted_indices] = adjusted

    # Update scores with fused WPS
    for i, score in enumerate(scores):
        score["WPS"] = round(float(fused_scores[i]), 2)

    # Sort by fused WPS descending
    sorted_scores = sorted(scores, key=lambda x: x.get("WPS", 0), reverse=True)

    # Add rank
    for i, item in enumerate(sorted_scores):
        item["rank_in_category"] = i + 1

    return sorted_scores


def generate_output(
    ranked_results: Dict[str, List[Dict]],
    global_ranking: List[tuple],
    output_path: str
):
    """
    Generate output in glm_baseline.json format

    Args:
        ranked_results: {category: [ranked_scores]}
        global_ranking: [(category, paper_id, score)]
        output_path: Output file path
    """
    output = {}

    # Create lookup for global rank
    global_rank_map = {paper_id: i+1 for i, (_, paper_id, _) in enumerate(global_ranking)}

    for cat, papers in ranked_results.items():
        for paper in papers:
            paper_id = paper.get("paper_id", paper.get("id", "unknown"))
            scores = paper.get("scores", {})

            # Calculate total score (0-100 scale)
            wps = paper.get("WPS", 2.5)
            total_score = int(round(wps * 20))  # Scale 0-5 to 0-100

            output[f"{paper_id}.pdf"] = {
                "score": total_score,
                "detail": {
                    "total_score": total_score,
                    "architecture_primitive": int(round(scores.get("architecture_primitive", 2.5) * 20)),
                    "alignment_posttrain": int(round(scores.get("alignment_posttrain", 2.5) * 20)),
                    "reasoning_method": int(round(scores.get("reasoning_method", 2.5) * 20)),
                    "engineering_practicality": int(round(scores.get("engineering_practicality", 2.5) * 20)),
                    "evidence_repro": int(round(scores.get("evidence_repro", 2.5) * 20)),
                    "responsibility_fairness": int(round(scores.get("responsibility_fairness", 2.5) * 20)),
                    "summary": paper.get("takeaway", ""),
                    "strengths": paper.get("strengths", []),
                    "weaknesses": paper.get("weaknesses", []),
                    "category": cat,
                    "rank_in_category": paper.get("rank_in_category", 0),
                    "global_rank": global_rank_map.get(paper_id, 0),
                    "WPS": round(wps, 2),
                    "paper_id": paper_id,
                    "api_model": "glm-4-plus",
                }
            }

    # Write output
    # Create output directory if it doesn't exist
    output_dir = Path(output_path).parent
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    logger.info(f"Output written to {output_path}")


async def main():
    """Main scoring pipeline"""
    papers_dir = "papers"
    output_path = "output/ranking_results.json"

    # 1. Categorize papers
    logger.info("Step 1: Categorizing papers...")
    categorized = categorize_papers(papers_dir)

    # 2. Extract text from all papers
    logger.info("Step 2: Extracting text from papers...")
    papers_by_cat = await extract_all_papers(papers_dir, categorized)

    # 3. Score all papers
    logger.info("Step 3: Scoring papers...")
    scores_by_cat = await score_all_papers(papers_by_cat)

    # 4. Pairwise comparison within categories
    logger.info("Step 4: Pairwise comparisons within categories...")
    comparisons_by_cat = await pairwise_compare_category(papers_by_cat)

    # 5. Rank within categories using WPS + BTL fusion
    logger.info("Step 5: Ranking within categories (WPS + BTL fusion)...")
    ranked_by_cat = {}
    for cat, scores in scores_by_cat.items():
        comparisons = comparisons_by_cat.get(cat, [])
        ranked_by_cat[cat] = rank_within_category(scores, comparisons)

    # 6. Cross-category alignment
    logger.info("Step 6: Cross-category alignment...")
    scores_for_align = {}
    for cat, papers in ranked_by_cat.items():
        scores_for_align[cat] = {p.get("paper_id", p.get("id", "")): p["WPS"] for p in papers}

    aligned_scores = cross_category_align(scores_for_align)

    # 7. Create global ranking
    logger.info("Step 7: Creating global ranking...")
    global_ranking = create_global_ranking(aligned_scores)

    # 8. Generate output
    logger.info("Step 8: Generating output...")
    generate_output(ranked_by_cat, global_ranking, output_path)

    logger.info("="*60)
    logger.info("Top 10 papers globally:")
    for i, (cat, paper_id, score) in enumerate(global_ranking[:10], 1):
        logger.info(f"  {i}. {paper_id} ({cat}): {score:.2f}")

    logger.info(f"\nComplete! Results saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
