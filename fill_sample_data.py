"""
填充示例数据 - 使用recent papers而不是today papers
"""
import asyncio
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from db import async_session_maker
from models import DailyPaperCache
from services.arxiv_service import get_arxiv_service
from services.simple_score import score_paper_simple
from services.summarize import generate_chinese_summary
from sqlalchemy import select


async def main():
    """主函数"""
    print("=" * 60)
    print("填充示例数据 - 使用最近论文")
    print("=" * 60)

    # 1. 获取最近的论文
    print("\n[1/3] 获取最近论文...")
    arxiv_service = get_arxiv_service()

    papers = await arxiv_service.fetch_recent_papers(
        categories=['cs.AI', 'cs.LG', 'cs.CV'],
        max_results=10
    )

    print(f"✅ 获取了 {len(papers)} 篇最近论文")

    # 2. 缓存论文
    print("\n[2/3] 缓存论文...")
    cached_count = 0
    today_str = datetime.utcnow().strftime("%Y-%m-%d")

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
                    print(f"  跳过已存在: {paper.arxiv_id}")
                    continue

                # 生成中文摘要
                try:
                    chinese_summary = await generate_chinese_summary(
                        title=paper.title,
                        abstract=paper.summary
                    )
                except Exception as e:
                    print(f"  生成中文摘要失败: {e}")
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
                print(f"  ✓ 缓存: {paper.arxiv_id}")

            except Exception as e:
                print(f"  ✗ 错误: {paper.arxiv_id} - {e}")
                continue

        await session.commit()

    print(f"\n✅ 缓存完成：{cached_count} 篇论文")

    # 3. 评分论文
    print("\n[3/3] 对论文进行评分...")
    scored_count = 0

    async with async_session_maker() as session:
        # 查询未评分的论文
        stmt = select(DailyPaperCache).where(
            DailyPaperCache.is_scored == False
        ).limit(5)

        result = await session.execute(stmt)
        papers_to_score = result.scalars().all()

        print(f"找到 {len(papers_to_score)} 篇未评分论文")

        for paper in papers_to_score:
            try:
                print(f"  评分: {paper.arxiv_id}...")

                # 使用简单评分
                score_result = await score_paper_simple(
                    title=paper.title,
                    abstract=paper.abstract,
                    arxiv_id=paper.arxiv_id
                )

                # 保存评分到数据库
                from models import PaperScoreDB
                db_score = PaperScoreDB(
                    arxiv_id=score_result["arxiv_id"],
                    scores={
                        "schema_version": "2.0",
                        "paper_id": score_result["arxiv_id"],
                        "scores": score_result["scores"],
                        "overall_comment": score_result["overall_assessment"],
                        "recommendation": score_result["recommendation"],
                        "highlights": ["简单评分"],
                        "risks": ["简单评分"],
                        "evidence_spans": []
                    },
                    weights=score_result["weights"],
                    weighted_total=score_result["weighted_score"],
                    created_at=datetime.utcnow()
                )
                session.add(db_score)
                await session.commit()
                await session.refresh(db_score)

                # 更新缓存记录
                paper.is_scored = True
                paper.score_id = db_score.id
                paper.scored_at = datetime.utcnow()
                session.add(paper)
                await session.commit()

                scored_count += 1
                print(f"  ✓ 评分: {paper.arxiv_id} - {score_result['weighted_score']:.1f}/100")

            except Exception as e:
                print(f"  ✗ 评分失败: {paper.arxiv_id} - {e}")
                continue

    print(f"\n✅ 评分完成：{scored_count} 篇论文")

    print("\n" + "=" * 60)
    print("完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
