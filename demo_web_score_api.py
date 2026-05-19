#!/usr/bin/env python3
"""
演示脚本：展示网站评分API的使用
"""
import httpx
import asyncio
import json


BASE_URL = "http://10.176.42.41:6666"


async def demo_simple_score():
    """演示：评分单篇论文"""
    print("\n" + "=" * 60)
    print("演示 1: 评分单篇论文")
    print("=" * 60)

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{BASE_URL}/api/web/score/simple",
            json={
                "title": "Attention Is All You Need",
                "abstract": "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks that include an encoder and a decoder. The best performing models also connect the encoder and decoder through an attention mechanism. We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely.",
                "arxiv_id": "1706.03762"
            },
            timeout=30.0
        )

        if response.status_code == 200:
            result = response.json()
            print(f"\n✓ 评分成功！")
            print(f"\n论文: {result.get('arxiv_id', 'N/A')}")
            print(f"加权总分: {result['weighted_score']:.1f}/100")
            print(f"推荐: {result['recommendation']}")
            print(f"\n总体评价:")
            print(f"  {result['overall_assessment'][:200]}...")

            print(f"\n各维度分数:")
            for dim, data in result['scores'].items():
                print(f"  • {dim}: {data['score']}/100")
                print(f"    理由: {data['reason'][:100]}...")
        else:
            print(f"✗ 请求失败: {response.status_code}")
            print(f"错误: {response.text}")


async def demo_get_stats():
    """演示：获取统计信息"""
    print("\n" + "=" * 60)
    print("演示 2: 获取缓存统计信息")
    print("=" * 60)

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/api/web/score/stats",
            timeout=10.0
        )

        if response.status_code == 200:
            stats = response.json()
            print(f"\n✓ 统计信息获取成功！")
            print(f"\n上次缓存运行: {stats['last_cache_run'] or '尚未运行'}")
            print(f"上次缓存数量: {stats['last_cache_count']}")
            print(f"上次评分运行: {stats['last_score_run'] or '尚未运行'}")
            print(f"上次评分数量: {stats['last_score_count']}")
            print(f"总缓存论文数: {stats['total_cached_papers']}")
            print(f"总已评分论文: {stats['total_scored_papers']}")
        else:
            print(f"✗ 请求失败: {response.status_code}")


async def demo_get_cached_papers():
    """演示：获取缓存论文列表"""
    print("\n" + "=" * 60)
    print("演示 3: 获取缓存论文列表")
    print("=" * 60)

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/api/web/score/cached-papers",
            params={
                "days": 7,
                "scored_only": True,
                "limit": 10
            },
            timeout=10.0
        )

        if response.status_code == 200:
            papers = response.json()
            print(f"\n✓ 获取成功！找到 {len(papers)} 篇论文")

            if papers:
                print("\n论文列表:")
                for i, paper in enumerate(papers[:5], 1):
                    print(f"\n{i}. {paper['title'][:60]}...")
                    print(f"   arXiv ID: {paper['arxiv_id']}")
                    print(f"   类别: {', '.join(paper['categories'][:3])}")
                    if paper['weighted_score']:
                        print(f"   评分: {paper['weighted_score']:.1f}/100")
            else:
                print("\n暂无缓存论文（可能需要等待定时任务运行）")
        else:
            print(f"✗ 请求失败: {response.status_code}")


async def demo_get_top_scored():
    """演示：获取高分论文"""
    print("\n" + "=" * 60)
    print("演示 4: 获取高分论文")
    print("=" * 60)

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/api/web/score/top-scored",
            params={
                "days": 7,
                "limit": 5
            },
            timeout=10.0
        )

        if response.status_code == 200:
            papers = response.json()
            print(f"\n✓ 获取成功！找到 {len(papers)} 篇高分论文")

            if papers:
                print("\n高分论文列表:")
                for i, paper in enumerate(papers, 1):
                    print(f"\n{i}. [{paper['weighted_score']:.1f}/100] {paper['title'][:60]}...")
                    print(f"   arXiv ID: {paper['arxiv_id']}")
                    print(f"   主类别: {paper['primary_category']}")
            else:
                print("\n暂无高分论文（可能需要等待定时任务运行）")
        else:
            print(f"✗ 请求失败: {response.status_code}")


async def check_server_health():
    """检查服务器是否运行"""
    print("\n" + "=" * 60)
    print("检查服务器状态")
    print("=" * 60)

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{BASE_URL}/health",
                timeout=5.0
            )

            if response.status_code == 200:
                health = response.json()
                print(f"\n✓ 服务器运行正常")
                print(f"版本: {health['version']}")
                print(f"时间: {health['timestamp']}")
                print(f"\n缓存系统状态:")
                daily_cache = health.get('daily_cache', {})
                print(f"  上次缓存: {daily_cache.get('last_cache_run') or '尚未运行'}")
                print(f"  上次评分: {daily_cache.get('last_score_run') or '尚未运行'}")
                return True
            else:
                print(f"\n✗ 服务器响应异常: {response.status_code}")
                return False

    except httpx.ConnectError:
        print(f"\n✗ 无法连接到服务器 ({BASE_URL})")
        print(f"\n请确保服务器已启动:")
        print(f"  cd backend && python3 app.py")
        return False
    except Exception as e:
        print(f"\n✗ 错误: {e}")
        return False


async def main():
    """运行所有演示"""
    print("\n" + "=" * 60)
    print("网站评分API演示")
    print("=" * 60)

    # 检查服务器
    server_ok = await check_server_health()

    if not server_ok:
        print("\n⚠️  服务器未运行，请先启动服务器后再运行此演示脚本")
        return

    # 演示1: 评分论文
    try:
        await demo_simple_score()
    except Exception as e:
        print(f"\n✗ 演示1失败: {e}")

    await asyncio.sleep(1)

    # 演示2: 获取统计
    try:
        await demo_get_stats()
    except Exception as e:
        print(f"\n✗ 演示2失败: {e}")

    await asyncio.sleep(1)

    # 演示3: 获取缓存论文
    try:
        await demo_get_cached_papers()
    except Exception as e:
        print(f"\n✗ 演示3失败: {e}")

    await asyncio.sleep(1)

    # 演示4: 获取高分论文
    try:
        await demo_get_top_scored()
    except Exception as e:
        print(f"\n✗ 演示4失败: {e}")

    # 总结
    print("\n" + "=" * 60)
    print("演示完成")
    print("=" * 60)
    print("\n更多信息:")
    print(f"  • API文档: {BASE_URL}/docs")
    print(f"  • 健康检查: {BASE_URL}/health")
    print(f"  • 完整文档: CACHE_SYSTEM_README.md")
    print(f"  • 快速开始: QUICK_START.md")
    print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
