#!/usr/bin/env python3
"""
运行V2评分系统的示例脚本
"""

import asyncio
import argparse
import json
import logging
from pathlib import Path
from main import ScoringPipelineV2

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='Run V2 Scoring Pipeline')

    parser.add_argument(
        '--papers_dir',
        type=str,
        required=True,
        help='Directory containing PDF files'
    )

    parser.add_argument(
        '--categories',
        type=str,
        required=True,
        help='Path to paper_categories.json'
    )

    parser.add_argument(
        '--calibration',
        type=str,
        default=None,
        help='Path to calibration_data.json (optional)'
    )

    parser.add_argument(
        '--gt',
        type=str,
        default=None,
        help='Path to gt_data.json (optional, for calibration)'
    )

    parser.add_argument(
        '--use_vision',
        action='store_true',
        help='Use vision model (glm-4v) for scoring'
    )

    parser.add_argument(
        '--output_dir',
        type=str,
        default=None,
        help='Output directory (default: ./output)'
    )

    args = parser.parse_args()

    # 加载论文分类
    logger.info(f"Loading paper categories from {args.categories}")
    with open(args.categories, 'r', encoding='utf-8') as f:
        paper_categories = json.load(f)

    paper_ids = list(paper_categories.keys())
    logger.info(f"Found {len(paper_ids)} papers across {len(set(paper_categories.values()))} categories")

    # 加载校准数据（如果有）
    calibration_data = None
    if args.calibration and Path(args.calibration).exists():
        logger.info(f"Loading calibration data from {args.calibration}")
        with open(args.calibration, 'r', encoding='utf-8') as f:
            calibration_data = json.load(f)
        logger.info(f"Loaded calibration data for {len(calibration_data)} categories")

    # 加载GT数据（如果有）
    gt_data = None
    if args.gt and Path(args.gt).exists():
        logger.info(f"Loading GT data from {args.gt}")
        with open(args.gt, 'r', encoding='utf-8') as f:
            gt_data = json.load(f)
        logger.info(f"Loaded GT data for {len(gt_data)} papers")

    # 创建流水线
    logger.info("Initializing scoring pipeline...")
    pipeline = ScoringPipelineV2(
        papers_dir=args.papers_dir,
        output_dir=args.output_dir,
        use_vision=args.use_vision
    )

    # 运行
    logger.info("Starting scoring pipeline...")
    try:
        results = await pipeline.run(
            paper_ids=paper_ids,
            paper_categories=paper_categories,
            calibration_data=calibration_data,
            gt_data=gt_data
        )

        logger.info(f"✓ Pipeline completed successfully!")
        logger.info(f"✓ Processed {len(results)} papers")
        logger.info(f"✓ Output saved to {pipeline.writer.output_dir}")

        # 打印Top 10
        print("\n" + "=" * 80)
        print("Top 10 Papers:")
        print("=" * 80)
        for i, result in enumerate(results[:10], 1):
            print(f"{i}. [{result['category']}] {result['paper_id']}")
            print(f"   Score: {result['final_score']:.2f}/5.0")
            print(f"   {result['takeaway']}")
            print()

    except Exception as e:
        logger.error(f"✗ Pipeline failed: {e}", exc_info=True)
        return 1

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
