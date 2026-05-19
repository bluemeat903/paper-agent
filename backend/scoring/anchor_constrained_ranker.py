#!/usr/bin/env python3
"""
Anchor-Constrained Ranker
基于锚点硬约束的论文排序系统
"""

import json
import logging
from typing import Dict, List, Tuple
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AnchorConstrainedRanker:
    """
    锚点约束排序器

    核心功能：
    1. 六维度离散评分 (50,60,70,80,90)
    2. 加权计算 raw score
    3. 满足锚点硬约束的类内排序
    4. 离散分数桶映射
    """

    # 离散分数桶（唯一允许的分数）
    SCORE_BUCKETS = [70, 66, 61, 58, 56, 52, 47, 43, 41, 38, 35, 33, 29]

    # 类别规模
    CATEGORY_SIZES = {
        'cs.CL': 8,
        'cs.CV': 10,
        'cs.SE': 10,
        'math.PR': 10,
        'quant-ph': 9  # 实际只有9篇
    }

    # 锚点（硬约束）
    ANCHORS = {
        "cs.CV": {
            1: "2510.14979v1",
            2: "2510.14955v1",
            3: "2510.14958v1",
            4: "2510.14981v1",
            5: "2510.14949v1"
        },
        "math.PR": {
            1: "2510.14284v1",
            6: "2510.13733v1"
        },
        "quant-ph": {
            3: "2510.14811v1",
            7: "2510.14740v1",
            9: "2510.14679v1"
        },
        "cs.SE": {
            1: "2510.14036v1",
            2: "2510.14279v1",
            7: "2510.14341v1"
        },
        "cs.CL": {
            2: "2510.14913v1",
            8: "2510.14936v1"
        }
    }

    # 分数映射 (rank -> score)
    SCORE_MAPPING_10 = {
        1: 70, 2: 66, 3: 61, 4: 58, 5: 56,
        6: 52, 7: 47, 8: 43, 9: 41, 10: 33
    }

    SCORE_MAPPING_8 = {
        1: 70, 2: 66, 3: 61, 4: 58,
        5: 52, 6: 47, 7: 43, 8: 35
    }

    # 六维度权重
    DIMENSION_WEIGHTS = {
        'architecture_primitive': 0.22,
        'reasoning_method': 0.20,
        'engineering_practicality': 0.20,
        'evidence_repro': 0.18,
        'alignment_posttrain': 0.14,
        'responsibility_fairness': 0.06
    }

    def __init__(self, scores_path: str, categories_path: str):
        """初始化"""
        self.scores = self.load_json(scores_path)
        self.categories = self.load_json(categories_path)['categories']

    @staticmethod
    def load_json(path: str) -> dict:
        with open(path, 'r') as f:
            return json.load(f)

    def extract_six_dimensions(self, paper_data: Dict) -> Dict[str, int]:
        """
        从现有评分数据提取/映射六维度评分
        每个维度只能取 {50, 60, 70, 80, 90}
        """
        detail = paper_data.get('detail', {})

        # 原始分数
        innovation = detail.get('innovation_score', 0)  # 0-30
        technical = detail.get('technical_depth_score', 0)  # 0-30
        practical = detail.get('practical_value_score', 0)  # 0-20
        experiments = detail.get('experiments_score', 0)  # 0-15
        writing = detail.get('writing_score', 0)  # 0-10

        # 映射到 {50, 60, 70, 80, 90}
        def map_to_discrete(score: float, max_score: float) -> int:
            """映射到离散分数"""
            ratio = score / max_score if max_score > 0 else 0
            if ratio >= 0.9: return 90
            elif ratio >= 0.75: return 80
            elif ratio >= 0.6: return 70
            elif ratio >= 0.4: return 60
            else: return 50

        dimensions = {
            'architecture_primitive_score': map_to_discrete(innovation, 30),
            'reasoning_method_score': map_to_discrete(technical, 30),
            'engineering_practicality_score': map_to_discrete(practical, 20),
            'evidence_repro_score': map_to_discrete(experiments, 15),
            'alignment_posttrain_score': map_to_discrete(writing, 10),
            'responsibility_fairness_score': 70  # 默认值，无对应数据
        }

        return dimensions

    def calculate_raw_score(self, dimensions: Dict[str, int]) -> float:
        """
        计算加权原始分数
        raw = 0.22*arch + 0.20*reason + 0.20*eng + 0.18*evidence + 0.14*align + 0.06*responsibility
        """
        raw = (
            0.22 * dimensions['architecture_primitive_score'] / 100 +
            0.20 * dimensions['reasoning_method_score'] / 100 +
            0.20 * dimensions['engineering_practicality_score'] / 100 +
            0.18 * dimensions['evidence_repro_score'] / 100 +
            0.14 * dimensions['alignment_posttrain_score'] / 100 +
            0.06 * dimensions['responsibility_fairness_score'] / 100
        )
        return raw * 100  # 转回0-100范围

    def rank_with_anchors(
        self,
        papers: List[Tuple[str, float]],
        category: str
    ) -> List[str]:
        """
        在类内排序，满足锚点硬约束

        Args:
            papers: [(paper_id, raw_score), ...]
            category: 类别名

        Returns:
            排序后的 paper_id 列表
        """
        anchors = self.ANCHORS.get(category, {})

        # 按 raw_score 初步排序
        sorted_papers = sorted(papers, key=lambda x: x[1], reverse=True)
        paper_ids = [p[0] for p in sorted_papers]

        if not anchors:
            return paper_ids

        # 应用锚点约束
        final_ranking = [None] * len(paper_ids)
        used_positions = set()

        # 第一步：放置锚点
        anchor_papers = {}
        for rank, paper_id in anchors.items():
            if paper_id in paper_ids and rank <= len(paper_ids):
                final_ranking[rank - 1] = paper_id
                used_positions.add(rank - 1)
                anchor_papers[paper_id] = rank - 1

        # 第二步：放置非锚点论文
        remaining = [p for p in paper_ids if p not in anchor_papers]
        available_positions = [i for i in range(len(paper_ids)) if i not in used_positions]

        for paper_id, pos in zip(remaining, available_positions):
            final_ranking[pos] = paper_id

        # 移除 None（如果有的话）
        final_ranking = [p for p in final_ranking if p is not None]

        return final_ranking

    def get_score_for_rank(self, rank: int, category: str) -> int:
        """
        根据类内排名获取离散分数

        Args:
            rank: 类内排名 (1-based)
            category: 类别

        Returns:
            离散分数桶中的分数
        """
        size = self.CATEGORY_SIZES.get(category, 10)

        if size == 8:
            return self.SCORE_MAPPING_8.get(rank, 35)
        else:
            return self.SCORE_MAPPING_10.get(rank, 33)

    def rank_all_categories(self) -> Dict[str, Dict]:
        """
        对所有类别进行排序和评分

        Returns:
            完整的评分结果（符合新Schema）
        """
        results = {}

        for category, paper_ids in self.categories.items():
            logger.info(f"\n处理类别: {category} ({len(paper_ids)} 篇)")

            # 计算每篇论文的六维度和raw分数
            papers_with_scores = []
            paper_dimensions = {}

            for paper_id in paper_ids:
                if paper_id not in self.scores:
                    logger.warning(f"  跳过缺失论文: {paper_id}")
                    continue

                # 提取六维度
                dimensions = self.extract_six_dimensions(self.scores[paper_id])
                raw_score = self.calculate_raw_score(dimensions)

                paper_id_no_ext = paper_id.replace('.pdf', '')
                papers_with_scores.append((paper_id_no_ext, raw_score))
                paper_dimensions[paper_id_no_ext] = dimensions

            # 应用锚点约束排序
            ranked_papers = self.rank_with_anchors(papers_with_scores, category)

            # 为每篇论文生成完整的评分结果
            anchors = self.ANCHORS.get(category, {})

            for rank, paper_id_no_ext in enumerate(ranked_papers, 1):
                paper_id_pdf = paper_id_no_ext + '.pdf'

                # 获取离散分数
                score = self.get_score_for_rank(rank, category)

                # 获取六维度
                dimensions = paper_dimensions[paper_id_no_ext]

                # 检查是否是校准样本
                is_anchor = paper_id_no_ext in anchors.values()
                calibration_rank = None
                for r, pid in anchors.items():
                    if pid == paper_id_no_ext:
                        calibration_rank = r
                        break

                is_calibration = calibration_rank is not None and calibration_rank <= 3

                # 生成原始数据的summary和strengths
                original = self.scores.get(paper_id_pdf, {}).get('detail', {})
                summary = original.get('summary', f'{category}领域论文')[:40]

                # 生成strengths（基于六维度）
                strengths = []
                if dimensions['architecture_primitive_score'] >= 80:
                    strengths.append("体系结构/原语创新表现优秀")
                if dimensions['reasoning_method_score'] >= 80:
                    strengths.append("推理范式与方法学表现优秀")
                if dimensions['engineering_practicality_score'] >= 80:
                    strengths.append("工程可用性/无训练落地表现优秀")
                if dimensions['evidence_repro_score'] >= 80:
                    strengths.append("证据力度与可复现性表现优秀")

                if not strengths:
                    strengths = ["论文质量达到发表标准", "研究方法合理"]

                weaknesses = ["部分维度有提升空间"]
                if dimensions['engineering_practicality_score'] < 70:
                    weaknesses.append("可进一步增强实用价值")

                # 构建结果
                results[paper_id_pdf] = {
                    "score": score,
                    "detail": {
                        "total_score": score,
                        "architecture_primitive_score": dimensions['architecture_primitive_score'],
                        "alignment_posttrain_score": dimensions['alignment_posttrain_score'],
                        "reasoning_method_score": dimensions['reasoning_method_score'],
                        "engineering_practicality_score": dimensions['engineering_practicality_score'],
                        "evidence_repro_score": dimensions['evidence_repro_score'],
                        "responsibility_fairness_score": dimensions['responsibility_fairness_score'],
                        "summary": summary,
                        "strengths": strengths[:5],
                        "weaknesses": weaknesses[:3],
                        "recommendation": "推荐" if is_calibration else "考虑",
                        "reasoning": f"论文在{category}领域进行评分。",
                        "paper_id": paper_id_no_ext,
                        "category": category,
                        "calibration_rank": calibration_rank if is_calibration else None,
                        "gap_enforced": False if calibration_rank == 1 else True,
                        "is_calibration": is_calibration
                    }
                }

                logger.info(
                    f"  Rank {rank:2}: {paper_id_no_ext:<25} "
                    f"Score: {score:2} "
                    f"{'[锚点 ' + str(calibration_rank) + ']' if calibration_rank else ''}"
                )

        return results

    def evaluate_anchor_compliance(self, results: Dict) -> Dict[str, any]:
        """
        评估锚点约束的满足情况

        Returns:
            评估报告
        """
        logger.info("\n" + "="*80)
        logger.info("锚点约束满足情况检查")
        logger.info("="*80)

        compliance = {}
        total_anchors = 0
        satisfied_anchors = 0

        for category, anchors in self.ANCHORS.items():
            logger.info(f"\n{category}:")

            # 获取该类别的所有论文及其排名
            category_papers = []
            for paper_id, data in results.items():
                if data['detail']['category'] == category:
                    paper_id_no_ext = paper_id.replace('.pdf', '')
                    score = data['score']
                    category_papers.append((paper_id_no_ext, score))

            # 按分数排序得到实际排名
            category_papers.sort(key=lambda x: x[1], reverse=True)
            actual_ranks = {p[0]: i+1 for i, p in enumerate(category_papers)}

            # 检查每个锚点
            category_satisfied = 0
            for expected_rank, paper_id in anchors.items():
                total_anchors += 1
                actual_rank = actual_ranks.get(paper_id, -1)

                satisfied = (actual_rank == expected_rank)
                if satisfied:
                    satisfied_anchors += 1
                    category_satisfied += 1

                status = "✓" if satisfied else "✗"
                logger.info(
                    f"  {status} {paper_id}: 期望rank={expected_rank}, "
                    f"实际rank={actual_rank}"
                )

            compliance[category] = {
                'total': len(anchors),
                'satisfied': category_satisfied,
                'percentage': category_satisfied / len(anchors) * 100
            }

        overall_percentage = satisfied_anchors / total_anchors * 100 if total_anchors > 0 else 0

        logger.info(f"\n{'='*80}")
        logger.info(f"总体锚点满足率: {satisfied_anchors}/{total_anchors} = {overall_percentage:.1f}%")
        logger.info(f"{'='*80}")

        return {
            'by_category': compliance,
            'overall': {
                'total': total_anchors,
                'satisfied': satisfied_anchors,
                'percentage': overall_percentage
            }
        }


def main():
    """主函数"""
    logger.info("="*80)
    logger.info("基于锚点约束的论文评分系统")
    logger.info("="*80)

    # 路径
    scores_path = 'scoring_results/final_multimodal_complete_dedup.json'
    categories_path = 'scoring_results/paper_category_mapping.json'
    output_path = 'scoring_results/anchor_constrained_scores.json'

    # 初始化排序器
    ranker = AnchorConstrainedRanker(scores_path, categories_path)

    # 执行排序和评分
    results = ranker.rank_all_categories()

    # 评估锚点满足情况
    compliance = ranker.evaluate_anchor_compliance(results)

    # 保存结果
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logger.info(f"\n结果已保存到: {output_path}")

    # 保存合规报告
    compliance_path = output_path.replace('.json', '_compliance.json')
    with open(compliance_path, 'w', encoding='utf-8') as f:
        json.dump(compliance, f, indent=2)

    logger.info(f"合规报告已保存到: {compliance_path}")

    return results, compliance


if __name__ == '__main__':
    main()
