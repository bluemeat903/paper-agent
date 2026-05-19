"""
Rank Aggregator - 排序聚合器
实现BTL/PL聚合、融合、分散和跨类对齐
"""

import numpy as np
import logging
from typing import Dict, List, Tuple
from scipy.optimize import minimize
from collections import defaultdict

logger = logging.getLogger(__name__)


class RankAggregator:
    """
    排序聚合器

    功能：
    1. Bradley-Terry-Luce (BTL) 聚合成对比较
    2. Plackett-Luce (PL) 聚合列表排序
    3. 融合单篇评分与BTL/PL得分
    4. 子类内强制分散（相邻差距≥min_gap）
    5. 跨子类z-score对齐
    """

    def __init__(
        self,
        alpha: float = 0.45,
        min_gap: float = 0.7,
        l2_reg: float = 1e-3
    ):
        """
        Args:
            alpha: 融合系数（单篇评分权重）
            min_gap: 最小相邻差距（0-5制）
            l2_reg: L2正则化系数
        """
        self.alpha = alpha
        self.min_gap = min_gap
        self.l2_reg = l2_reg

    def fit_btl(
        self,
        pairs: List[Tuple[int, int, float]],
        n_items: int,
        max_iter: int = 100
    ) -> np.ndarray:
        """
        拟合Bradley-Terry-Luce模型

        Args:
            pairs: 成对比较结果 [(i, j, weight), ...]
                   表示i比j好，权重为weight（1=slight, 2=clear, 3=strong）
            n_items: 项目总数
            max_iter: 最大迭代次数

        Returns:
            潜在得分向量 theta (shape: n_items)
        """
        if len(pairs) == 0:
            # 没有成对比较，返回均匀分数
            return np.ones(n_items) * 2.5

        # 构建比较矩阵
        wins = np.zeros((n_items, n_items))
        counts = np.zeros((n_items, n_items))

        for i, j, weight in pairs:
            wins[i, j] += weight
            counts[i, j] += weight
            counts[j, i] += weight

        # 迭代优化
        theta = np.ones(n_items)

        for _ in range(max_iter):
            theta_old = theta.copy()

            for i in range(n_items):
                numerator = 0
                denominator = 0

                for j in range(n_items):
                    if counts[i, j] > 0:
                        numerator += wins[i, j]
                        denominator += counts[i, j] / (theta[i] + theta[j] + 1e-8)

                if denominator > 0:
                    theta[i] = numerator / (denominator + self.l2_reg)

            # 检查收敛
            if np.max(np.abs(theta - theta_old)) < 1e-5:
                break

        # 归一化到0-5
        theta = self._normalize_scores(theta)

        return theta

    def fit_pl(
        self,
        rankings: List[List[int]],
        n_items: int,
        max_iter: int = 100
    ) -> np.ndarray:
        """
        拟合Plackett-Luce模型

        Args:
            rankings: 排序列表 [[id1, id2, id3], ...]
                     从高到低
            n_items: 项目总数
            max_iter: 最大迭代次数

        Returns:
            潜在得分向量 theta
        """
        if len(rankings) == 0:
            return np.ones(n_items) * 2.5

        # 初始化
        theta = np.ones(n_items)

        for _ in range(max_iter):
            theta_old = theta.copy()

            # E-step: 计算期望
            for ranking in rankings:
                for pos, item_id in enumerate(ranking):
                    # 该位置及之后的所有项
                    remaining_ids = ranking[pos:]
                    sum_theta = sum(theta[rid] for rid in remaining_ids) + 1e-8

                    # 更新
                    theta[item_id] += 1.0 / sum_theta

            # M-step: 正则化
            theta = theta / (len(rankings) + self.l2_reg)

            # 检查收敛
            if np.max(np.abs(theta - theta_old)) < 1e-5:
                break

        # 归一化到0-5
        theta = self._normalize_scores(theta)

        return theta

    def fuse_scores(
        self,
        wps_scores: np.ndarray,
        btl_scores: np.ndarray
    ) -> np.ndarray:
        """
        融合单篇评分与BTL/PL得分

        Args:
            wps_scores: 单篇加权评分 (WPS)
            btl_scores: BTL/PL聚合得分

        Returns:
            融合后的分数
        """
        fused = self.alpha * wps_scores + (1 - self.alpha) * btl_scores
        return fused

    def enforce_dispersion(
        self,
        scores: np.ndarray,
        item_ids: List[str],
        rubric_priority: List[str],
        dimension_scores: Dict[str, np.ndarray]
    ) -> Tuple[np.ndarray, List[Dict]]:
        """
        强制分散：确保相邻差距≥min_gap

        Args:
            scores: 融合后的分数
            item_ids: 项目ID列表
            rubric_priority: 维度优先级
            dimension_scores: 各维度分数 {dim: np.ndarray}

        Returns:
            (调整后的分数, 审计记录)
        """
        # 排序
        sorted_indices = np.argsort(-scores)  # 从高到低
        adjusted_scores = scores.copy()
        audit = []

        for i in range(len(sorted_indices) - 1):
            idx_high = sorted_indices[i]
            idx_low = sorted_indices[i + 1]

            gap = adjusted_scores[idx_high] - adjusted_scores[idx_low]

            if gap < self.min_gap:
                # 需要拉开
                adjustment_needed = self.min_gap - gap

                # 检查维度优先级，决定如何调整
                should_adjust = self._check_priority_justification(
                    idx_high, idx_low, rubric_priority, dimension_scores
                )

                if should_adjust:
                    # 向上调整高分项
                    adjusted_scores[idx_high] += adjustment_needed / 2
                    # 向下调整低分项
                    adjusted_scores[idx_low] -= adjustment_needed / 2

                    # 确保在0-5范围内
                    adjusted_scores = np.clip(adjusted_scores, 0, 5)

                    audit.append({
                        'high_id': item_ids[idx_high],
                        'low_id': item_ids[idx_low],
                        'original_gap': gap,
                        'adjusted_gap': adjusted_scores[idx_high] - adjusted_scores[idx_low],
                        'reason': 'Enforced minimum gap for distinguishability'
                    })

        return adjusted_scores, audit

    def _check_priority_justification(
        self,
        idx_high: int,
        idx_low: int,
        rubric_priority: List[str],
        dimension_scores: Dict[str, np.ndarray]
    ) -> bool:
        """
        检查是否有优先级维度支持当前排序

        Args:
            idx_high: 高分项索引
            idx_low: 低分项索引
            rubric_priority: 维度优先级
            dimension_scores: 各维度分数

        Returns:
            是否应该调整
        """
        # 检查前3个优先级维度
        for dim in rubric_priority[:3]:
            if dim in dimension_scores:
                high_score = dimension_scores[dim][idx_high]
                low_score = dimension_scores[dim][idx_low]

                if high_score > low_score + 0.5:
                    # 高分项在高优先级维度上显著领先
                    return True

        # 默认允许调整
        return True

    def cross_category_align(
        self,
        scores_by_category: Dict[str, np.ndarray],
        scale_factor: float = 0.8,
        mean_regression: float = 0.2
    ) -> Dict[str, np.ndarray]:
        """
        跨子类对齐

        Args:
            scores_by_category: {category: scores}
            scale_factor: 缩放系数（温和缩放）
            mean_regression: 均值回归系数

        Returns:
            对齐后的分数 {category: aligned_scores}
        """
        aligned = {}

        # 计算全局均值
        all_scores = np.concatenate(list(scores_by_category.values()))
        global_mean = np.mean(all_scores)
        global_std = np.std(all_scores) + 1e-8

        for category, scores in scores_by_category.items():
            # z-score标准化
            cat_mean = np.mean(scores)
            cat_std = np.std(scores) + 1e-8

            z_scores = (scores - cat_mean) / cat_std

            # 缩放到全局分布
            scaled_scores = z_scores * global_std + global_mean

            # 温和缩放 + 均值回归
            aligned_scores = (
                scale_factor * scaled_scores +
                mean_regression * global_mean +
                (1 - scale_factor - mean_regression) * scores
            )

            # 确保在0-5范围内
            aligned_scores = np.clip(aligned_scores, 0, 5)

            aligned[category] = aligned_scores

            logger.info(
                f"Category {category}: mean {cat_mean:.2f} → {np.mean(aligned_scores):.2f}, "
                f"std {cat_std:.2f} → {np.std(aligned_scores):.2f}"
            )

        return aligned

    def _normalize_scores(self, theta: np.ndarray) -> np.ndarray:
        """
        归一化分数到0-5区间

        Args:
            theta: 原始得分

        Returns:
            归一化后的分数
        """
        theta_min = np.min(theta)
        theta_max = np.max(theta)

        if theta_max - theta_min < 1e-8:
            # 所有分数相同
            return np.ones_like(theta) * 2.5

        # 线性归一化到0-5
        normalized = (theta - theta_min) / (theta_max - theta_min) * 5.0

        return normalized


