"""
手动触发论文缓存和评分任务
"""
import asyncio
import sys
import os

# 添加backend到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from services.daily_cache import cache_daily_papers, score_cached_papers


async def main():
    """主函数"""
    print("=" * 60)
    print("手动触发论文缓存和评分")
    print("=" * 60)

    # 1. 缓存论文
    print("\n[1/2] 缓存今日论文...")
    categories = ['cs.AI', 'cs.LG', 'cs.CV', 'cs.CL', 'cs.NE', 'cs.RO']
    cached_count = await cache_daily_papers(
        categories=categories,
        max_papers=20
    )
    print(f"✅ 缓存完成：{cached_count} 篇论文")

    # 2. 评分论文
    print("\n[2/2] 对缓存论文进行评分...")
    scored_count = await score_cached_papers(
        max_papers=10,
        categories=categories
    )
    print(f"✅ 评分完成：{scored_count} 篇论文")

    print("\n" + "=" * 60)
    print("完成！")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
