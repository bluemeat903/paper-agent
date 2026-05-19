"""
Ranking aggregation using Bradley-Terry-Luce model and cross-category alignment
"""
import numpy as np
from typing import Dict, List, Tuple
import logging

logger = logging.getLogger(__name__)


def fit_btl(comparisons: List[Tuple[int, int, float]], n_items: int, l2_reg: float = 1e-3) -> np.ndarray:
    """
    Fit Bradley-Terry-Luce model from pairwise comparisons using gradient descent

    Args:
        comparisons: List of (winner_idx, loser_idx, margin) tuples
                    margin: 1=slight, 2=clear, 3=strong
        n_items: Number of items
        l2_reg: L2 regularization parameter

    Returns:
        Array of item strengths (higher = better)
    """
    if not comparisons or n_items == 0:
        return np.ones(n_items) * 2.5

    # Initialize strengths
    theta = np.ones(n_items) * 2.5

    # Simple gradient descent
    learning_rate = 0.1
    n_iterations = 500

    for iteration in range(n_iterations):
        gradient = np.zeros(n_items)

        for winner, loser, margin in comparisons:
            if winner >= n_items or loser >= n_items:
                continue

            # BTL gradient
            diff = theta[winner] - theta[loser]
            sigmoid = 1.0 / (1.0 + np.exp(-diff))

            gradient[winner] += margin * (1 - sigmoid)
            gradient[loser] -= margin * (1 - sigmoid)

        # L2 regularization gradient
        gradient -= 2 * l2_reg * (theta - 2.5)

        # Update
        theta += learning_rate * gradient

        # Decay learning rate
        if iteration % 100 == 0:
            learning_rate *= 0.9

    # Normalize to 0-5 scale
    theta_normalized = (theta - theta.min()) / (theta.max() - theta.min() + 1e-8) * 5.0

    return theta_normalized


def fuse_scores(
    wps_scores: np.ndarray,
    btl_scores: np.ndarray,
    alpha: float = 0.45,
    min_gap: float = 0.7
) -> np.ndarray:
    """
    Fuse WPS and BTL scores with enforced minimum gap

    Args:
        wps_scores: Weighted single-paper scores
        btl_scores: BTL model scores
        alpha: Fusion weight (alpha * WPS + (1-alpha) * BTL)
        min_gap: Minimum gap between adjacent ranked items

    Returns:
        Fused and gap-enforced scores
    """
    # Fusion
    fused = alpha * wps_scores + (1 - alpha) * btl_scores

    # Sort and enforce minimum gap
    sorted_indices = np.argsort(-fused)  # Descending order
    sorted_scores = fused[sorted_indices]

    # Enforce gap
    adjusted = np.zeros_like(sorted_scores)
    adjusted[0] = min(sorted_scores[0], 5.0)

    for i in range(1, len(sorted_scores)):
        max_allowed = adjusted[i-1] - min_gap
        adjusted[i] = min(sorted_scores[i], max_allowed)
        # Ensure non-negative
        adjusted[i] = max(adjusted[i], 0.0)

    # Map back to original order
    final_scores = np.zeros_like(fused)
    final_scores[sorted_indices] = adjusted

    return final_scores


def cross_category_align(scores_by_category: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
    """
    Align scores across categories using z-score normalization with gentle scaling

    Args:
        scores_by_category: {category: {paper_id: score}}

    Returns:
        Aligned scores {category: {paper_id: aligned_score}}
    """
    aligned = {}

    # Calculate category statistics
    cat_stats = {}
    for cat, scores in scores_by_category.items():
        scores_array = np.array(list(scores.values()))
        cat_stats[cat] = {
            "mean": np.mean(scores_array),
            "std": np.std(scores_array) + 1e-8,  # Avoid division by zero
        }

    # Global mean across all categories
    all_scores = []
    for scores in scores_by_category.values():
        all_scores.extend(scores.values())
    global_mean = np.mean(all_scores)

    # Normalize and align
    for cat, scores in scores_by_category.items():
        stats = cat_stats[cat]
        aligned[cat] = {}

        for paper_id, score in scores.items():
            # Z-score normalization
            z_score = (score - stats["mean"]) / stats["std"]

            # Gentle scaling: 0.8 * z_score + 0.2 * mean regression
            aligned_score = 0.8 * (global_mean + z_score * 1.0) + 0.2 * global_mean

            # Clamp to [0, 5]
            aligned_score = np.clip(aligned_score, 0.0, 5.0)

            aligned[cat][paper_id] = round(aligned_score, 2)

    return aligned


def create_global_ranking(
    aligned_scores: Dict[str, Dict[str, float]]
) -> List[Tuple[str, str, float]]:
    """
    Create global ranking from aligned category scores

    Args:
        aligned_scores: {category: {paper_id: score}}

    Returns:
        List of (category, paper_id, score) sorted by score descending
    """
    all_papers = []
    for cat, scores in aligned_scores.items():
        for paper_id, score in scores.items():
            all_papers.append((cat, paper_id, score))

    # Sort by score descending
    all_papers.sort(key=lambda x: x[2], reverse=True)

    return all_papers
