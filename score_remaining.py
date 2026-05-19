"""
评分所有未评分的论文
"""
import asyncio
import sys
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sys.path.insert(0, 'backend')

from services.daily_cache import score_cached_papers

async def main():
    """评分所有未评分的论文"""
    print("=" * 60)
    print("开始评分所有未评分的论文...")
    print("=" * 60)

    # 评分所有未评分的论文（不设上限）
    scored_count = await score_cached_papers(max_papers=100)

    print("=" * 60)
    print(f"✓ 完成！共评分 {scored_count} 篇论文")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
