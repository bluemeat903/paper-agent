"""
填充最近的论文到daily_paper_cache（不过滤日期）
"""
import asyncio
import sys
import logging
from datetime import datetime
import arxiv

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 添加backend到路径
sys.path.insert(0, 'backend')

from db import async_session_maker
from models import DailyPaperCache, PaperScoreDB
from services.summarize import generate_chinese_summary
from services.simple_score import score_paper_simple
from schemas import Paper

async def fetch_recent_papers(categories, max_results=10):
    """直接从arXiv获取最近的论文（不过滤日期）"""
    logger.info(f"正在从arXiv获取最近的论文...")

    # 构建查询
    cat_query = " OR ".join([f"cat:{cat}" for cat in categories])

    # 创建搜索
    search = arxiv.Search(
        query=cat_query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending
    )

    # 获取结果
    client = arxiv.Client(
        page_size=100,
        delay_seconds=0.5,
        num_retries=3
    )

    papers = []
    for result in client.results(search):
        # Store datetime objects directly, not ISO strings
        paper_data = {
            'arxiv_id': result.get_short_id(),
            'title': result.title,
            'authors': [author.name for author in result.authors],
            'summary': result.summary,
            'primary_category': result.primary_category,
            'categories': result.categories,
            'pdf_url': result.pdf_url or f"https://arxiv.org/pdf/{result.get_short_id()}.pdf",
            'link': result.entry_id,
            'published_dt': result.published.replace(tzinfo=None),  # Store as naive datetime
            'updated_dt': result.updated.replace(tzinfo=None)
        }
        papers.append(paper_data)

    logger.info(f"获取到 {len(papers)} 篇论文")
    return papers


async def cache_papers_with_summaries(papers):
    """将论文缓存到数据库并生成中文摘要"""
    logger.info(f"开始缓存 {len(papers)} 篇论文...")

    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    cached_count = 0

    async with async_session_maker() as session:
        for i, paper in enumerate(papers, 1):
            try:
                logger.info(f"处理论文 {i}/{len(papers)}: {paper['arxiv_id']}")

                # 生成中文摘要
                try:
                    logger.info("  生成中文摘要...")
                    chinese_summary = await generate_chinese_summary(
                        title=paper['title'],
                        abstract=paper['summary']
                    )
                    logger.info("  ✓ 中文摘要生成完成")
                except Exception as e:
                    logger.warning(f"  ⚠ 生成中文摘要失败: {e}")
                    chinese_summary = None

                # 创建缓存记录
                cache_entry = DailyPaperCache(
                    arxiv_id=paper['arxiv_id'],
                    title=paper['title'],
                    authors=paper['authors'],
                    abstract=paper['summary'],
                    categories=paper['categories'],
                    primary_category=paper['primary_category'],
                    pdf_url=paper['pdf_url'],
                    published_date=paper['published_dt'],
                    fetch_date=today_str,
                    is_scored=False,
                    chinese_summary=chinese_summary
                )

                session.add(cache_entry)
                await session.commit()

                cached_count += 1
                logger.info(f"  ✓ 已缓存 ({cached_count}/{len(papers)})")

                # 短暂延迟避免API限流
                await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"  ✗ 缓存失败: {e}")
                logger.error(f"  Paper data: arxiv_id={paper.get('arxiv_id', 'N/A')}, authors type={type(paper.get('authors'))}, categories type={type(paper.get('categories'))}")
                import traceback
                logger.error(traceback.format_exc())
                await session.rollback()
                continue

    logger.info(f"✓ 缓存完成: {cached_count}/{len(papers)} 篇论文")
    return cached_count


async def score_papers_in_cache(max_papers=5):
    """对缓存中的论文进行评分"""
    logger.info(f"开始评分缓存的论文...")

    scored_count = 0
    async with async_session_maker() as session:
        # 查询未评分的论文
        from sqlalchemy import select
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.is_scored == False
        ).limit(max_papers)

        result = await session.execute(stmt)
        papers = result.scalars().all()

        logger.info(f"找到 {len(papers)} 篇未评分论文")

        for i, paper in enumerate(papers, 1):
            try:
                logger.info(f"评分论文 {i}/{len(papers)}: {paper.arxiv_id}")

                # 评分
                score_result = await score_paper_simple(
                    title=paper.title,
                    abstract=paper.abstract,
                    arxiv_id=paper.arxiv_id
                )

                # 保存评分
                db_score = PaperScoreDB(
                    arxiv_id=paper.arxiv_id,
                    scores={
                        "schema_version": "2.0",
                        "paper_id": paper.arxiv_id,
                        "scores": score_result["scores"],
                        "overall_comment": score_result["overall_assessment"],
                        "recommendation": score_result["recommendation"],
                        "highlights": ["自动评分"],
                        "risks": ["自动评分"],
                        "evidence_spans": ["Auto-scored"]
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
                logger.info(f"  ✓ 评分完成: {score_result['weighted_score']:.1f}/100")

                # 限流
                await asyncio.sleep(2)

            except Exception as e:
                logger.error(f"  ✗ 评分失败: {e}")
                await session.rollback()
                continue

    logger.info(f"✓ 评分完成: {scored_count}/{len(papers)} 篇论文")
    return scored_count


async def main():
    """主函数"""
    print("=" * 60)
    print("填充最近论文到daily_paper_cache")
    print("=" * 60)

    # 步骤1: 获取最近的论文
    print("\n步骤1: 从arXiv获取最近的论文...")
    papers = await fetch_recent_papers(
        categories=['cs.AI', 'cs.LG', 'cs.CL'],
        max_results=10
    )

    if not papers:
        print("⚠ 未获取到论文")
        return

    # 步骤2: 缓存论文并生成中文摘要
    print("\n步骤2: 缓存论文并生成中文摘要...")
    cached_count = await cache_papers_with_summaries(papers)

    # 步骤3: 评分
    if cached_count > 0:
        print("\n步骤3: 对论文进行评分...")
        scored_count = await score_papers_in_cache(max_papers=5)
    else:
        print("\n⚠ 没有缓存新论文，跳过评分")

    print("\n" + "=" * 60)
    print("完成！")
    print(f"缓存: {cached_count} 篇")
    if cached_count > 0:
        print(f"评分: {scored_count} 篇")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
