"""
Calibrator - 校准器
用GT数据拟合参数（α、维度权重、跨类缩放）
"""

import numpy as np
import logging
from typing import Dict, List, Tuple
from scipy.optimize import minimize
from scipy.stats import kendalltau, spearmanr
import json

logger = logging.getLogger(__name__)


class Calibrator:
    """
    校准器

    优化目标：最大化 Kendall-τ / Spearman-ρ
    可调参数：
    - alpha: 融合系数
    - dimension_weights: 各维度权重
    - cross_category_scale: 跨类缩放系数
    """

    def __init__(
        self,
        initial_alpha: float = 0.45,
        initial_weights: Dict[str, float] = None,
        l2_penalty: float = 0.01
    ):
        """
        Args:
            initial_alpha: 初始融合系数
            initial_weights: 初始维度权重
            l2_penalty: L2正则化惩罚
        """
        self.initial_alpha = initial_alpha
        self.initial_weights = initial_weights or {}
        self.l2_penalty = l2_penalty

        self.best_alpha = initial_alpha
        self.best_weights = initial_weights or {}
        self.best_scale = 0.8

    def calibrate(
        self,
        gt_data: List[Dict],
        prediction_data: List[Dict],
        category: str
    ) -> Dict:
        """
        校准参数

        Args:
            gt_data: GT数据
                [
                    {'id': str, 'rank': int, 'category': str},
                    ...
                ]
            prediction_data: 预测数据
                [
                    {
                        'id': str,
                        'wps': float,
                        'scores': {dim: score},
                        'category': str
                    },
                    ...
                ]
            category: 子类名称

        Returns:
            校准后的参数字典
        """
        # 过滤出该子类的GT
        gt_filtered = [d for d in gt_data if d.get('category') == category]
        pred_filtered = [d for d in prediction_data if d.get('category') == category]

        if len(gt_filtered) == 0 or len(pred_filtered) == 0:
            logger.warning(f"No GT or prediction data for {category}")
            return self._get_default_params()

        # 构建ID到索引的映射
        id_to_idx = {d['id']: i for i, d in enumerate(pred_filtered)}

        # GT排名
        gt_ranks = {}
        for d in gt_filtered:
            if d['id'] in id_to_idx:
                gt_ranks[d['id']] = d['rank']

        if len(gt_ranks) < 2:
            logger.warning(f"Too few GT data points for {category}")
            return self._get_default_params()

        # 提取维度名称
        dimension_names = list(self.initial_weights.keys())
        if not dimension_names and pred_filtered:
            dimension_names = list(pred_filtered[0].get('scores', {}).keys())

        # 优化alpha和weights
        logger.info(f"Calibrating parameters for {category}...")

        # 初始参数向量: [alpha, w1, w2, ..., w6]
        x0 = [self.initial_alpha] + [
            self.initial_weights.get(dim, 1.0 / len(dimension_names))
            for dim in dimension_names
        ]

        # 目标函数
        def objective(x):
            alpha = x[0]
            weights = x[1:]

            # 计算预测分数
            pred_scores = self._compute_scores(
                pred_filtered, alpha, dimension_names, weights
            )

            # 提取GT对应的预测分数
            gt_pred = []
            gt_true = []
            for paper_id, gt_rank in gt_ranks.items():
                if paper_id in id_to_idx:
                    idx = id_to_idx[paper_id]
                    gt_pred.append(pred_scores[idx])
                    gt_true.append(-gt_rank)  # 负数因为rank越小越好

            # 计算Kendall-τ（最大化）
            if len(gt_pred) > 1:
                tau, _ = kendalltau(gt_true, gt_pred)
            else:
                tau = 0

            # L2正则化（权重约束）
            weight_penalty = self.l2_penalty * np.sum((weights - 1.0 / len(weights)) ** 2)

            # 最小化负相关性
            return -tau + weight_penalty

        # 约束条件
        constraints = [
            # alpha在[0, 1]
            {'type': 'ineq', 'fun': lambda x: x[0]},
            {'type': 'ineq', 'fun': lambda x: 1 - x[0]},
            # 权重和为1
            {'type': 'eq', 'fun': lambda x: np.sum(x[1:]) - 1.0},
            # 权重非负
        ] + [
            {'type': 'ineq', 'fun': lambda x, i=i: x[i + 1]}
            for i in range(len(dimension_names))
        ] + [
            # 权重有序（可选，维持优先级）
            # {'type': 'ineq', 'fun': lambda x, i=i: x[i + 1] - x[i + 2]}
            # for i in range(len(dimension_names) - 1)
        ]

        # 优化
        result = minimize(
            objective,
            x0,
            method='SLSQP',
            constraints=constraints,
            options={'maxiter': 200}
        )

        if result.success:
            self.best_alpha = result.x[0]
            self.best_weights = {
                dim: result.x[i + 1]
                for i, dim in enumerate(dimension_names)
            }

            # 计算最终相关性
            final_tau = -result.fun + self.l2_penalty * np.sum(
                (result.x[1:] - 1.0 / len(dimension_names)) ** 2
            )

            logger.info(
                f"Calibration for {category}: alpha={self.best_alpha:.3f}, "
                f"Kendall-τ={final_tau:.3f}"
            )
        else:
            logger.warning(f"Calibration failed for {category}, using initial values")

        return {
            'alpha': self.best_alpha,
            'weights': self.best_weights,
            'cross_category_scale': self.best_scale
        }

    def _compute_scores(
        self,
        pred_data: List[Dict],
        alpha: float,
        dimension_names: List[str],
        weights: List[float]
    ) -> np.ndarray:
        """
        根据参数计算分数

        Args:
            pred_data: 预测数据
            alpha: 融合系数
            dimension_names: 维度名称列表
            weights: 维度权重

        Returns:
            分数数组
        """
        scores = []

        for d in pred_data:
            # 计算加权维度分数
            weighted_dim_score = 0
            for dim, w in zip(dimension_names, weights):
                weighted_dim_score += d.get('scores', {}).get(dim, 0) * w

            # 融合WPS（如果有）
            wps = d.get('wps', weighted_dim_score)
            fused = alpha * wps + (1 - alpha) * weighted_dim_score

            scores.append(fused)

        return np.array(scores)

    def _get_default_params(self) -> Dict:
        """返回默认参数"""
        return {
            'alpha': self.initial_alpha,
            'weights': self.initial_weights,
            'cross_category_scale': 0.8
        }

    def save_params(self, filepath: str, params: Dict):
        """保存校准参数"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(params, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved calibration params to {filepath}")

    def load_params(self, filepath: str) -> Dict:
        """加载校准参数"""
        with open(filepath, 'r', encoding='utf-8') as f:
            params = json.load(f)

        logger.info(f"Loaded calibration params from {filepath}")
        return params


def test_calibrator():
    """测试函数"""
    # 模拟GT数据
    gt_data = [
        {'id': 'paper_1', 'rank': 1, 'category': 'cs.CV'},
        {'id': 'paper_2', 'rank': 2, 'category': 'cs.CV'},
        {'id': 'paper_3', 'rank': 3, 'category': 'cs.CV'},
    ]

    # 模拟预测数据
    pred_data = [
        {
            'id': 'paper_1',
            'wps': 4.0,
            'scores': {'architecture_primitive': 4.5, 'alignment_posttrain': 3.5},
            'category': 'cs.CV'
        },
        {
            'id': 'paper_2',
            'wps': 3.5,
            'scores': {'architecture_primitive': 3.5, 'alignment_posttrain': 3.5},
            'category': 'cs.CV'
        },
        {
            'id': 'paper_3',
            'wps': 3.0,
            'scores': {'architecture_primitive': 3.0, 'alignment_posttrain': 3.0},
            'category': 'cs.CV'
        },
    ]

    initial_weights = {
        'architecture_primitive': 0.6,
        'alignment_posttrain': 0.4
    }

    calibrator = Calibrator(initial_alpha=0.5, initial_weights=initial_weights)
    params = calibrator.calibrate(gt_data, pred_data, 'cs.CV')

    print("Calibrated params:")
    print(json.dumps(params, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_calibrator()
