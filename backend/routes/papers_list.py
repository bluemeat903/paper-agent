"""
论文列表API - 带评分和中文摘要
"""
import logging
from typing import Optional, List
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_, or_
from pydantic import BaseModel, Field

from db import get_session
from models import DailyPaperCache, PaperScoreDB
from services.summarize import generate_chinese_summary
from services.daily_cache import cache_daily_papers, score_cached_papers

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers-list", tags=["Papers List"])


# ===== Pydantic 模型 =====

class ScoreDimension(BaseModel):
    """评分维度"""
    score: float = Field(..., ge=0, le=100)
    reason: str


class PaperWithScore(BaseModel):
    """带评分的论文"""
    arxiv_id: str
    title: str
    authors: List[str]
    abstract: str
    categories: List[str]
    primary_category: str
    pdf_url: str
    published_date: str

    # 评分信息
    is_scored: bool
    weighted_score: Optional[float] = None
    scores: Optional[dict] = None  # 各维度分数
    recommendation: Optional[str] = None
    highlights: Optional[List[str]] = None
    risks: Optional[List[str]] = None
    evidence_spans: Optional[List[str]] = None

    # 中文摘要
    chinese_summary: Optional[str] = None

    # 元数据
    cached_at: str


class PapersListResponse(BaseModel):
    """论文列表响应"""
    total: int
    papers: List[PaperWithScore]


# ===== API 端点 =====

@router.get("", response_model=PapersListResponse)
async def get_papers_list(
    limit: int = Query(20, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    category: Optional[str] = Query(None, description="类别筛选"),
    days: int = Query(7, ge=1, le=30, description="最近N天"),
    scored_only: bool = Query(False, description="仅显示已评分"),
    session: AsyncSession = Depends(get_session)
):
    """
    获取论文列表（带评分和中文摘要）

    Args:
        limit: 每页数量
        offset: 偏移量
        category: 类别筛选
        days: 最近N天
        scored_only: 是否仅显示已评分

    Returns:
        论文列表，包含评分和中文摘要
    """
    try:
        time_threshold = datetime.utcnow() - timedelta(days=days)

        # 构建查询
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.cached_at >= time_threshold
        )

        if scored_only:
            stmt = stmt.where(DailyPaperCache.is_scored == True)

        if category:
            # 类别过滤需要在Python端处理（JSON字段）
            pass

        # 排序和分页
        stmt = stmt.order_by(desc(DailyPaperCache.published_date)).limit(limit).offset(offset)

        result = await session.execute(stmt)
        papers_cache = result.scalars().all()

        # 类别过滤
        if category:
            papers_cache = [p for p in papers_cache if category in p.categories]

        # 构建响应
        papers_list = []
        for paper in papers_cache:
            # 获取评分信息
            weighted_score = None
            scores = None
            recommendation = None
            highlights = None
            risks = None
            evidence_spans = None

            if paper.is_scored and paper.score_id:
                score_stmt = select(PaperScoreDB).where(
                    PaperScoreDB.id == paper.score_id
                )
                score_result = await session.execute(score_stmt)
                score_db = score_result.scalar_one_or_none()

                if score_db:
                    weighted_score = score_db.weighted_total
                    scores = score_db.scores.get("scores", {})
                    recommendation = score_db.scores.get("recommendation")
                    highlights = score_db.scores.get("highlights", [])
                    risks = score_db.scores.get("risks", [])
                    evidence_spans = score_db.scores.get("evidence_spans", [])

            papers_list.append(PaperWithScore(
                arxiv_id=paper.arxiv_id,
                title=paper.title,
                authors=paper.authors,
                abstract=paper.abstract[:300] + "..." if len(paper.abstract) > 300 else paper.abstract,
                categories=paper.categories,
                primary_category=paper.primary_category,
                pdf_url=paper.pdf_url,
                published_date=paper.published_date.isoformat(),
                is_scored=paper.is_scored,
                weighted_score=weighted_score,
                scores=scores,
                recommendation=recommendation,
                highlights=highlights,
                risks=risks,
                evidence_spans=evidence_spans,
                chinese_summary=paper.chinese_summary,
                cached_at=paper.cached_at.isoformat()
            ))

        # 获取总数
        count_stmt = select(DailyPaperCache).where(
            DailyPaperCache.cached_at >= time_threshold
        )
        if scored_only:
            count_stmt = count_stmt.where(DailyPaperCache.is_scored == True)

        count_result = await session.execute(count_stmt)
        all_papers = count_result.scalars().all()
        if category:
            all_papers = [p for p in all_papers if category in p.categories]
        total = len(all_papers)

        logger.info(f"Returning {len(papers_list)} papers (total: {total})")

        return PapersListResponse(
            total=total,
            papers=papers_list
        )

    except Exception as e:
        logger.error(f"Error fetching papers list: {e}")
        raise HTTPException(status_code=500, detail=f"获取论文列表失败: {str(e)}")


