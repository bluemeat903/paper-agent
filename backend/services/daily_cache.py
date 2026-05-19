"""
每日论文缓存和自动评分服务
"""
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Optional, List

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from db import async_session_maker
from models import DailyPaperCache, PaperScoreDB
from schemas import Paper
from services.arxiv_service import get_arxiv_service
from services.simple_score import score_paper_simple
from services.summarize import generate_chinese_summary
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# 全局统计
_last_cache_run: Optional[datetime] = None
_last_cache_count: int = 0
_last_score_run: Optional[datetime] = None
_last_score_count: int = 0


def get_cache_stats() -> dict:
    """获取缓存统计信息"""
    return {
        "last_cache_run": _last_cache_run.isoformat() if _last_cache_run else None,
        "last_cache_count": _last_cache_count,
        "last_score_run": _last_score_run.isoformat() if _last_score_run else None,
        "last_score_count": _last_score_count
    }


async def cache_daily_papers(
    categories: Optional[List[str]] = None,
    max_papers: int = 100
) -> int:
    """
    获取并缓存今日论文到数据库

    Args:
        categories: 类别列表，如 ['cs.AI', 'cs.LG']
        max_papers: 最大论文数量

    Returns:
        缓存的论文数量
    """
    global _last_cache_run, _last_cache_count

    _last_cache_run = datetime.utcnow()
    today_str = datetime.utcnow().strftime("%Y-%m-%d")

    logger.info(f"Starting daily paper caching for {today_str}")

    try:
        # 获取最近论文（不只是今天，而是最近更新的论文）
        arxiv_service = get_arxiv_service()
        papers = await arxiv_service.fetch_recent_papers(
            categories=categories,
            max_results=max_papers
        )

        logger.info(f"Fetched {len(papers)} recent papers from arXiv")

        cached_count = 0
        async with async_session_maker() as session:
            for paper in papers:
                try:
                    # 检查是否已存在
                    stmt = select(DailyPaperCache).where(
                        DailyPaperCache.arxiv_id == paper.arxiv_id
                    )
                    result = await session.execute(stmt)
                    existing = result.scalar_one_or_none()

                    if existing:
                        logger.debug(f"Paper {paper.arxiv_id} already cached")
                        continue

                    # 生成中文摘要
                    try:
                        chinese_summary = await generate_chinese_summary(
                            title=paper.title,
                            abstract=paper.summary
                        )
                        logger.debug(f"Generated Chinese summary for {paper.arxiv_id}")
                    except Exception as e:
                        logger.warning(f"Failed to generate Chinese summary for {paper.arxiv_id}: {e}")
                        chinese_summary = None

                    # 创建缓存记录
                    cache_entry = DailyPaperCache(
                        arxiv_id=paper.arxiv_id,
                        title=paper.title,
                        authors=paper.authors,
                        abstract=paper.summary,
                        categories=paper.categories,
                        primary_category=paper.primary_category,
                        pdf_url=paper.pdf_url,
                        published_date=paper.published,
                        fetch_date=today_str,
                        is_scored=False,
                        chinese_summary=chinese_summary
                    )

                    session.add(cache_entry)
                    cached_count += 1

                    logger.debug(f"Cached paper: {paper.arxiv_id}")

                except Exception as e:
                    logger.error(f"Error caching paper {paper.arxiv_id}: {e}")
                    continue

            await session.commit()

        _last_cache_count = cached_count
        logger.info(f"Daily caching completed: {cached_count} new papers cached")
        return cached_count

    except Exception as e:
        logger.error(f"Error in cache_daily_papers: {e}")
        _last_cache_count = 0
        return 0


async def score_cached_papers(
    max_papers: int = 20,
    categories: Optional[List[str]] = None
) -> int:
    """
    对缓存中未评分的论文进行评分

    Args:
        max_papers: 最大评分数量
        categories: 类别过滤

    Returns:
        评分的论文数量
    """
    global _last_score_run, _last_score_count

    _last_score_run = datetime.utcnow()

    logger.info(f"Starting to score cached papers (max: {max_papers})")

    try:
        scored_count = 0
        async with async_session_maker() as session:
            # 查询未评分的论文
            stmt = select(DailyPaperCache).where(
                DailyPaperCache.is_scored == False
            ).limit(max_papers * 2)  # 多查一些以便过滤

            # 如果指定了类别，添加过滤
            if categories:
                # 这里需要用JSON查询，简化处理：先查询所有，再在内存中过滤
                pass

            result = await session.execute(stmt)
            papers = result.scalars().all()

            # 类别过滤（如果指定）
            if categories:
                papers = [
                    p for p in papers
                    if any(cat in p.categories for cat in categories)
                ]

            papers = papers[:max_papers]
            logger.info(f"Found {len(papers)} unscored papers")

            for paper in papers:
                if scored_count >= max_papers:
                    break

                try:
                    logger.info(f"Scoring paper: {paper.arxiv_id}")

                    # 使用简单评分模块
                    score_result = await score_paper_simple(
                        title=paper.title,
                        abstract=paper.abstract,
                        arxiv_id=paper.arxiv_id
                    )

                    # 保存评分到PaperScoreDB
                    db_score = PaperScoreDB(
                        arxiv_id=paper.arxiv_id,
                        scores={
                            "schema_version": "2.0",
                            "paper_id": paper.arxiv_id,
                            "scores": score_result["scores"],
                            "overall_comment": score_result["overall_assessment"],
                            "recommendation": score_result["recommendation"],
                            "highlights": score_result.get("highlights", []),
                            "risks": score_result.get("risks", []),
                            "evidence_spans": score_result.get("evidence_spans", [])
                        },
                        weights=score_result["weights"],
                        weighted_total=score_result["weighted_score"],
                        created_at=datetime.utcnow()
                    )

                    session.add(db_score)
                    await session.flush()

                    # 更新缓存记录
                    paper.is_scored = True
                    paper.score_id = db_score.id
                    paper.scored_at = datetime.utcnow()

                    await session.commit()

                    scored_count += 1
                    logger.info(
                        f"Successfully scored {paper.arxiv_id}: "
                        f"{score_result['weighted_score']:.1f}/100"
                    )

                    # 限流
                    await asyncio.sleep(2)

                except Exception as e:
                    logger.error(f"Error scoring paper {paper.arxiv_id}: {e}")
                    await session.rollback()
                    continue

        _last_score_count = scored_count
        logger.info(f"Scoring completed: {scored_count} papers scored")
        return scored_count

    except Exception as e:
        logger.error(f"Error in score_cached_papers: {e}")
        _last_score_count = 0
        return 0


async def daily_cache_and_score_job(
    categories: Optional[List[str]] = None,
    max_papers_to_fetch: int = 100,
    max_papers_to_score: int = 20
):
    """
    每日缓存和评分任务

    Args:
        categories: 类别列表
        max_papers_to_fetch: 最大获取数量
        max_papers_to_score: 最大评分数量
    """
    logger.info("=" * 60)
    logger.info("Daily cache and score job started")
    logger.info("=" * 60)

    # 第一步：缓存论文
    cached = await cache_daily_papers(
        categories=categories,
        max_papers=max_papers_to_fetch
    )

    logger.info(f"Cached {cached} papers")

    # 等待一下
    await asyncio.sleep(5)

    # 第二步：评分论文
    scored = await score_cached_papers(
        max_papers=max_papers_to_score,
        categories=categories
    )

    logger.info(f"Scored {scored} papers")

    logger.info("=" * 60)
    logger.info("Daily cache and score job completed")
    logger.info("=" * 60)
