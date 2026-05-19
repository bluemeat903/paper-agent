"""
数据模型定义 - 多体系评分系统

支持SCORE/PD/MT/FINALIZE四种模式
严格输出格式：{"<filename>.pdf": {"score": int, "detail": {...}}}
"""
from typing import Optional, Literal, Dict, List
from pydantic import BaseModel, Field
from datetime import datetime


# ========== 输入模型 ==========

class PaperSignals(BaseModel):
    """论文信号/特征标记（用于先验判断）"""
    is_architecture_level: bool = False
    is_reward_model_free_alignment: bool = False
    has_visual_chain_of_thought: bool = False
    is_training_free_coupled_sampling: bool = False
    has_fairness_benchmark_mitigation: bool = False
    has_real_deploy_or_user_study: bool = False
    reports_budget_latency: bool = False


class PaperSections(BaseModel):
    """PDF提取的文本子集"""
    intro: Optional[str] = None
    method: Optional[str] = None
    experiments: Optional[str] = None
    theory: Optional[str] = None


class PaperIn(BaseModel):
    """单篇论文输入"""
    filename: str  # e.g., "2510.12345v1.pdf"
    id: str  # e.g., "2510.12345v1"
    title: Optional[str] = None
    abstract: Optional[str] = None
    sections: Optional[PaperSections] = None
    signals: Optional[PaperSignals] = None


class ScoringInput(BaseModel):
    """评分请求输入（支持四种模式）"""
    mode: Literal["SCORE", "PD", "MT", "FINALIZE"]
    category: Optional[str] = None  # cs.CV, cs.CL, cs.SE, math.PR, quant-ph
    papers: List[PaperIn] = Field(default_factory=list)

    # PD模式用
    pair: Optional[List[str]] = None  # [id_A, id_B]

    # MT模式用
    group: Optional[List[str]] = None  # [id_1, id_2, id_3, id_4]

    # FINALIZE模式用
    topk: Optional[int] = 5


# ========== 输出模型 ==========

class SystemScores(BaseModel):
    """三套体系分数"""
    A_total: int = Field(ge=0, le=100, description="架构/范式导向")
    B_total: int = Field(ge=0, le=100, description="方法/证据导向")
    C_total: int = Field(ge=0, le=100, description="产品/落地导向")
    consensus_raw: int = Field(ge=0, le=100, description="共识原始分")
    calibrated: int = Field(ge=0, le=100, description="校准后分数")


class ScoreDetail(BaseModel):
    """单篇详细评分（沿用baseline格式）"""
    total_score: int = Field(ge=0, le=100)
    innovation_score: int = Field(ge=0, le=30)
    technical_depth_score: int = Field(ge=0, le=25)
    practical_value_score: int = Field(ge=0, le=20)
    experiments_score: int = Field(ge=0, le=15)
    writing_score: int = Field(ge=0, le=10)

    summary: str = Field(max_length=120, description="≤120字摘要")
    strengths: List[str] = Field(max_items=5, description="优点列表")
    weaknesses: List[str] = Field(max_items=5, description="不足列表")
    recommendation: Literal["强烈推荐", "推荐", "中立", "保留", "拒绝"]
    confidence: Literal["low", "medium", "high"]

    systems: SystemScores


class PaperScoreBundle(BaseModel):
    """单篇评分输出（包含score和detail）"""
    score: int = Field(ge=0, le=100)
    detail: ScoreDetail


class ScoreOutput(BaseModel):
    """SCORE模式输出：{"<filename>.pdf": {...}}"""
    scores: Dict[str, PaperScoreBundle]

    class Config:
        # 允许按文件名作为动态键
        extra = "allow"


# ========== PD（对决）模式输出 ==========

class DuelResult(BaseModel):
    """两两对决结果"""
    winner_id: str
    loser_id: str
    advantage: Literal["tiny", "small", "medium", "large"]
    winner_score: int = Field(ge=0, le=100)
    loser_score: int = Field(ge=0, le=100)
    score_shift: int = Field(ge=-3, le=3, description="分数微调±(1-3)")


# ========== MT（小组赛）模式输出 ==========

class GroupResult(BaseModel):
    """小组赛结果"""
    ordered: List[str] = Field(description="按胜负排序的ID列表")
    scores: Dict[str, int] = Field(description="各ID的最终分数")
    promoted: List[str] = Field(max_items=2, description="晋级ID")


# ========== FINALIZE模式输出 ==========

class FinalizeOutput(BaseModel):
    """最终排名输出"""
    category: str
    topk: int
    ranked: List[str] = Field(description="Top-K论文ID")
    scores: Dict[str, int] = Field(description="各ID的最终校准分")


# ========== 数据库模型 ==========

class ScoreRunDB(BaseModel):
    """评分运行记录（用于持久化）"""
    id: Optional[int] = None
    mode: str  # SCORE/PD/MT/FINALIZE
    category: Optional[str] = None
    request_data: dict  # 原始请求JSON
    raw_scores: dict  # GLM原始返回
    consensus_scores: dict  # 共识分数
    calibrated_scores: dict  # 校准后分数
    consistency_flags: dict  # 一致性标记
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        from_attributes = True
