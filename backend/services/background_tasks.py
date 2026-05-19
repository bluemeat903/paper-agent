"""
Background tasks for automatic paper scoring
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from db import async_session_maker
from models import PaperScoreDB
from services.arxiv_service import get_arxiv_service
from services.scoring_agent import score_paper
from settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Global state for monitoring
_last_run_at: Optional[datetime] = None
_last_scored_count: int = 0


def get_scheduler_stats() -> dict:
    """Get scheduler statistics for monitoring"""
    return {
        "last_run_at": _last_run_at.isoformat() if _last_run_at else None,
        "last_scored_count": _last_scored_count
    }


async def auto_score_recent_papers(
    max_papers: int = 20,
    categories: Optional[list[str]] = None
) -> int:
    """
    Automatically fetch and score recent papers

    Args:
        max_papers: Maximum number of papers to score in one run
        categories: Optional category whitelist (e.g., ['cs.AI', 'cs.LG'])

    Returns:
        Number of papers scored
    """
    global _last_run_at, _last_scored_count

    _last_run_at = datetime.utcnow()
    logger.info(f"Starting automatic paper scoring (max: {max_papers})")

    try:
        # Fetch recent papers
        arxiv_service = get_arxiv_service()
        papers = await arxiv_service.fetch_recent_papers(
            categories=categories,
            max_results=max_papers * 2  # Fetch more to filter already-scored
        )

        logger.info(f"Fetched {len(papers)} papers for auto-scoring")

        # Score papers that haven't been scored yet
        scored_count = 0
        async with async_session_maker() as session:
            for paper in papers:
                if scored_count >= max_papers:
                    break

                # Check if already scored
                stmt = select(PaperScoreDB).where(
                    PaperScoreDB.arxiv_id == paper.arxiv_id
                )
                result = await session.execute(stmt)
                existing = result.scalar_one_or_none()

                if existing:
                    logger.debug(f"Paper {paper.arxiv_id} already scored, skipping")
                    continue

                try:
                    # Score the paper
                    logger.info(f"Auto-scoring paper: {paper.arxiv_id}")
                    paper_score = await score_paper(paper, settings.default_weights)

                    # Save to database
                    db_score = PaperScoreDB(
                        arxiv_id=paper_score.arxiv_id,
                        scores=paper_score.scores,
                        weights=paper_score.weights,
                        weighted_total=paper_score.weighted_total,
                        created_at=paper_score.created_at
                    )
                    session.add(db_score)
                    await session.commit()

                    scored_count += 1
                    logger.info(
                        f"Successfully scored paper {paper.arxiv_id}: "
                        f"{paper_score.weighted_total:.2f}/5.0"
                    )

                    # Rate limiting
                    await asyncio.sleep(2)

                except Exception as e:
                    logger.error(f"Error scoring paper {paper.arxiv_id}: {e}")
                    await session.rollback()
                    continue

        _last_scored_count = scored_count
        logger.info(f"Auto-scoring completed: {scored_count} papers scored")
        return scored_count

    except Exception as e:
        logger.error(f"Error in auto_score_recent_papers: {e}")
        _last_scored_count = 0
        return 0


def setup_scheduler(app: FastAPI):
    """
    Setup and configure the background scheduler

    Args:
        app: FastAPI application instance

    Returns:
        Configured AsyncIOScheduler
    """
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    scheduler = AsyncIOScheduler()

    # 原有任务：每2小时自动评分
    scheduler.add_job(
        auto_score_recent_papers,
        'interval',
        hours=2,
        id='auto_score_papers',
        replace_existing=True,
        kwargs={'max_papers': 20, 'categories': ['cs.AI', 'cs.LG']}
    )

    # 新增：每天凌晨2点执行缓存和评分任务（延迟导入避免循环依赖）
    def schedule_daily_job():
        try:
            from services.daily_cache import daily_cache_and_score_job
            scheduler.add_job(
                daily_cache_and_score_job,
                'cron',
                hour=2,
                minute=0,
                id='daily_cache_and_score',
                replace_existing=True,
                kwargs={
                    'categories': ['cs.AI', 'cs.LG', 'cs.CL', 'cs.CV'],
                    'max_papers_to_fetch': 100,
                    'max_papers_to_score': 30
                }
            )
            logger.info("  - Daily cache & score: 02:00 daily")
        except Exception as e:
            logger.error(f"Failed to schedule daily job: {e}")

    # 延迟调度避免启动时阻塞
    scheduler.add_job(schedule_daily_job, 'date', run_date=datetime.now() + timedelta(seconds=5))

    logger.info("Background scheduler configured:")
    logger.info("  - Auto-scoring: every 2 hours")
    return scheduler