def test_rank_aggregator():
    """测试函数"""
    aggregator = RankAggregator(alpha=0.45, min_gap=0.7)

    # 测试BTL
    print("Testing BTL...")
    pairs = [
        (0, 1, 2),  # 0 clearly beats 1
        (0, 2, 3),  # 0 strongly beats 2
        (1, 2, 1),  # 1 slightly beats 2
    ]
    theta_btl = aggregator.fit_btl(pairs, n_items=3)
    print(f"BTL scores: {theta_btl}")

    # 测试PL
    print("\nTesting PL...")
    rankings = [
        [0, 1, 2],
        [0, 1, 2],
        [0, 2, 1]
    ]
    theta_pl = aggregator.fit_pl(rankings, n_items=3)
    print(f"PL scores: {theta_pl}")

    # 测试融合
    print("\nTesting fusion...")
    wps_scores = np.array([4.0, 3.5, 3.0])
    fused = aggregator.fuse_scores(wps_scores, theta_btl)
    print(f"Fused scores: {fused}")

    # 测试分散
    print("\nTesting dispersion...")
    item_ids = ['A', 'B', 'C']
    rubric_priority = ['architecture_primitive', 'alignment_posttrain']
    dimension_scores = {
        'architecture_primitive': np.array([4.5, 3.5, 3.0])
    }

    adjusted, audit = aggregator.enforce_dispersion(
        fused, item_ids, rubric_priority, dimension_scores
    )
    print(f"Adjusted scores: {adjusted}")
    print(f"Audit: {audit}")

    # 测试跨类对齐
    print("\nTesting cross-category alignment...")
    scores_by_cat = {
        'cs.CV': np.array([4.5, 4.0, 3.5]),
        'math.PR': np.array([3.0, 2.5, 2.0])
    }
    aligned = aggregator.cross_category_align(scores_by_cat)
    print(f"Aligned scores:")
    for cat, scores in aligned.items():
        print(f"  {cat}: {scores}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_rank_aggregator()
