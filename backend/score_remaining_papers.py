#!/usr/bin/env python3
"""
Score all remaining unscored papers using the new strict scoring standards
"""
import asyncio
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import the working score_cached_papers function
from services.daily_cache import score_cached_papers


async def main():
    """Main scoring function"""
    print('=' * 60)
    print('开始评分所有未评分的论文（使用新的严格评分标准）')
    print('=' * 60)
    print()

    try:
        # Score up to 100 papers (all remaining unscored papers)
        scored_count = await score_cached_papers(max_papers=100)

        print()
        print('=' * 60)
        print(f'✓ 完成！共评分 {scored_count} 篇论文')
        print('=' * 60)

        return scored_count

    except Exception as e:
        logger.error(f'评分过程出错: {e}')
        raise


if __name__ == '__main__':
    result = asyncio.run(main())
    print(f'\n任务完成，共评分 {result} 篇论文\n')
