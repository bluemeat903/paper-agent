"""
Pydantic schemas for API requests and responses (v3.0 - 100-point scale)
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class Paper(BaseModel):
    """Paper information from arXiv or user upload"""
    arxiv_id: str  # Also used as upload_id for user uploads
    title: str
    authors: list[str]
    summary: str
    primary_category: str
    categories: list[str]
    pdf_url: str
    link: str
    published: datetime
    updated: datetime


class DimensionScore(BaseModel):
    """Score for a single dimension (100-point scale)"""
    score: int = Field(ge=0, le=100, description="分数 0-100")
    reason: str = Field(min_length=5, description="评分理由（中文）")


class ScoreDetail(BaseModel):
    """Detailed scoring structure (v2.0 - 100-point scale)"""
    schema_version: str = "2.0"
    paper_id: str
    scores: dict[str, DimensionScore]  # novelty, technical_depth, etc.
    highlights: list[str] = Field(min_length=1, description="论文亮点（中文）")
    risks: list[str] = Field(min_length=1, description="潜在风险（中文）")
    overall_comment: str = Field(min_length=10, description="总体评价（中文）")
    recommendation: str = Field(pattern="^(accept|weak-accept|borderline|reject)$")
    evidence_spans: list[str] = Field(min_length=1, description="证据引用（英文）")
    confidence: Optional[int] = Field(ge=0, le=100, default=None, description="信心程度 0-100")
    migrated_from_5_scale: Optional[bool] = Field(default=False, description="是否从5分制转换")


class PaperScore(BaseModel):
    """Paper score response (v3.0 - 100-point scale)"""
    id: Optional[int] = None
    arxiv_id: str  # Or upload_id
    scores: dict  # Full structured scores (v2.0 format)
    weights: dict[str, float]
    weighted_total: float = Field(ge=0, le=100, description="加权总分 0-100")
    created_at: datetime


class ScoreRequest(BaseModel):
    """Request to score a paper"""
    paper_id: str = Field(description="arXiv ID 或上传文件 ID")
    title: Optional[str] = Field(default=None, description="论文标题（上传文件时使用）")
    abstract: Optional[str] = Field(default=None, description="论文摘要（上传文件时使用）")
    weights: Optional[dict[str, float]] = None

    @field_validator('weights')
    @classmethod
    def validate_weights(cls, v: Optional[dict[str, float]]) -> Optional[dict[str, float]]:
        if v is not None:
            total = sum(v.values())
            if not (0.99 <= total <= 1.01):  # Allow small floating point errors
                raise ValueError(f"Weights must sum to 1.0, got {total}")
            required_keys = {"novelty", "technical_depth", "empirical_rigor", "clarity", "relevance"}
            if set(v.keys()) != required_keys:
                raise ValueError(f"Weights must contain exactly these keys: {required_keys}")
        return v


class UploadResponse(BaseModel):
    """Response after file upload and parsing"""
    success: bool
    upload_id: str
    title: str
    abstract: str
    word_count: int
    error: Optional[str] = None


class TrendDataPoint(BaseModel):
    """Single data point for trend chart (100-point scale)"""
    date: str
    average_score: float = Field(ge=0, le=100)
    count: int


class TrendResponse(BaseModel):
    """Trend data response (100-point scale)"""
    category: Optional[str]
    period_days: int
    data: list[TrendDataPoint]


class SummarizeRequest(BaseModel):
    """Request to generate Chinese summary"""
    title: str
    abstract: str


class SummarizeResponse(BaseModel):
    """Chinese summary response"""
    summary_zh: str
