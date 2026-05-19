"""
简单脚本：使用后端的daily_cache服务填充缓存
"""
import asyncio
import sys
import logging

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# 添加backend到路径
sys.path.insert(0, 'backend')

from services.daily_cache import cache_daily_papers, score_cached_papers

async def main():
    """主函数"""
    print("=" * 60)
    print("开始填充daily_paper_cache...")
    print("=" * 60)

    # 步骤1: 缓存论文
    print("\n步骤1: 从arXiv获取并缓存论文（包含中文摘要）...")
    cached_count = await cache_daily_papers(
        categories=['cs.AI', 'cs.LG', 'cs.CL'],
        max_papers=10
    )
    print(f"✓ 成功缓存 {cached_count} 篇论文")

    # 步骤2: 评分论文
    if cached_count > 0:
        print("\n步骤2: 对缓存的论文进行评分...")
        await asyncio.sleep(2)  # 短暂等待
        scored_count = await score_cached_papers(max_papers=5)
        print(f"✓ 成功评分 {scored_count} 篇论文")
    else:
        print("\n⚠ 没有缓存新论文，跳过评分步骤")

    print("\n" + "=" * 60)
    print("填充完成！")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
