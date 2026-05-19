#!/usr/bin/env python3
"""
校准数据准备工具

功能：
1. 从现有评分结果（如glm_baseline.json）中提取GT数据
2. 生成匿名化的校准理由
3. 导出calibration_data.json和gt_data.json
"""

import json
import argparse
import logging
from pathlib import Path
from typing import Dict, List
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class CalibrationDataPreparator:
    """校准数据准备器"""

    def __init__(self):
        self.paper_categories = {}
        self.scoring_results = {}

    def load_baseline(self, baseline_path: str):
        """加载现有的评分结果"""
        logger.info(f"Loading baseline from {baseline_path}")
        with open(baseline_path, 'r', encoding='utf-8') as f:
            self.scoring_results = json.load(f)
        logger.info(f"Loaded {len(self.scoring_results)} papers")

    def load_categories(self, categories_path: str):
        """加载论文分类"""
        logger.info(f"Loading categories from {categories_path}")
        with open(categories_path, 'r', encoding='utf-8') as f:
            self.paper_categories = json.load(f)
        logger.info(f"Loaded {len(self.paper_categories)} paper categories")

    def extract_top_papers_per_category(
        self,
        n_per_category: int = 3
    ) -> List[Dict]:
        """
        从每个子类中提取top-N论文作为GT

        Args:
            n_per_category: 每个子类提取的论文数

        Returns:
            GT数据列表
        """
        # 按子类分组
        papers_by_category = defaultdict(list)

        for paper_filename, result in self.scoring_results.items():
            paper_id = paper_filename.replace('.pdf', '')
            category = result.get('detail', {}).get('category') or \
                       self.paper_categories.get(paper_id)

            if category:
                papers_by_category[category].append({
                    'id': paper_id,
                    'score': result.get('score', 0),
                    'summary': result.get('detail', {}).get('summary', ''),
                    'strengths': result.get('detail', {}).get('strengths', []),
                    'category': category
                })

        # 提取每个子类的top-N
        gt_data = []
        for category, papers in papers_by_category.items():
            # 按分数排序
            sorted_papers = sorted(papers, key=lambda p: p['score'], reverse=True)

            # 取top-N
            top_papers = sorted_papers[:n_per_category]

            for rank, paper in enumerate(top_papers, 1):
                gt_data.append({
                    'id': paper['id'],
                    'rank': rank,
                    'category': category,
                    'reason': self._anonymize_reason(paper)
                })

            logger.info(f"Category {category}: extracted {len(top_papers)} papers")

        return gt_data

    def _anonymize_reason(self, paper: Dict) -> str:
        """
        匿名化理由（移除具体论文名）

        Args:
            paper: 论文信息

        Returns:
            匿名化的理由
        """
        summary = paper.get('summary', '')
        strengths = paper.get('strengths', [])

        # 构建匿名化理由
        reason_parts = []

        if summary:
            # 移除可能的论文标题
            anonymized_summary = summary
            reason_parts.append(f"该论文{anonymized_summary}")

        if strengths:
            for strength in strengths[:2]:  # 只取前2个优点
                reason_parts.append(f"优势：{strength}")

        return "；".join(reason_parts)

    def generate_calibration_justifications(
        self,
        gt_data: List[Dict]
    ) -> Dict[str, List[str]]:
        """
        生成校准理由（匿名化）

        Args:
            gt_data: GT数据

        Returns:
            {category: [justifications]}
        """
        justifications_by_category = defaultdict(list)

        for gt in gt_data:
            category = gt['category']
            reason = gt['reason']

            if reason:
                justifications_by_category[category].append(reason)

        return dict(justifications_by_category)

    def save_calibration_data(
        self,
        calibration_data: Dict[str, List[str]],
        output_path: str
    ):
        """保存校准数据"""
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(calibration_data, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved calibration data to {output_path}")

    def save_gt_data(
        self,
        gt_data: List[Dict],
        output_path: str
    ):
        """保存GT数据"""
        # 移除reason字段（不需要在GT文件中）
        gt_output = [
            {
                'id': gt['id'],
                'rank': gt['rank'],
                'category': gt['category']
            }
            for gt in gt_data
        ]

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(gt_output, f, indent=2, ensure_ascii=False)
        logger.info(f"Saved GT data to {output_path}")

    def prepare(
        self,
        baseline_path: str,
        categories_path: str,
        output_dir: str,
        n_per_category: int = 3
    ):
        """
        完整流程

        Args:
            baseline_path: 现有评分结果路径
            categories_path: 论文分类文件路径
            output_dir: 输出目录
            n_per_category: 每个子类提取的论文数
        """
        # 加载数据
        self.load_baseline(baseline_path)
        self.load_categories(categories_path)

        # 提取GT
        gt_data = self.extract_top_papers_per_category(n_per_category)
        logger.info(f"Extracted {len(gt_data)} GT papers total")

        # 生成校准理由
        calibration_data = self.generate_calibration_justifications(gt_data)

        # 保存
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        self.save_calibration_data(
            calibration_data,
            str(output_dir / 'calibration_data.json')
        )

        self.save_gt_data(
            gt_data,
            str(output_dir / 'gt_data.json')
        )

        # 打印统计
        print("\n" + "=" * 80)
        print("Calibration Data Summary")
        print("=" * 80)
        for category, justifications in calibration_data.items():
            print(f"{category}: {len(justifications)} justifications")
        print(f"\nTotal GT papers: {len(gt_data)}")
        print(f"Output directory: {output_dir}")
        print("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description='Prepare calibration data from existing scoring results'
    )

    parser.add_argument(
        '--baseline',
        type=str,
        required=True,
        help='Path to baseline scoring results (e.g., glm_baseline.json)'
    )

    parser.add_argument(
        '--categories',
        type=str,
        required=True,
        help='Path to paper_categories.json'
    )

    parser.add_argument(
        '--output_dir',
        type=str,
        default='./calibration_output',
        help='Output directory for calibration data'
    )

    parser.add_argument(
        '--n_per_category',
        type=int,
        default=3,
        help='Number of papers to extract per category (default: 3)'
    )

    args = parser.parse_args()

    # 运行
    preparator = CalibrationDataPreparator()
    preparator.prepare(
        baseline_path=args.baseline,
        categories_path=args.categories,
        output_dir=args.output_dir,
        n_per_category=args.n_per_category
    )


if __name__ == "__main__":
    main()
