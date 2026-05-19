"""
多体系评分Agent

三套评分体系：
- System A: 架构/范式导向（重创新、技术深度）
- System B: 方法/证据导向（重实验、技术深度）
- System C: 产品/落地导向（重实用价值、实验）

五维度评分（权重）：
- 创新性 (innovation): 30分
- 技术深度 (technical_depth): 25分
- 实用价值 (practical_value): 20分
- 证据/实验 (experiments): 15分
- 可理解性 (writing): 10分

共识计算：
consensus_raw = 0.40*A_total + 0.35*B_total + 0.25*C_total
"""
import logging
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)


# 五维度权重（基准，100分制）
BASE_WEIGHTS = {
    "innovation": 30,
    "technical_depth": 25,
    "practical_value": 20,
    "experiments": 15,
    "writing": 10
}


class ScoringAgent:
    """
    评分Agent - 计算三体系分数与共识分
    """

    def __init__(self):
        """初始化Agent"""
        self.system_weights = {
            "A": 0.40,  # 架构/范式
            "B": 0.35,  # 方法/证据
            "C": 0.25   # 产品/落地
        }

    def calculate_systems(
        self,
        dimension_scores: Dict[str, int],
        signals: Optional[Dict[str, bool]] = None
    ) -> Dict[str, int]:
        """
        计算三体系分数

        Args:
            dimension_scores: 五维度分数 {dimension: score (0-100)}
                              需归一化到对应权重
            signals: 论文信号（可选）

        Returns:
            三体系分数 + consensus_raw
            {
                "A_total": int,
                "B_total": int,
                "C_total": int,
                "consensus_raw": int
            }
        """
        # 归一化维度分数到权重
        normalized = self._normalize_dimensions(dimension_scores)

        # System A: 架构/范式导向（重创新、技术深度）
        A_total = int(round(
            normalized["innovation"] * 0.45 +
            normalized["technical_depth"] * 0.35 +
            normalized["practical_value"] * 0.05 +
            normalized["experiments"] * 0.10 +
            normalized["writing"] * 0.05
        ))

        # System B: 方法/证据导向（重实验、技术深度）
        B_total = int(round(
            normalized["innovation"] * 0.25 +
            normalized["technical_depth"] * 0.35 +
            normalized["practical_value"] * 0.10 +
            normalized["experiments"] * 0.25 +
            normalized["writing"] * 0.05
        ))

        # System C: 产品/落地导向（重实用价值、实验）
        C_total = int(round(
            normalized["innovation"] * 0.15 +
            normalized["technical_depth"] * 0.20 +
            normalized["practical_value"] * 0.40 +
            normalized["experiments"] * 0.20 +
            normalized["writing"] * 0.05
        ))

        # 信号加成（可选）
        if signals:
            if signals.get("is_architecture_level"):
                A_total = min(100, A_total + 3)
            if signals.get("has_real_deploy_or_user_study"):
                C_total = min(100, C_total + 3)
            if signals.get("reports_budget_latency"):
                B_total = min(100, B_total + 2)

        # 共识原始分
        consensus_raw = int(round(
            A_total * self.system_weights["A"] +
            B_total * self.system_weights["B"] +
            C_total * self.system_weights["C"]
        ))

        # 确保在0-100范围
        A_total = max(0, min(100, A_total))
        B_total = max(0, min(100, B_total))
        C_total = max(0, min(100, C_total))
        consensus_raw = max(0, min(100, consensus_raw))

        return {
            "A_total": A_total,
            "B_total": B_total,
            "C_total": C_total,
            "consensus_raw": consensus_raw
        }

    def _normalize_dimensions(
        self,
        dimension_scores: Dict[str, int]
    ) -> Dict[str, float]:
        """
        将维度分数归一化到100分制

        输入的dimension_scores应该是按BASE_WEIGHTS权重给出的分数，
        例如：{"innovation": 25, "technical_depth": 20, ...}

        归一化到0-100：innovation 25/30 -> 83.3

        Args:
            dimension_scores: 原始维度分数

        Returns:
            归一化后的分数（0-100）
        """
        normalized = {}
        for dim, max_score in BASE_WEIGHTS.items():
            raw = dimension_scores.get(dim, 0)
            # 转换到0-100
            normalized[dim] = (raw / max_score) * 100 if max_score > 0 else 0

        return normalized

    def parse_glm_output(
        self,
        glm_response: Dict
    ) -> Tuple[Dict[str, int], Dict[str, int]]:
        """
        解析GLM返回的评分数据

        GLM返回格式（我们提供的Prompt）：
        {
          "innovation_score": 0-30,
          "technical_depth_score": 0-25,
          "practical_value_score": 0-20,
          "experiments_score": 0-15,
          "writing_score": 0-10
        }

        Args:
            glm_response: GLM返回的JSON

        Returns:
            (dimension_scores, raw_scores)
        """
        dimension_scores = {
            "innovation": glm_response.get("innovation_score", 0),
            "technical_depth": glm_response.get("technical_depth_score", 0),
            "practical_value": glm_response.get("practical_value_score", 0),
            "experiments": glm_response.get("experiments_score", 0),
            "writing": glm_response.get("writing_score", 0)
        }

        # 验证范围
        for dim, max_val in BASE_WEIGHTS.items():
            if dimension_scores[dim] < 0 or dimension_scores[dim] > max_val:
                logger.warning(
                    f"Invalid {dim} score: {dimension_scores[dim]} (expected 0-{max_val})"
                )
                dimension_scores[dim] = max(0, min(max_val, dimension_scores[dim]))

        return dimension_scores, dimension_scores


# 全局单例
_agent: Optional[ScoringAgent] = None


def get_scoring_agent() -> ScoringAgent:
    """获取全局评分Agent实例"""
    global _agent
    if _agent is None:
        _agent = ScoringAgent()
    return _agent
