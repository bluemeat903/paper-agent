#!/usr/bin/env python3
"""
批处理工具

支持批量处理多个论文批次
"""

import asyncio
import argparse
import json
import logging
from pathlib import Path
from datetime import datetime
import sys
import os

# 添加父目录到路径
sys.path.append(str(Path(__file__).parent.parent))

from main import ScoringPipelineV2

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class BatchProcessor:
    """批处理器"""

    def __init__(self, config_file: str):
        """
        Args:
            config_file: 批处理配置文件路径
        """
        self.config_file = Path(config_file)
        self.config = self._load_config()

    def _load_config(self) -> dict:
        """加载批处理配置"""
        logger.info(f"Loading batch config from {self.config_file}")
        with open(self.config_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    async def process_batch(
        self,
        batch_name: str,
        batch_config: dict
    ) -> dict:
        """
        处理单个批次

        Args:
            batch_name: 批次名称
            batch_config: 批次配置

        Returns:
            处理结果摘要
        """
        logger.info(f"\n{'='*80}")
        logger.info(f"Processing batch: {batch_name}")
        logger.info(f"{'='*80}")

        # 加载论文分类
        categories_path = batch_config.get('categories')
        with open(categories_path, 'r', encoding='utf-8') as f:
            paper_categories = json.load(f)

        paper_ids = list(paper_categories.keys())
        logger.info(f"Papers in batch: {len(paper_ids)}")

        # 加载校准数据（可选）
        calibration_data = None
        calibration_path = batch_config.get('calibration')
        if calibration_path and Path(calibration_path).exists():
            with open(calibration_path, 'r', encoding='utf-8') as f:
                calibration_data = json.load(f)

        # 加载GT数据（可选）
        gt_data = None
        gt_path = batch_config.get('gt')
        if gt_path and Path(gt_path).exists():
            with open(gt_path, 'r', encoding='utf-8') as f:
                gt_data = json.load(f)

        # 创建输出目录
        output_dir = Path(batch_config.get('output_dir', f'./output/{batch_name}'))
        output_dir.mkdir(parents=True, exist_ok=True)

        # 创建流水线
        pipeline = ScoringPipelineV2(
            papers_dir=batch_config.get('papers_dir'),
            output_dir=str(output_dir),
            use_vision=batch_config.get('use_vision', False)
        )

        # 运行
        start_time = datetime.now()

        try:
            results = await pipeline.run(
                paper_ids=paper_ids,
                paper_categories=paper_categories,
                calibration_data=calibration_data,
                gt_data=gt_data
            )

            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            # 返回摘要
            return {
                'batch_name': batch_name,
                'status': 'success',
                'n_papers': len(results),
                'duration_seconds': duration,
                'output_dir': str(output_dir),
                'top_paper': results[0]['paper_id'] if results else None
            }

        except Exception as e:
            logger.error(f"Batch {batch_name} failed: {e}", exc_info=True)

            return {
                'batch_name': batch_name,
                'status': 'failed',
                'error': str(e)
            }

    async def process_all(self):
        """处理所有批次"""
        batches = self.config.get('batches', {})
        logger.info(f"Total batches to process: {len(batches)}")

        results = []

        for batch_name, batch_config in batches.items():
            result = await self.process_batch(batch_name, batch_config)
            results.append(result)

        # 生成总结报告
        self._generate_summary_report(results)

        return results

    def _generate_summary_report(self, results: list):
        """生成总结报告"""
        print("\n" + "=" * 80)
        print("Batch Processing Summary")
        print("=" * 80)

        successful = [r for r in results if r['status'] == 'success']
        failed = [r for r in results if r['status'] == 'failed']

        print(f"Total batches: {len(results)}")
        print(f"Successful: {len(successful)}")
        print(f"Failed: {len(failed)}")
        print()

        if successful:
            print("Successful batches:")
            for r in successful:
                print(f"  ✓ {r['batch_name']}: {r['n_papers']} papers, "
                      f"{r['duration_seconds']:.1f}s, top: {r['top_paper']}")

        if failed:
            print("\nFailed batches:")
            for r in failed:
                print(f"  ✗ {r['batch_name']}: {r['error']}")

        print("=" * 80)


async def main():
    parser = argparse.ArgumentParser(
        description='Batch processing for V2 scoring system'
    )

    parser.add_argument(
        '--config',
        type=str,
        required=True,
        help='Path to batch configuration file (JSON)'
    )

    args = parser.parse_args()

    # 运行批处理
    processor = BatchProcessor(args.config)
    await processor.process_all()


if __name__ == "__main__":
    asyncio.run(main())
