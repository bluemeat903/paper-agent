"""
Calibrator模块 - 类别校准与单调重标定

核心功能：
1. 根据类别先验对consensus_raw进行单调重标定
2. 支持可配置的区间、加成/惩罚
3. 严格保持单调性（不逆序）
4. 检测跨轮一致性（同篇分数漂移>5分则标记）

类别先验区间（可通过config调整）：
- cs.CV: 顶级90-95（架构级），88-92（对齐），86-90（VCoT），84-88（训练免），78-85（公平）
- cs.CL: 78-86（预算/时延）
- cs.SE: 88-92（规模化），82-86（黑盒规格）
- math.PR: 88-92（统一框架），76-84（形状极限）
- quant-ph: 80-88（自适应控制），76-84（诊断指标）
"""
import logging
from typing import Dict, Optional, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class CategoryPrior:
    """类别先验配置"""
    name: str
    # 各层级的分数区间 [(min, max), ...]
    tier_ranges: list[Tuple[int, int]] = field(default_factory=list)
    # 软加成/惩罚权重
    architecture_boost: int = 2
    strong_evidence_boost: int = 1
    simulation_only_penalty: int = -2
    no_repro_penalty: int = -1
    real_deploy_boost: int = 2


# 默认类别先验配置
DEFAULT_CATEGORY_PRIORS: Dict[str, CategoryPrior] = {
    "cs.CV": CategoryPrior(
        name="cs.CV",
        tier_ranges=[
            (90, 95),  # 架构/范式级
            (88, 92),  # 奖励模型规避
            (86, 90),  # VCoT
            (84, 88),  # 训练免/采样耦合
            (78, 85),  # 公平/鲁棒
        ]
    ),
    "cs.CL": CategoryPrior(
        name="cs.CL",
        tier_ranges=[
            (78, 86),  # 预算/时延
        ]
    ),
    "cs.SE": CategoryPrior(
        name="cs.SE",
        tier_ranges=[
            (88, 92),  # 规模化真实影响
            (82, 86),  # 黑盒规格
        ]
    ),
    "math.PR": CategoryPrior(
        name="math.PR",
        tier_ranges=[
            (88, 92),  # 统一框架
            (76, 84),  # 形状极限
        ]
    ),
    "quant-ph": CategoryPrior(
        name="quant-ph",
        tier_ranges=[
            (80, 88),  # 自适应控制
            (76, 84),  # 诊断指标
        ]
    )
}


