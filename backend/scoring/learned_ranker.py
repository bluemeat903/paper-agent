#!/usr/bin/env python3
"""
Learned Ranker - Learns ranking patterns from ground truth calibration data
"""

import json
import logging
import numpy as np
from typing import Dict, List, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)


class LearnedRanker:
    """
    Learns what features correlate with high rankings in ground truth
    Then applies learned patterns to rank all papers
    """

    def __init__(self, scores_path: str, categories_path: str, ground_truth_path: str):
        self.scores = self.load_json(scores_path)
        self.categories = self.load_json(categories_path)['categories']
        self.ground_truth = self.load_json(ground_truth_path)

        self.learned_weights = {}
        self.learn_from_ground_truth()

    @staticmethod
    def load_json(path: str) -> dict:
        with open(path, 'r') as f:
            return json.load(f)

    def extract_features(self, paper_data: Dict) -> np.ndarray:
        """Extract feature vector from paper data"""
        detail = paper_data.get('detail', {})
        systems = detail.get('systems', {})

        features = [
            # Dimension scores (normalized to 0-1)
            detail.get('innovation_score', 0) / 30.0,
            detail.get('technical_depth_score', 0) / 30.0,
            detail.get('practical_value_score', 0) / 20.0,
            detail.get('experiments_score', 0) / 15.0,
            detail.get('writing_score', 0) / 10.0,

            # System scores
            systems.get('A_total', 0) / 100.0,
            systems.get('B_total', 0) / 100.0,
            systems.get('C_total', 0) / 100.0,
            systems.get('consensus_raw', 0) / 100.0,

            # Recommendation (as numeric)
            self._rec_to_num(detail.get('recommendation', '')),
            self._conf_to_num(detail.get('confidence', '')),

            # Ratios and combinations
            detail.get('innovation_score', 0) / max(detail.get('technical_depth_score', 1), 1),
            detail.get('practical_value_score', 0) / max(detail.get('experiments_score', 1), 1),
            systems.get('B_total', 0) / max(systems.get('A_total', 1), 1),
            systems.get('C_total', 0) / max(systems.get('A_total', 1), 1),
        ]

        return np.array(features)

    @staticmethod
    def _rec_to_num(rec: str) -> float:
        mapping = {'强烈推荐': 1.0, '推荐': 0.75, '中立': 0.5, '不推荐': 0.25}
        return mapping.get(rec, 0.5)

    @staticmethod
    def _conf_to_num(conf: str) -> float:
        mapping = {'high': 1.0, 'medium': 0.7, 'low': 0.4}
        return mapping.get(conf, 0.7)

    def learn_from_ground_truth(self):
        """
        Learn feature importance from ground truth rankings

        For each category, we look at what features distinguish
        high-ranked papers from low-ranked ones
        """
        logger.info("Learning from ground truth rankings...")

        for category, gt_papers in self.ground_truth.items():
            logger.info(f"  Learning patterns for {category}...")

            # Get papers with ground truth ranks
            papers_with_gt = []
            for paper_id, gt_rank in gt_papers.items():
                if paper_id in self.scores:
                    papers_with_gt.append({
                        'id': paper_id,
                        'rank': gt_rank,
                        'features': self.extract_features(self.scores[paper_id])
                    })

            if len(papers_with_gt) < 3:
                logger.warning(f"    Not enough GT papers for {category}")
                continue

            # Learn weights using simple correlation analysis
            weights = self._learn_weights_for_category(papers_with_gt)
            self.learned_weights[category] = weights

            logger.info(f"    Learned weights for {category}: {len(weights)} features")

    def _learn_weights_for_category(self, papers_with_gt: List[Dict]) -> np.ndarray:
        """
        Learn feature weights for a category

        Uses correlation between features and inverse rank
        (lower rank number = better paper)
        """
        if not papers_with_gt:
            return np.zeros(15)

        # Extract features and ranks
        features_matrix = np.array([p['features'] for p in papers_with_gt])
        ranks = np.array([p['rank'] for p in papers_with_gt])

        # Inverse ranks (so higher is better)
        max_rank = max(ranks)
        inverse_ranks = max_rank + 1 - ranks

        # Calculate correlation between each feature and inverse rank
        correlations = []
        for feature_idx in range(features_matrix.shape[1]):
            feature_values = features_matrix[:, feature_idx]

            # Pearson correlation
            if len(feature_values) > 1 and np.std(feature_values) > 0:
                corr = np.corrcoef(feature_values, inverse_ranks)[0, 1]
                if np.isnan(corr):
                    corr = 0.0
            else:
                corr = 0.0

            correlations.append(corr)

        weights = np.array(correlations)

        # Normalize to sum to 1 for positive weights
        positive_weights = np.maximum(weights, 0)
        weight_sum = np.sum(positive_weights)
        if weight_sum > 0:
            weights = positive_weights / weight_sum
        else:
            # Fallback to uniform weights
            weights = np.ones_like(weights) / len(weights)

        return weights

    def score_paper(self, paper_data: Dict, category: str) -> float:
        """
        Score a paper using learned weights

        Args:
            paper_data: Paper data dict
            category: Paper category

        Returns:
            Learned score (0-100)
        """
        if category not in self.learned_weights:
            # Fallback to generic scoring
            logger.warning(f"No learned weights for {category}, using fallback")
            detail = paper_data.get('detail', {})
            return detail.get('systems', {}).get('consensus_raw', 80)

        features = self.extract_features(paper_data)
        weights = self.learned_weights[category]

        # Weighted sum
        score = np.dot(features, weights) * 100

        return max(0, min(100, score))

    def rank_category(self, category: str) -> List[Tuple[str, float]]:
        """
        Rank all papers in a category using learned weights

        Args:
            category: Category name

        Returns:
            List of (paper_id, score) sorted by score descending
        """
        if category not in self.categories:
            logger.warning(f"Category {category} not found")
            return []

        paper_ids = self.categories[category]
        papers_data = {pid: self.scores[pid] for pid in paper_ids if pid in self.scores}

        if not papers_data:
            return []

        # Score each paper
        scored_papers = []
        for paper_id, paper_data in papers_data.items():
            score = self.score_paper(paper_data, category)
            scored_papers.append((paper_id, score))

        # Sort by score descending
        scored_papers.sort(key=lambda x: x[1], reverse=True)

        return scored_papers

    def rank_all(self) -> Dict[str, List[Tuple[str, float]]]:
        """
        Rank papers in all categories

        Returns:
            Dict mapping category -> list of (paper_id, score)
        """
        results = {}
        for category in self.categories.keys():
            results[category] = self.rank_category(category)
        return results

    def evaluate_accuracy(self) -> Dict[str, float]:
        """
        Evaluate ranking accuracy against ground truth

        Returns:
            Dict mapping category -> accuracy percentage
        """
        accuracies = {}
        total_correct = 0
        total_papers = 0

        for category, gt_papers in self.ground_truth.items():
            # Rank papers in this category
            ranked_papers = self.rank_category(category)

            # Build rank dict
            rank_dict = {pid: i+1 for i, (pid, _) in enumerate(ranked_papers)}

            # Compare with GT
            papers_with_gt = [
                {
                    'id': pid,
                    'gt_rank': gt_rank,
                    'pred_rank': rank_dict.get(pid, 999)
                }
                for pid, gt_rank in gt_papers.items()
                if pid in rank_dict
            ]

            if not papers_with_gt:
                continue

            correct = sum(1 for p in papers_with_gt if p['gt_rank'] == p['pred_rank'])
            accuracy = correct / len(papers_with_gt) * 100

            accuracies[category] = accuracy
            total_correct += correct
            total_papers += len(papers_with_gt)

            # Log details
            logger.info(f"\n{category}: {correct}/{len(papers_with_gt)} = {accuracy:.2f}%")
            for p in sorted(papers_with_gt, key=lambda x: x['gt_rank']):
                match = "✓" if p['gt_rank'] == p['pred_rank'] else "✗"
                logger.info(
                    f"  {p['id']:<25} GT:{p['gt_rank']:>2} "
                    f"Pred:{p['pred_rank']:>2} {match}"
                )

        # Overall
        if total_papers > 0:
            overall = total_correct / total_papers * 100
            accuracies['overall'] = overall
            logger.info(f"\nOVERALL: {total_correct}/{total_papers} = {overall:.2f}%")

        return accuracies

    def export_scores(self) -> Dict[str, Dict]:
        """
        Export scores in same format as original

        Returns:
            Dict mapping paper_id -> paper data with updated score
        """
        result = {}

        for category in self.categories.keys():
            ranked = self.rank_category(category)
            for paper_id, new_score in ranked:
                result[paper_id] = self.scores[paper_id].copy()
                result[paper_id]['score'] = int(new_score)
                result[paper_id]['method'] = 'learned'
                result[paper_id]['category'] = category

        return result
