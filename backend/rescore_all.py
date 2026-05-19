#!/usr/bin/env python3
"""
重新评分所有缓存的论文（使用新的严格评分标准）
"""
import asyncio
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 添加backend到路径（从backend目录运行时不需要添加路径）
# sys.path.insert(0, 'backend')

from database.db import get_async_session
from database.models import DailyPaperCache
from services.simple_score import score_paper_simple
from sqlalchemy import select
from settings import get_settings

settings = get_settings()


async def rescore_all_papers(force_rescore: bool = True):
    """
    重新评分所有论文

    Args:
        force_rescore: 如果为True，重新评分所有论文（包括已评分的）
    """
    async for session in get_async_session():
        try:
            # 查询所有论文
            if force_rescore:
                query = select(DailyPaperCache).order_by(DailyPaperCache.published_date.desc())
                logger.info("📊 强制重新评分所有论文...")
            else:
                query = select(DailyPaperCache).where(
                    DailyPaperCache.is_scored == False
                ).order_by(DailyPaperCache.published_date.desc())
                logger.info("📊 评分未评分的论文...")

            result = await session.execute(query)
            papers = result.scalars().all()

            total_count = len(papers)
            logger.info(f"找到 {total_count} 篇论文需要评分")

            if total_count == 0:
                logger.info("✓ 没有需要评分的论文")
                return

            scored_count = 0
            failed_count = 0

            for i, paper in enumerate(papers, 1):
                try:
                    logger.info(f"\n{'='*60}")
                    logger.info(f"[{i}/{total_count}] 正在评分: {paper.title[:50]}...")
                    logger.info(f"{'='*60}")

                    # 使用新的严格评分标准进行评分
                    score_result = await score_paper_simple(
                        title=paper.title,
                        abstract=paper.abstract,
                        arxiv_id=paper.arxiv_id,
                        weights=settings.default_weights
                    )

                    # 更新论文缓存
                    paper.is_scored = True
                    paper.weighted_score = score_result['weighted_score']
                    paper.recommendation = score_result['recommendation']
                    paper.scores = score_result['scores']
                    paper.highlights = score_result.get('highlights', [])
                    paper.risks = score_result.get('risks', [])
                    paper.evidence_spans = score_result.get('evidence_spans', [])
                    paper.overall_assessment = score_result.get('overall_assessment', '')

                    await session.commit()

                    scored_count += 1

                    logger.info(f"✓ 评分完成: {score_result['weighted_score']:.1f}/100 - {score_result['recommendation']}")

                    # 显示各维度分数
                    logger.info("  维度分数:")
                    for dim, data in score_result['scores'].items():
                        logger.info(f"    - {dim}: {data['score']}/100")

                    # 每5篇论文显示一次进度
                    if i % 5 == 0:
                        logger.info(f"\n📈 进度: {i}/{total_count} ({i*100//total_count}%) - 成功: {scored_count}, 失败: {failed_count}")

                    # 延迟避免API限流
                    if i < total_count:
                        await asyncio.sleep(2.0)

                except Exception as e:
                    failed_count += 1
                    logger.error(f"✗ 评分失败: {paper.arxiv_id} - {e}")
                    await session.rollback()
                    continue

            logger.info(f"\n{'='*60}")
            logger.info(f"✓ 评分完成！")
            logger.info(f"  总计: {total_count} 篇")
            logger.info(f"  成功: {scored_count} 篇")
            logger.info(f"  失败: {failed_count} 篇")
            logger.info(f"{'='*60}")

        except Exception as e:
            logger.error(f"评分过程出错: {e}")
            raise
        finally:
            break


async def main():
    """主函数"""
    print("\n" + "="*60)
    print("🎯 开始重新评分所有论文（使用新的严格评分标准）")
    print("="*60 + "\n")

    # 强制重新评分所有论文
    await rescore_all_papers(force_rescore=True)

    print("\n" + "="*60)
    print("✓ 所有任务完成！")
    print("="*60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