class Calibrator:
    """
    校准器 - 执行单调重标定

    核心方法：calibrate(consensus_raw, category, signals) -> calibrated
    """

    def __init__(self, config: Optional[Dict[str, CategoryPrior]] = None):
        """
        初始化校准器

        Args:
            config: 自定义类别先验配置（可选）
        """
        self.config = config or DEFAULT_CATEGORY_PRIORS
        self.history: Dict[str, list] = {}  # 用于一致性检查 {paper_id: [scores]}

    def calibrate(
        self,
        consensus_raw: int,
        category: str,
        signals: Optional[Dict[str, bool]] = None,
        paper_id: Optional[str] = None
    ) -> Tuple[int, str]:
        """
        单调重标定

        策略：
        1. 根据consensus_raw和category查找对应区间
        2. 应用信号加成/惩罚（保持单调）
        3. 返回calibrated分数和confidence

        Args:
            consensus_raw: 共识原始分（0-100）
            category: 类别（cs.CV等）
            signals: 论文信号字典（可选）
            paper_id: 论文ID（用于一致性检查）

        Returns:
            (calibrated分数, confidence等级)
        """
        if category not in self.config:
            logger.warning(f"Unknown category {category}, using raw score")
            return consensus_raw, "low"

        prior = self.config[category]
        calibrated = consensus_raw  # 初始值

        # 应用信号加成/惩罚
        adjustment = 0
        if signals:
            if signals.get("is_architecture_level"):
                adjustment += prior.architecture_boost
            if signals.get("has_real_deploy_or_user_study"):
                adjustment += prior.real_deploy_boost
            if signals.get("reports_budget_latency"):
                adjustment += prior.strong_evidence_boost
            # 惩罚项
            if not signals.get("has_real_deploy_or_user_study"):
                # 仅模拟（无真实部署）
                adjustment += prior.simulation_only_penalty

        # 应用调整（保持在0-100范围）
        calibrated = max(0, min(100, consensus_raw + adjustment))

        # 区间映射（分段线性）
        calibrated = self._map_to_tier_range(
            calibrated, prior.tier_ranges, consensus_raw
        )

        # 一致性检查
        confidence = self._check_consistency(paper_id, calibrated)

        logger.info(
            f"Calibrated {paper_id or 'unknown'}: "
            f"raw={consensus_raw} -> calibrated={calibrated} "
            f"(category={category}, adj={adjustment}, conf={confidence})"
        )

        return calibrated, confidence

    def _map_to_tier_range(
        self,
        score: int,
        tier_ranges: list[Tuple[int, int]],
        original: int
    ) -> int:
        """
        分段线性映射到层级区间

        如果score落在某个层级的期望范围内，微调到该层级区间

        Args:
            score: 当前分数
            tier_ranges: 层级区间列表
            original: 原始共识分

        Returns:
            映射后的分数
        """
        # 简化版：如果score在某个区间附近（±5分），则拉到该区间
        for tier_min, tier_max in tier_ranges:
            tier_center = (tier_min + tier_max) // 2
            if abs(score - tier_center) <= 5:
                # 在该层级附近，拉到区间内
                return max(tier_min, min(tier_max, score))

        # 否则保持原分数（单调）
        return score

    def _check_consistency(
        self,
        paper_id: Optional[str],
        new_score: int
    ) -> str:
        """
        一致性检查 - 检测同篇跨轮分数漂移

        如果同篇论文在不同轮次评分差异>5分，标记为low confidence

        Args:
            paper_id: 论文ID
            new_score: 新评分

        Returns:
            confidence等级（low/medium/high）
        """
        if not paper_id:
            return "medium"

        if paper_id not in self.history:
            self.history[paper_id] = []

        self.history[paper_id].append(new_score)

        # 计算历史分数的标准差
        if len(self.history[paper_id]) > 1:
            scores = self.history[paper_id]
            score_range = max(scores) - min(scores)

            if score_range > 5:
                logger.warning(
                    f"Consistency issue for {paper_id}: "
                    f"score range={score_range} across {len(scores)} runs"
                )
                return "low"
            elif score_range > 2:
                return "medium"

        return "high"

    def get_config(self) -> Dict[str, dict]:
        """
        导出当前配置（用于API）

        Returns:
            配置字典
        """
        return {
            cat: {
                "tier_ranges": prior.tier_ranges,
                "architecture_boost": prior.architecture_boost,
                "strong_evidence_boost": prior.strong_evidence_boost,
                "simulation_only_penalty": prior.simulation_only_penalty,
                "no_repro_penalty": prior.no_repro_penalty,
                "real_deploy_boost": prior.real_deploy_boost
            }
            for cat, prior in self.config.items()
        }

    def update_config(self, updates: Dict[str, dict]) -> None:
        """
        更新配置（热修复）

        Args:
            updates: 更新字典，格式同get_config()
        """
        for cat, params in updates.items():
            if cat in self.config:
                prior = self.config[cat]
                for key, value in params.items():
                    if hasattr(prior, key):
                        setattr(prior, key, value)
                logger.info(f"Updated calibrator config for {cat}: {params}")
            else:
                logger.warning(f"Unknown category in config update: {cat}")


# 全局单例
_calibrator: Optional[Calibrator] = None


def get_calibrator() -> Calibrator:
    """获取全局校准器实例"""
    global _calibrator
    if _calibrator is None:
        _calibrator = Calibrator()
    return _calibrator
