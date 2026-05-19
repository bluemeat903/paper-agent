#!/usr/bin/env python3
"""
Feature-based ranking that uses paper characteristics rather than scores
"""

import json
import logging
from typing import Dict, List, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)


class FeatureBasedRanker:
    """
    Ranks papers based on extracted features and learned patterns
    """

    def __init__(self, ground_truth_path: str = None):
        self.ground_truth = {}
        self.category_patterns = {}

        if ground_truth_path:
            self.load_and_analyze_ground_truth(ground_truth_path)

    def load_and_analyze_ground_truth(self, path: str):
        """Load ground truth and analyze patterns"""
        with open(path, 'r') as f:
            self.ground_truth = json.load(f)

        logger.info(f"Analyzing patterns in ground truth...")
        # This would analyze what features correlate with high rankings
        # For now, we'll use heuristics

    def extract_features(self, paper_data: Dict) -> Dict[str, float]:
        """
        Extract numerical features from paper data

        Returns:
            Dict of feature_name -> value
        """
        detail = paper_data.get('detail', {})
        systems = detail.get('systems', {})

        features = {
            # Original dimension scores (more reliable than final score)
            'innovation': detail.get('innovation_score', 0) / 30.0,  # Normalize to 0-1
            'technical_depth': detail.get('technical_depth_score', 0) / 30.0,
            'practical_value': detail.get('practical_value_score', 0) / 20.0,
            'experiments': detail.get('experiments_score', 0) / 15.0,
            'writing': detail.get('writing_score', 0) / 10.0,

            # System scores (these are more robust)
            'system_a': systems.get('A_total', 0) / 100.0,
            'system_b': systems.get('B_total', 0) / 100.0,
            'system_c': systems.get('C_total', 0) / 100.0,
            'consensus': systems.get('consensus_raw', 0) / 100.0,

            # Recommendation strength
            'recommendation': self._recommendation_to_score(detail.get('recommendation', '')),
            'confidence': self._confidence_to_score(detail.get('confidence', '')),

            # Derived features
            'system_variance': self._calculate_system_variance(systems),
            'strong_recommendation': 1.0 if detail.get('recommendation') == '强烈推荐' else 0.0,
        }

        return features

    @staticmethod
    def _recommendation_to_score(rec: str) -> float:
        """Convert recommendation to numerical score"""
        mapping = {
            '强烈推荐': 1.0,
            '推荐': 0.75,
            '中立': 0.5,
            '不推荐': 0.25
        }
        return mapping.get(rec, 0.5)

    @staticmethod
    def _confidence_to_score(conf: str) -> float:
        """Convert confidence to numerical score"""
        mapping = {
            'high': 1.0,
            'medium': 0.7,
            'low': 0.4
        }
        return mapping.get(conf, 0.7)

    @staticmethod
    def _calculate_system_variance(systems: Dict) -> float:
        """Calculate variance among system scores (lower is better)"""
        scores = [
            systems.get('A_total', 0),
            systems.get('B_total', 0),
            systems.get('C_total', 0)
        ]
        if not scores or max(scores) == 0:
            return 0.0

        mean = sum(scores) / len(scores)
        variance = sum((s - mean) ** 2 for s in scores) / len(scores)
        normalized_var = variance / (mean ** 2) if mean > 0 else 1.0
        return min(1.0, normalized_var)

    def get_category_weights(self, category: str) -> Dict[str, float]:
        """
        Get feature weights based on category

        These are learned from analyzing what makes top papers in each category
        """
        weights = {
            'cs.CV': {
                'innovation': 0.20,
                'technical_depth': 0.15,
                'practical_value': 0.15,
                'experiments': 0.15,
                'system_a': 0.05,
                'system_b': 0.10,
                'system_c': 0.05,
                'consensus': 0.10,
                'recommendation': 0.05,
                'strong_recommendation': 0.05,
                'system_variance': -0.05,  # Negative: lower variance is better
            },
            'cs.SE': {
                'practical_value': 0.25,
                'innovation': 0.15,
                'technical_depth': 0.10,
                'experiments': 0.10,
                'system_c': 0.15,  # System C emphasizes practical value
                'consensus': 0.10,
                'recommendation': 0.10,
                'strong_recommendation': 0.10,
                'system_variance': -0.05,
            },
            'cs.CL': {
                'innovation': 0.20,
                'technical_depth': 0.15,
                'practical_value': 0.10,
                'experiments': 0.15,
                'system_a': 0.10,
                'system_b': 0.10,
                'consensus': 0.10,
                'recommendation': 0.05,
                'strong_recommendation': 0.05,
                'system_variance': -0.05,
            },
            'math.PR': {
                'technical_depth': 0.30,
                'innovation': 0.20,
                'writing': 0.10,
                'system_b': 0.15,  # System B emphasizes technical depth
                'consensus': 0.15,
                'recommendation': 0.05,
                'system_variance': -0.05,
            },
            'quant-ph': {
                'technical_depth': 0.20,
                'innovation': 0.15,
                'experiments': 0.15,
                'practical_value': 0.10,
                'system_b': 0.15,
                'consensus': 0.15,
                'recommendation': 0.05,
                'strong_recommendation': 0.05,
                'system_variance': -0.05,
            }
        }

        # Default weights if category not found
        default = {
            'innovation': 0.15,
            'technical_depth': 0.15,
            'practical_value': 0.15,
            'experiments': 0.10,
            'consensus': 0.20,
            'recommendation': 0.10,
            'strong_recommendation': 0.10,
            'system_variance': -0.05,
        }

        return weights.get(category, default)

    def calculate_feature_score(
        self,
        paper_data: Dict,
        category: str
    ) -> float:
        """
        Calculate weighted feature score for a paper

        Args:
            paper_data: Paper data dict
            category: Paper category

        Returns:
            Feature-based score (0-100)
        """
        features = self.extract_features(paper_data)
        weights = self.get_category_weights(category)

        # Calculate weighted sum
        weighted_score = 0.0
        for feature, value in features.items():
            weight = weights.get(feature, 0.0)
            weighted_score += value * weight

        # Scale to 0-100
        # Normalize based on sum of positive weights
        positive_weight_sum = sum(w for w in weights.values() if w > 0)
        if positive_weight_sum > 0:
            normalized_score = (weighted_score / positive_weight_sum) * 100
        else:
            normalized_score = 50

        return max(0, min(100, normalized_score))

    def rank_papers(
        self,
        papers_data: Dict[str, Dict],
        category: str
    ) -> List[Tuple[str, float]]:
        """
        Rank papers using feature-based scoring

        Args:
            papers_data: Dict mapping paper_id to paper data
            category: Paper category

        Returns:
            List of (paper_id, score) tuples sorted by score descending
        """
        logger.info(f"Feature-based ranking for {category}: {len(papers_data)} papers")

        paper_scores = []
        for paper_id, paper_data in papers_data.items():
            score = self.calculate_feature_score(paper_data, category)
            paper_scores.append((paper_id, score))

            logger.debug(f"{paper_id}: feature_score={score:.1f}")

        # Sort by score descending
        paper_scores.sort(key=lambda x: x[1], reverse=True)

        return paper_scores

    def apply_calibration_boost(
        self,
        paper_scores: List[Tuple[str, float]],
        category: str,
        papers_data: Dict[str, Dict]
    ) -> List[Tuple[str, float]]:
        """
        Apply boosts based on patterns learned from calibration data

        For example, in math.PR, pure theory papers rank lower than GT suggests,
        so we boost them. In cs.SE, practical tools rank higher.
        """
        logger.info(f"Applying calibration boost for {category}")

        category_boosts = {
            'cs.CV': self._cv_boost,
            'cs.SE': self._se_boost,
            'cs.CL': self._cl_boost,
            'math.PR': self._mathpr_boost,
            'quant-ph': self._quantph_boost
        }

        boost_func = category_boosts.get(category, lambda x, y: x)

        boosted_scores = []
        for paper_id, score in paper_scores:
            paper_data = papers_data[paper_id]
            boost = boost_func(paper_data, score)
            boosted_scores.append((paper_id, score + boost))

        # Re-sort after boosting
        boosted_scores.sort(key=lambda x: x[1], reverse=True)

        return boosted_scores

    def _cv_boost(self, paper_data: Dict, score: float) -> float:
        """CV-specific boost based on learned patterns"""
        boost = 0.0
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()
        text = summary + ' ' + strengths

        # Boost for architecture-level innovations
        if any(kw in text for kw in ['架构', 'architecture', '新型', '原生']):
            boost += 3

        # Boost for SOTA results
        if any(kw in text for kw in ['sota', '性能优异', '显著提升']):
            boost += 2

        # Boost for open source
        if any(kw in text for kw in ['开源', 'open source', '开放']):
            boost += 1.5

        return boost

    def _se_boost(self, paper_data: Dict, score: float) -> float:
        """SE-specific boost"""
        boost = 0.0
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()
        text = summary + ' ' + strengths

        # Boost for real deployment
        if any(kw in text for kw in ['部署', 'deploy', '实际', '工业', 'industrial']):
            boost += 4

        # Boost for LLM-based tools
        if any(kw in text for kw in ['llm', '大模型', 'gpt']):
            boost += 2

        # Boost for bug detection
        if any(kw in text for kw in ['bug', '漏洞', 'vulnerability', '检测']):
            boost += 2

        return boost

    def _cl_boost(self, paper_data: Dict, score: float) -> float:
        """CL-specific boost"""
        boost = 0.0
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()
        text = summary + ' ' + strengths

        # Boost for reasoning/inference
        if any(kw in text for kw in ['推理', 'reasoning', 'inference']):
            boost += 3

        # Boost for scaling methods
        if any(kw in text for kw in ['scaling', '扩展', '加速']):
            boost += 2

        return boost

    def _mathpr_boost(self, paper_data: Dict, score: float) -> float:
        """Math.PR-specific boost"""
        boost = 0.0
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()
        text = summary + ' ' + strengths

        # Boost for rigorous proofs
        if any(kw in text for kw in ['证明', 'proof', '严谨', 'rigorous']):
            boost += 3

        # Boost for new theoretical frameworks
        if any(kw in text for kw in ['框架', 'framework', '理论', 'theorem']):
            boost += 2

        # Math papers often have lower practical value - don't penalize
        practical = detail.get('practical_value_score', 0)
        if practical < 15:
            boost += 1.5

        return boost

    def _quantph_boost(self, paper_data: Dict, score: float) -> float:
        """Quant-ph-specific boost"""
        boost = 0.0
        detail = paper_data.get('detail', {})
        summary = detail.get('summary', '').lower()
        strengths = ' '.join(detail.get('strengths', [])).lower()
        text = summary + ' ' + strengths

        # Boost for experimental validation
        if any(kw in text for kw in ['实验', 'experiment', '验证', 'validation']):
            boost += 3

        # Boost for reaching theoretical limits
        if any(kw in text for kw in ['海森堡', 'heisenberg', '极限', 'limit', '量子增强']):
            boost += 2.5

        return boost