@router.post("/{arxiv_id}/generate-summary")
async def generate_paper_summary(
    arxiv_id: str,
    session: AsyncSession = Depends(get_session)
):
    """
    为指定论文生成中文摘要

    Args:
        arxiv_id: arXiv ID

    Returns:
        生成的中文摘要
    """
    try:
        # 查找论文
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.arxiv_id == arxiv_id
        )
        result = await session.execute(stmt)
        paper = result.scalar_one_or_none()

        if not paper:
            raise HTTPException(status_code=404, detail=f"Paper {arxiv_id} not found")

        # 如果已有中文摘要，返回
        if paper.chinese_summary:
            return {
                "arxiv_id": arxiv_id,
                "chinese_summary": paper.chinese_summary,
                "cached": True
            }

        # 生成中文摘要
        logger.info(f"Generating Chinese summary for {arxiv_id}")
        chinese_summary = await generate_chinese_summary(
            title=paper.title,
            abstract=paper.abstract
        )

        # 保存到数据库
        paper.chinese_summary = chinese_summary
        session.add(paper)
        await session.commit()

        logger.info(f"Chinese summary generated for {arxiv_id}")

        return {
            "arxiv_id": arxiv_id,
            "chinese_summary": chinese_summary,
            "cached": False
        }

    except Exception as e:
        logger.error(f"Error generating summary for {arxiv_id}: {e}")
        raise HTTPException(status_code=500, detail=f"生成中文摘要失败: {str(e)}")


@router.post("/cache-today")
async def cache_today_papers(
    background_tasks: BackgroundTasks,
    categories: Optional[List[str]] = Query(None, description="论文类别"),
    max_papers: int = Query(100, ge=1, le=200, description="最大论文数"),
    auto_score: bool = Query(True, description="是否自动评分"),
    session: AsyncSession = Depends(get_session)
):
    """
    触发今日论文的缓存（带中文摘要）

    Args:
        categories: 论文类别列表，如 ['cs.AI', 'cs.LG']
        max_papers: 最大缓存数量
        auto_score: 是否自动评分前几篇

    Returns:
        缓存任务状态
    """
    try:
        # 使用默认类别
        if not categories:
            categories = ['cs.AI', 'cs.LG', 'cs.CL', 'cs.CV']

        logger.info(f"Starting daily cache for categories: {categories}, max: {max_papers}")

        # 同步执行缓存（确保立即返回结果）
        cached_count = await cache_daily_papers(
            categories=categories,
            max_papers=max_papers
        )

        # 如果需要评分，在后台执行
        if auto_score and cached_count > 0:
            background_tasks.add_task(
                score_cached_papers,
                max_papers=min(10, cached_count),
                categories=categories
            )

        return {
            "status": "success",
            "cached_papers": cached_count,
            "message": f"成功缓存 {cached_count} 篇论文" + (f"，将自动评分前 {min(10, cached_count)} 篇" if auto_score else "")
        }

    except Exception as e:
        logger.error(f"Error caching today's papers: {e}")
        raise HTTPException(status_code=500, detail=f"缓存今日论文失败: {str(e)}")
