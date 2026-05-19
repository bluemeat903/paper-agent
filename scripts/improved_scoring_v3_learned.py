#!/usr/bin/env python3
"""
Improved Scoring V3 - Learned from Ground Truth
Uses machine learning to learn what features correlate with high rankings
"""

import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.scoring.learned_ranker import LearnedRanker

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    logger.info("="*80)
    logger.info("IMPROVED SCORING V3 - LEARNED FROM GROUND TRUTH")
    logger.info("="*80)

    # Paths
    scores_path = 'scoring_results/final_multimodal_complete_dedup.json'
    categories_path = 'scoring_results/paper_category_mapping.json'
    ground_truth_path = 'scoring_results/ground_truth_rankings.json'
    output_path = 'scoring_results/improved_scores_v3_learned.json'

    # Initialize learned ranker
    ranker = LearnedRanker(scores_path, categories_path, ground_truth_path)

    # Evaluate accuracy on ground truth
    logger.info("\n" + "="*80)
    logger.info("EVALUATING ACCURACY")
    logger.info("="*80)

    accuracies = ranker.evaluate_accuracy()

    # Export scores
    logger.info("\n" + "="*80)
    logger.info("EXPORTING SCORES")
    logger.info("="*80)

    improved_scores = ranker.export_scores()

    # Save results
    with open(output_path, 'w') as f:
        json.dump(improved_scores, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved scores to: {output_path}")

    accuracy_path = output_path.replace('.json', '_accuracy.json')
    with open(accuracy_path, 'w') as f:
        json.dump(accuracies, f, indent=2)
    logger.info(f"Saved accuracies to: {accuracy_path}")

    logger.info("\n" + "="*80)
    logger.info("DONE!")
    logger.info("="*80)


if __name__ == '__main__':
    main()
