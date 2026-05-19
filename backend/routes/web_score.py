"""
网站专用评分API路由
使用简单评分模块，不涉及复杂的leaderboard_scoring_hanszhao系统
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from db import get_session
from models import DailyPaperCache, PaperScoreDB
from services.simple_score import score_paper_simple
from services.daily_cache import get_cache_stats

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/web/score", tags=["Web Scoring"])


# ===== Pydantic 模型 =====

class SimpleScoreRequest(BaseModel):
    """简单评分请求"""
    title: str = Field(..., description="论文标题")
    abstract: str = Field(..., description="论文摘要")
    arxiv_id: Optional[str] = Field(None, description="arXiv ID（可选）")


class SimpleScoreResponse(BaseModel):
    """简单评分响应"""
    arxiv_id: str
    weighted_score: float = Field(..., ge=0, le=100, description="加权总分 0-100")
    scores: dict = Field(..., description="各维度详细分数")
    overall_assessment: str = Field(..., description="总体评价")
    recommendation: str = Field(..., description="推荐决策")
    scored_at: str = Field(..., description="评分时间")


class CachedPaper(BaseModel):
    """缓存的论文"""
    arxiv_id: str
    title: str
    abstract: str
    categories: list[str]
    primary_category: str
    published_date: str
    is_scored: bool
    weighted_score: Optional[float] = None


class CacheStatsResponse(BaseModel):
    """缓存统计响应"""
    last_cache_run: Optional[str]
    last_cache_count: int
    last_score_run: Optional[str]
    last_score_count: int
    total_cached_papers: int
    total_scored_papers: int


# ===== API 端点 =====

@router.post("/simple", response_model=SimpleScoreResponse)
async def score_paper_endpoint(
    request: SimpleScoreRequest,
    session: AsyncSession = Depends(get_session)
):
    """
    网站用简单评分接口

    对单篇论文进行快速评分，返回简化的结果。

    **不涉及leaderboard_scoring_hanszhao的复杂逻辑**

    Args:
        request: 包含title和abstract的评分请求

    Returns:
        SimpleScoreResponse: 评分结果
    """
    try:
        # 如果提供了arxiv_id，先检查是否已评分
        if request.arxiv_id:
            stmt = select(PaperScoreDB).where(
                PaperScoreDB.arxiv_id == request.arxiv_id
            ).order_by(desc(PaperScoreDB.created_at)).limit(1)

            result = await session.execute(stmt)
            existing_score = result.scalar_one_or_none()

            # 如果1小时内已评分，返回缓存
            if existing_score:
                time_diff = (datetime.utcnow() - existing_score.created_at).total_seconds()
                if time_diff < 3600:
                    logger.info(f"Returning cached score for {request.arxiv_id}")

                    # 提取简化的评分数据
                    scores_data = existing_score.scores.get("scores", {})

                    return SimpleScoreResponse(
                        arxiv_id=request.arxiv_id,
                        weighted_score=existing_score.weighted_total,
                        scores=scores_data,
                        overall_assessment=existing_score.scores.get("overall_comment", ""),
                        recommendation=existing_score.scores.get("recommendation", "borderline"),
                        scored_at=existing_score.created_at.isoformat()
                    )

        # 执行新的评分
        logger.info(f"Scoring paper: {request.title[:50]}...")

        result = await score_paper_simple(
            title=request.title,
            abstract=request.abstract,
            arxiv_id=request.arxiv_id or ""
        )

        # 保存评分到数据库
        db_score = PaperScoreDB(
            arxiv_id=result["arxiv_id"] or f"web_{datetime.utcnow().timestamp()}",
            scores={
                "schema_version": "2.0",
                "paper_id": result["arxiv_id"],
                "scores": result["scores"],
                "overall_comment": result["overall_assessment"],
                "recommendation": result["recommendation"],
                "highlights": ["Web评分"],
                "risks": ["Web评分"],
                "evidence_spans": ["Web scored"]
            },
            weights=result["weights"],
            weighted_total=result["weighted_score"],
            created_at=datetime.utcnow()
        )

        session.add(db_score)
        await session.commit()

        logger.info(f"Scored paper: {result['weighted_score']:.1f}/100")

        return SimpleScoreResponse(
            arxiv_id=result["arxiv_id"],
            weighted_score=result["weighted_score"],
            scores=result["scores"],
            overall_assessment=result["overall_assessment"],
            recommendation=result["recommendation"],
            scored_at=result["scored_at"]
        )

    except Exception as e:
        logger.error(f"Error scoring paper: {e}")
        raise HTTPException(status_code=500, detail=f"评分失败: {str(e)}")


@router.get("/cached-papers", response_model=list[CachedPaper])
async def get_cached_papers(
    days: int = Query(7, ge=1, le=30, description="查询最近N天的缓存"),
    category: Optional[str] = Query(None, description="类别筛选"),
    scored_only: bool = Query(False, description="仅返回已评分的论文"),
    limit: int = Query(50, ge=1, le=200, description="最大返回数量"),
    session: AsyncSession = Depends(get_session)
):
    """
    获取缓存的论文列表

    Args:
        days: 查询最近N天
        category: 类别筛选（如 'cs.AI'）
        scored_only: 是否仅返回已评分论文
        limit: 最大返回数量

    Returns:
        缓存的论文列表
    """
    try:
        time_threshold = datetime.utcnow() - timedelta(days=days)

        # 构建查询
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.cached_at >= time_threshold
        )

        if scored_only:
            stmt = stmt.where(DailyPaperCache.is_scored == True)

        stmt = stmt.order_by(desc(DailyPaperCache.published_date)).limit(limit)

        result = await session.execute(stmt)
        papers = result.scalars().all()

        # 类别过滤
        if category:
            papers = [p for p in papers if category in p.categories]

        # 构建响应
        response = []
        for paper in papers:
            # 如果已评分，获取分数
            weighted_score = None
            if paper.is_scored and paper.score_id:
                score_stmt = select(PaperScoreDB).where(
                    PaperScoreDB.id == paper.score_id
                )
                score_result = await session.execute(score_stmt)
                score = score_result.scalar_one_or_none()
                if score:
                    weighted_score = score.weighted_total

            response.append(CachedPaper(
                arxiv_id=paper.arxiv_id,
                title=paper.title,
                abstract=paper.abstract,
                categories=paper.categories,
                primary_category=paper.primary_category,
                published_date=paper.published_date.isoformat(),
                is_scored=paper.is_scored,
                weighted_score=weighted_score
            ))

        logger.info(f"Returning {len(response)} cached papers")
        return response

    except Exception as e:
        logger.error(f"Error fetching cached papers: {e}")
        raise HTTPException(status_code=500, detail=f"获取缓存论文失败: {str(e)}")


@router.get("/stats", response_model=CacheStatsResponse)
async def get_cache_statistics(
    session: AsyncSession = Depends(get_session)
):
    """
    获取缓存和评分统计信息

    Returns:
        统计信息
    """
    try:
        # 获取运行统计
        stats = get_cache_stats()

        # 查询数据库统计
        total_cached_stmt = select(DailyPaperCache)
        result = await session.execute(total_cached_stmt)
        total_cached = len(result.scalars().all())

        scored_stmt = select(DailyPaperCache).where(
            DailyPaperCache.is_scored == True
        )
        result = await session.execute(scored_stmt)
        total_scored = len(result.scalars().all())

        return CacheStatsResponse(
            last_cache_run=stats["last_cache_run"],
            last_cache_count=stats["last_cache_count"],
            last_score_run=stats["last_score_run"],
            last_score_count=stats["last_score_count"],
            total_cached_papers=total_cached,
            total_scored_papers=total_scored
        )

    except Exception as e:
        logger.error(f"Error fetching stats: {e}")
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")


@router.get("/top-scored", response_model=list[CachedPaper])
async def get_top_scored_papers(
    days: int = Query(7, ge=1, le=30, description="最近N天"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    session: AsyncSession = Depends(get_session)
):
    """
    获取最近N天评分最高的论文

    Args:
        days: 最近N天
        limit: 返回数量

    Returns:
        评分最高的论文列表
    """
    try:
        time_threshold = datetime.utcnow() - timedelta(days=days)

        # 查询已评分的论文
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.is_scored == True,
            DailyPaperCache.cached_at >= time_threshold
        ).limit(limit * 2)  # 多查一些以便排序

        result = await session.execute(stmt)
        papers = result.scalars().all()

        # 获取评分并排序
        papers_with_scores = []
        for paper in papers:
            if paper.score_id:
                score_stmt = select(PaperScoreDB).where(
                    PaperScoreDB.id == paper.score_id
                )
                score_result = await session.execute(score_stmt)
                score = score_result.scalar_one_or_none()

                if score:
                    papers_with_scores.append((paper, score.weighted_total))

        # 按分数排序
        papers_with_scores.sort(key=lambda x: x[1], reverse=True)
        papers_with_scores = papers_with_scores[:limit]

        # 构建响应
        response = []
        for paper, weighted_score in papers_with_scores:
            response.append(CachedPaper(
                arxiv_id=paper.arxiv_id,
                title=paper.title,
                abstract=paper.abstract,
                categories=paper.categories,
                primary_category=paper.primary_category,
                published_date=paper.published_date.isoformat(),
                is_scored=True,
                weighted_score=weighted_score
            ))

        logger.info(f"Returning {len(response)} top scored papers")
        return response

    except Exception as e:
        logger.error(f"Error fetching top scored papers: {e}")
        raise HTTPException(status_code=500, detail=f"获取高分论文失败: {str(e)}")
