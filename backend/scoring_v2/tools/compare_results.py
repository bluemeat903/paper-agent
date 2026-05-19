#!/usr/bin/env python3
"""
结果对比工具

功能：
1. 对比V1（glm_baseline.json）和V2（glm_ranking_v2.json）的排序
2. 计算Kendall-τ和Spearman-ρ相关性
3. 生成对比报告
"""

import json
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Tuple
from scipy.stats import kendalltau, spearmanr
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ResultComparator:
    """结果对比器"""

    def __init__(self):
        self.v1_results = {}
        self.v2_results = {}

    def load_results(self, v1_path: str, v2_path: str):
        """加载两个版本的结果"""
        logger.info(f"Loading V1 results from {v1_path}")
        with open(v1_path, 'r', encoding='utf-8') as f:
            self.v1_results = json.load(f)

        logger.info(f"Loading V2 results from {v2_path}")
        with open(v2_path, 'r', encoding='utf-8') as f:
            self.v2_results = json.load(f)

        logger.info(f"Loaded V1: {len(self.v1_results)} papers")
        logger.info(f"Loaded V2: {len(self.v2_results)} papers")

    def extract_rankings(self) -> Tuple[List[str], List[float], List[float]]:
        """
        提取排序信息

        Returns:
            (paper_ids, v1_scores, v2_scores)
        """
        common_papers = set(self.v1_results.keys()) & set(self.v2_results.keys())
        logger.info(f"Found {len(common_papers)} common papers")

        paper_ids = []
        v1_scores = []
        v2_scores = []

        for paper_id in common_papers:
            paper_ids.append(paper_id)
            v1_scores.append(self.v1_results[paper_id].get('score', 0))
            v2_scores.append(self.v2_results[paper_id].get('score', 0))

        return paper_ids, v1_scores, v2_scores

    def calculate_correlation(
        self,
        v1_scores: List[float],
        v2_scores: List[float]
    ) -> Dict:
        """计算相关性"""
        # Kendall's Tau
        tau, tau_p = kendalltau(v1_scores, v2_scores)

        # Spearman's Rho
        rho, rho_p = spearmanr(v1_scores, v2_scores)

        return {
            'kendall_tau': tau,
            'kendall_p_value': tau_p,
            'spearman_rho': rho,
            'spearman_p_value': rho_p
        }

    def find_major_differences(
        self,
        paper_ids: List[str],
        v1_scores: List[float],
        v2_scores: List[float],
        threshold: int = 10
    ) -> List[Dict]:
        """
        找出排名差异较大的论文

        Args:
            paper_ids: 论文ID列表
            v1_scores: V1分数
            v2_scores: V2分数
            threshold: 排名差异阈值

        Returns:
            差异列表
        """
        # 计算排名
        v1_ranks = self._scores_to_ranks(v1_scores)
        v2_ranks = self._scores_to_ranks(v2_scores)

        differences = []

        for i, paper_id in enumerate(paper_ids):
            rank_diff = abs(v1_ranks[i] - v2_ranks[i])

            if rank_diff >= threshold:
                differences.append({
                    'paper_id': paper_id,
                    'v1_rank': v1_ranks[i],
                    'v2_rank': v2_ranks[i],
                    'rank_diff': rank_diff,
                    'v1_score': v1_scores[i],
                    'v2_score': v2_scores[i],
                    'v1_summary': self.v1_results[paper_id].get('detail', {}).get('summary', 'N/A'),
                    'v2_summary': self.v2_results[paper_id].get('detail', {}).get('summary', 'N/A')
                })

        # 按差异降序排序
        differences.sort(key=lambda x: x['rank_diff'], reverse=True)

        return differences

    def _scores_to_ranks(self, scores: List[float]) -> List[int]:
        """分数转排名（分数高的排名靠前）"""
        sorted_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True
        )

        ranks = [0] * len(scores)
        for rank, idx in enumerate(sorted_indices, 1):
            ranks[idx] = rank

        return ranks

    def compare_by_category(self) -> Dict[str, Dict]:
        """按子类对比"""
        # 按子类分组
        papers_by_category = defaultdict(lambda: {'paper_ids': [], 'v1_scores': [], 'v2_scores': []})

        for paper_id in set(self.v1_results.keys()) & set(self.v2_results.keys()):
            category = self.v2_results[paper_id].get('detail', {}).get('category', 'unknown')

            papers_by_category[category]['paper_ids'].append(paper_id)
            papers_by_category[category]['v1_scores'].append(
                self.v1_results[paper_id].get('score', 0)
            )
            papers_by_category[category]['v2_scores'].append(
                self.v2_results[paper_id].get('score', 0)
            )

        # 计算每个子类的相关性
        category_correlations = {}

        for category, data in papers_by_category.items():
            if len(data['paper_ids']) >= 2:
                corr = self.calculate_correlation(
                    data['v1_scores'],
                    data['v2_scores']
                )
                category_correlations[category] = {
                    'n_papers': len(data['paper_ids']),
                    **corr
                }

        return category_correlations

    def generate_report(
        self,
        output_path: str,
        difference_threshold: int = 10
    ):
        """生成对比报告"""
        # 提取排序
        paper_ids, v1_scores, v2_scores = self.extract_rankings()

        # 计算整体相关性
        overall_corr = self.calculate_correlation(v1_scores, v2_scores)

        # 找出主要差异
        differences = self.find_major_differences(
            paper_ids, v1_scores, v2_scores, difference_threshold
        )

        # 按子类对比
        category_corr = self.compare_by_category()

        # 生成报告
        report_lines = []
        report_lines.append("=" * 80)
        report_lines.append("V1 vs V2 Comparison Report")
        report_lines.append("=" * 80)
        report_lines.append("")

        # 整体统计
        report_lines.append("## Overall Statistics")
        report_lines.append(f"Total papers compared: {len(paper_ids)}")
        report_lines.append(f"Kendall's Tau: {overall_corr['kendall_tau']:.4f} (p={overall_corr['kendall_p_value']:.4e})")
        report_lines.append(f"Spearman's Rho: {overall_corr['spearman_rho']:.4f} (p={overall_corr['spearman_p_value']:.4e})")
        report_lines.append("")

        # 按子类统计
        report_lines.append("## By Category")
        for category, corr in category_corr.items():
            report_lines.append(f"\n{category} ({corr['n_papers']} papers):")
            report_lines.append(f"  Kendall's Tau: {corr['kendall_tau']:.4f}")
            report_lines.append(f"  Spearman's Rho: {corr['spearman_rho']:.4f}")
        report_lines.append("")

        # 主要差异
        report_lines.append(f"## Major Differences (rank diff >= {difference_threshold})")
        report_lines.append(f"Found {len(differences)} papers with significant ranking changes")
        report_lines.append("")

        for i, diff in enumerate(differences[:20], 1):  # 只显示前20个
            report_lines.append(f"{i}. {diff['paper_id']}")
            report_lines.append(f"   V1: Rank #{diff['v1_rank']} (Score: {diff['v1_score']})")
            report_lines.append(f"   V2: Rank #{diff['v2_rank']} (Score: {diff['v2_score']})")
            report_lines.append(f"   Rank diff: {diff['rank_diff']}")
            report_lines.append(f"   V1 summary: {diff['v1_summary'][:100]}...")
            report_lines.append(f"   V2 summary: {diff['v2_summary'][:100]}...")
            report_lines.append("")

        report_lines.append("=" * 80)

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(report_lines))

        logger.info(f"Report saved to {output_path}")

        # 同时打印到控制台
        print("\n".join(report_lines[:50]))  # 打印前50行


def main():
    parser = argparse.ArgumentParser(
        description='Compare V1 and V2 scoring results'
    )

    parser.add_argument(
        '--v1',
        type=str,
        required=True,
        help='Path to V1 results (glm_baseline.json)'
    )

    parser.add_argument(
        '--v2',
        type=str,
        required=True,
        help='Path to V2 results (glm_ranking_v2.json)'
    )

    parser.add_argument(
        '--output',
        type=str,
        default='comparison_report.txt',
        help='Output report path'
    )

    parser.add_argument(
        '--threshold',
        type=int,
        default=10,
        help='Rank difference threshold for major differences'
    )

    args = parser.parse_args()

    # 运行对比
    comparator = ResultComparator()
    comparator.load_results(args.v1, args.v2)
    comparator.generate_report(args.output, args.threshold)


if __name__ == "__main__":
    main()
