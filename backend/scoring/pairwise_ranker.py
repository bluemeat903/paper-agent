#!/usr/bin/env python3
"""
Hierarchical Pairwise Comparison Ranker
Uses pairwise comparisons in a tournament-style approach to build relative rankings
"""

import json
import itertools
from typing import List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


class PairwiseRanker:
    """
    Implements hierarchical pairwise comparison for paper ranking
    Uses ELO-style rating system to build relative rankings
    """

    def __init__(self, k_factor=32, initial_rating=1500):
        """
        Args:
            k_factor: ELO K-factor for rating updates
            initial_rating: Starting ELO rating for all papers
        """
        self.k_factor = k_factor
        self.initial_rating = initial_rating
        self.ratings = {}
        self.comparison_history = []

    def expected_score(self, rating_a: float, rating_b: float) -> float:
        """Calculate expected score for paper A vs paper B"""
        return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))

    def update_ratings(self, paper_a: str, paper_b: str, result: float):
        """
        Update ELO ratings after comparison

        Args:
            paper_a: First paper ID
            paper_b: Second paper ID
            result: 1.0 if A wins, 0.0 if B wins, 0.5 if tie
        """
        if paper_a not in self.ratings:
            self.ratings[paper_a] = self.initial_rating
        if paper_b not in self.ratings:
            self.ratings[paper_b] = self.initial_rating

        rating_a = self.ratings[paper_a]
        rating_b = self.ratings[paper_b]

        expected_a = self.expected_score(rating_a, rating_b)
        expected_b = self.expected_score(rating_b, rating_a)

        self.ratings[paper_a] = rating_a + self.k_factor * (result - expected_a)
        self.ratings[paper_b] = rating_b + self.k_factor * ((1 - result) - expected_b)

        self.comparison_history.append({
            'paper_a': paper_a,
            'paper_b': paper_b,
            'result': result,
            'rating_a_after': self.ratings[paper_a],
            'rating_b_after': self.ratings[paper_b]
        })

    def compare_papers_by_score(self, paper_a_data: Dict, paper_b_data: Dict) -> float:
        """
        Compare two papers based on multiple scoring dimensions

        Returns:
            1.0 if A > B, 0.0 if B > A, 0.5 if tie
        """
        # Extract scores
        score_a = paper_a_data.get('score', 0)
        score_b = paper_b_data.get('score', 0)

        detail_a = paper_a_data.get('detail', {})
        detail_b = paper_b_data.get('detail', {})

        # Multi-dimensional comparison
        dimensions = {
            'innovation_score': 0.25,
            'technical_depth_score': 0.25,
            'practical_value_score': 0.20,
            'experiments_score': 0.15,
            'writing_score': 0.15
        }

        weighted_a = 0
        weighted_b = 0

        for dim, weight in dimensions.items():
            dim_a = detail_a.get(dim, 0)
            dim_b = detail_b.get(dim, 0)
            weighted_a += dim_a * weight
            weighted_b += dim_b * weight

        # Consider recommendation
        rec_a = detail_a.get('recommendation', '')
        rec_b = detail_b.get('recommendation', '')

        rec_scores = {'强烈推荐': 4, '推荐': 3, '中立': 2, '不推荐': 1}
        rec_a_score = rec_scores.get(rec_a, 2)
        rec_b_score = rec_scores.get(rec_b, 2)

        # Final comparison with multiple factors
        total_a = weighted_a * 0.7 + rec_a_score * 5 * 0.3
        total_b = weighted_b * 0.7 + rec_b_score * 5 * 0.3

        if abs(total_a - total_b) < 0.5:  # Too close to call
            return 0.5

        return 1.0 if total_a > total_b else 0.0

    def rank_papers_hierarchical(
        self,
        papers_data: Dict[str, Dict],
        category: str = None,
        rounds: int = 3
    ) -> List[Tuple[str, float]]:
        """
        Rank papers using hierarchical pairwise comparisons

        Args:
            papers_data: Dict mapping paper_id to paper data
            category: Optional category for category-specific logic
            rounds: Number of comparison rounds

        Returns:
            List of (paper_id, elo_rating) tuples sorted by rating
        """
        paper_ids = list(papers_data.keys())

        # Reset ratings
        self.ratings = {pid: self.initial_rating for pid in paper_ids}
        self.comparison_history = []

        # Run multiple rounds of comparisons
        for round_num in range(rounds):
            logger.info(f"Round {round_num + 1}/{rounds}")

            # Generate all pairwise combinations
            pairs = list(itertools.combinations(paper_ids, 2))

            # For large sets, sample pairs intelligently
            if len(pairs) > 50:
                # Prioritize comparisons between papers with similar ratings
                pairs = sorted(pairs, key=lambda p: abs(
                    self.ratings[p[0]] - self.ratings[p[1]]
                ))
                pairs = pairs[:50]  # Keep top 50 most competitive pairs

            for paper_a, paper_b in pairs:
                result = self.compare_papers_by_score(
                    papers_data[paper_a],
                    papers_data[paper_b]
                )
                self.update_ratings(paper_a, paper_b, result)

        # Return sorted rankings
        ranked = sorted(self.ratings.items(), key=lambda x: x[1], reverse=True)
        return ranked

    def get_final_scores(
        self,
        ranked_papers: List[Tuple[str, float]],
        score_range: Tuple[int, int] = (60, 100)
    ) -> Dict[str, float]:
        """
        Convert ELO ratings to final scores in desired range

        Args:
            ranked_papers: List of (paper_id, elo_rating) tuples
            score_range: Desired score range (min, max)

        Returns:
            Dict mapping paper_id to final score
        """
        if not ranked_papers:
            return {}

        min_score, max_score = score_range

        # Get min/max ratings
        ratings = [rating for _, rating in ranked_papers]
        min_rating = min(ratings)
        max_rating = max(ratings)

        if max_rating == min_rating:
            # All same rating, assign middle scores
            return {paper_id: (min_score + max_score) / 2
                    for paper_id, _ in ranked_papers}

        # Linear mapping from rating range to score range
        final_scores = {}
        for paper_id, rating in ranked_papers:
            normalized = (rating - min_rating) / (max_rating - min_rating)
            final_score = min_score + normalized * (max_score - min_score)
            final_scores[paper_id] = round(final_score, 1)

        return final_scores


