#!/usr/bin/env python3
"""
测试脚本：验证缓存和评分系统
"""
import asyncio
import sys
import logging
from pathlib import Path

# 添加backend到路径
sys.path.insert(0, str(Path(__file__).parent / "backend"))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def test_simple_score():
    """测试简单评分模块"""
    from services.simple_score import score_paper_simple

    logger.info("=" * 60)
    logger.info("测试 1: 简单评分模块")
    logger.info("=" * 60)

    test_paper = {
        "title": "Attention Is All You Need",
        "abstract": "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks. We propose a new simple network architecture, the Transformer, based solely on attention mechanisms."
    }

    try:
        result = await score_paper_simple(
            title=test_paper["title"],
            abstract=test_paper["abstract"],
            arxiv_id="test_paper_001"
        )

        logger.info(f"✓ 评分成功！")
        logger.info(f"  加权总分: {result['weighted_score']:.1f}/100")
        logger.info(f"  总体评价: {result['overall_assessment'][:100]}...")
        logger.info(f"  推荐决策: {result['recommendation']}")

        # 显示各维度分数
        for dim, data in result['scores'].items():
            logger.info(f"  {dim}: {data['score']}/100")

        return True

    except Exception as e:
        logger.error(f"✗ 评分失败: {e}")
        return False


async def test_daily_cache():
    """测试每日缓存功能"""
    from services.daily_cache import cache_daily_papers

    logger.info("=" * 60)
    logger.info("测试 2: 每日论文缓存")
    logger.info("=" * 60)

    try:
        cached_count = await cache_daily_papers(
            categories=['cs.AI', 'cs.LG'],
            max_papers=10
        )

        logger.info(f"✓ 缓存成功！缓存了 {cached_count} 篇论文")
        return True

    except Exception as e:
        logger.error(f"✗ 缓存失败: {e}")
        return False


async def test_score_cached():
    """测试评分缓存论文"""
    from services.daily_cache import score_cached_papers

    logger.info("=" * 60)
    logger.info("测试 3: 评分缓存论文")
    logger.info("=" * 60)

    try:
        scored_count = await score_cached_papers(
            max_papers=3,
            categories=['cs.AI', 'cs.LG']
        )

        logger.info(f"✓ 评分成功！评分了 {scored_count} 篇论文")
        return True

    except Exception as e:
        logger.error(f"✗ 评分失败: {e}")
        return False


async def test_database():
    """测试数据库模型"""
    from db import init_db
    from models import DailyPaperCache, PaperScoreDB

    logger.info("=" * 60)
    logger.info("测试 4: 数据库初始化")
    logger.info("=" * 60)

    try:
        await init_db()
        logger.info("✓ 数据库初始化成功！")

        # 检查模型
        logger.info(f"  - DailyPaperCache 表已创建")
        logger.info(f"  - PaperScoreDB 表已创建")

        return True

    except Exception as e:
        logger.error(f"✗ 数据库初始化失败: {e}")
        return False


async def main():
    """运行所有测试"""
    logger.info("\n" + "=" * 60)
    logger.info("开始测试缓存和评分系统")
    logger.info("=" * 60 + "\n")

    results = []

    # 测试1: 数据库
    results.append(("数据库初始化", await test_database()))
    await asyncio.sleep(1)

    # 测试2: 简单评分
    results.append(("简单评分模块", await test_simple_score()))
    await asyncio.sleep(1)

    # 测试3: 每日缓存
    results.append(("每日论文缓存", await test_daily_cache()))
    await asyncio.sleep(1)

    # 测试4: 评分缓存论文
    results.append(("评分缓存论文", await test_score_cached()))

    # 汇总结果
    logger.info("\n" + "=" * 60)
    logger.info("测试结果汇总")
    logger.info("=" * 60)

    success_count = 0
    for name, success in results:
        status = "✓ 通过" if success else "✗ 失败"
        logger.info(f"{status}: {name}")
        if success:
            success_count += 1

    logger.info("=" * 60)
    logger.info(f"总计: {success_count}/{len(results)} 测试通过")
    logger.info("=" * 60)

    if success_count == len(results):
        logger.info("🎉 所有测试通过！系统运行正常。")
    else:
        logger.warning("⚠️  部分测试失败，请检查日志。")


if __name__ == "__main__":
    asyncio.run(main())