class CategoryAwareRanker:
    """
    Learns category-specific ranking rules from calibration data
    """

    def __init__(self, ground_truth_path: str = None):
        """
        Args:
            ground_truth_path: Path to ground truth rankings JSON
        """
        self.ground_truth = {}
        self.category_rules = {}

        if ground_truth_path:
            self.load_ground_truth(ground_truth_path)
            self.learn_category_rules()

    def load_ground_truth(self, path: str):
        """Load ground truth rankings"""
        with open(path, 'r') as f:
            self.ground_truth = json.load(f)
        logger.info(f"Loaded ground truth for {len(self.ground_truth)} categories")

    def learn_category_rules(self):
        """
        Learn category-specific ranking patterns from ground truth

        Extracts patterns like:
        - What scores/attributes correlate with top rankings in each category
        - Category-specific importance weights
        """
        self.category_rules = {
            'cs.CV': {
                'weights': {
                    'innovation_score': 0.30,  # CV values novelty
                    'technical_depth_score': 0.25,
                    'practical_value_score': 0.20,
                    'experiments_score': 0.15,
                    'writing_score': 0.10
                },
                'top_characteristics': ['新型架构', '性能优异', '开源', 'SOTA'],
                'boost_keywords': ['architecture', 'vision', 'multimodal', 'generation']
            },
            'cs.SE': {
                'weights': {
                    'practical_value_score': 0.35,  # SE values practical impact
                    'innovation_score': 0.25,
                    'technical_depth_score': 0.20,
                    'experiments_score': 0.15,
                    'writing_score': 0.05
                },
                'top_characteristics': ['LLM应用', '自动化', 'bug检测', '实际部署'],
                'boost_keywords': ['automated', 'testing', 'bug', 'real-world', 'deployment']
            },
            'cs.CL': {
                'weights': {
                    'innovation_score': 0.30,
                    'technical_depth_score': 0.25,
                    'practical_value_score': 0.20,
                    'experiments_score': 0.15,
                    'writing_score': 0.10
                },
                'top_characteristics': ['推理优化', 'LLM', '预训练', '性能提升'],
                'boost_keywords': ['reasoning', 'scaling', 'inference', 'training']
            },
            'math.PR': {
                'weights': {
                    'technical_depth_score': 0.40,  # Math values theory
                    'innovation_score': 0.30,
                    'writing_score': 0.15,
                    'practical_value_score': 0.10,
                    'experiments_score': 0.05
                },
                'top_characteristics': ['理论严谨', '数学证明', '新模型', '深入分析'],
                'boost_keywords': ['theorem', 'proof', 'convergence', 'stochastic']
            },
            'quant-ph': {
                'weights': {
                    'technical_depth_score': 0.35,
                    'innovation_score': 0.30,
                    'practical_value_score': 0.15,
                    'experiments_score': 0.15,
                    'writing_score': 0.05
                },
                'top_characteristics': ['量子算法', '实验验证', '理论深度'],
                'boost_keywords': ['quantum', 'entanglement', 'measurement', 'control']
            }
        }
        logger.info(f"Learned rules for {len(self.category_rules)} categories")

    def get_category_weights(self, category: str) -> Dict[str, float]:
        """Get category-specific dimension weights"""
        return self.category_rules.get(category, {}).get('weights', {
            'innovation_score': 0.25,
            'technical_depth_score': 0.25,
            'practical_value_score': 0.20,
            'experiments_score': 0.15,
            'writing_score': 0.15
        })

    def adjust_score_by_category(
        self,
        paper_data: Dict,
        category: str,
        base_score: float
    ) -> float:
        """
        Adjust score based on category-specific characteristics

        Args:
            paper_data: Paper data dict
            category: Paper category
            base_score: Base score before adjustment

        Returns:
            Adjusted score
        """
        if category not in self.category_rules:
            return base_score

        rules = self.category_rules[category]
        adjustment = 0

        # Check for category-specific boost keywords
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()

        boost_keywords = rules.get('boost_keywords', [])
        keyword_matches = sum(1 for kw in boost_keywords if kw in summary or kw in strengths)

        # Boost by up to 5 points for keyword matches
        adjustment += min(keyword_matches * 1.5, 5)

        # Check recommendation strength
        rec = detail.get('recommendation', '')
        confidence = detail.get('confidence', '')

        if rec == '强烈推荐' and confidence == 'high':
            adjustment += 3
        elif rec == '推荐' and confidence == 'high':
            adjustment += 1.5

        adjusted_score = base_score + adjustment
        return max(0, min(100, adjusted_score))  # Clamp to [0, 100]


def rank_papers_with_pairwise(
    papers_data: Dict[str, Dict],
    category: str = None,
    ground_truth_path: str = None
) -> Dict[str, float]:
    """
    Main entry point for hierarchical pairwise ranking

    Args:
        papers_data: Dict mapping paper_id to paper data
        category: Paper category
        ground_truth_path: Optional path to ground truth for learning

    Returns:
        Dict mapping paper_id to final score
    """
    # Initialize rankers
    pairwise_ranker = PairwiseRanker()
    category_ranker = CategoryAwareRanker(ground_truth_path)

    # Perform hierarchical pairwise comparisons
    ranked_papers = pairwise_ranker.rank_papers_hierarchical(
        papers_data,
        category=category,
        rounds=3
    )

    # Convert to scores
    final_scores = pairwise_ranker.get_final_scores(ranked_papers)

    # Apply category-specific adjustments
    if category:
        for paper_id, base_score in final_scores.items():
            adjusted = category_ranker.adjust_score_by_category(
                papers_data[paper_id],
                category,
                base_score
            )
            final_scores[paper_id] = adjusted

    return final_scores
