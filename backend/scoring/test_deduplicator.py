#!/usr/bin/env python3
"""
测试去重功能

使用方法：
python3 test_deduplicator.py <input_json> [output_json]

示例：
python3 test_deduplicator.py ../../scoring_results/final_multimodal_complete.json ../../scoring_results/final_multimodal_complete_dedup.json
"""
import json
import sys
import logging
from pathlib import Path
from collections import defaultdict

# 添加backend目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from scoring.deduplicator import get_deduplicator

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def analyze_scores(scores_dict, title="Score Analysis"):
    """分析评分分布"""
    print(f"\n{'='*60}")
    print(f"{title}")
    print(f"{'='*60}")

    # 统计同分情况
    score_groups = defaultdict(list)
    for filename, paper_data in scores_dict.items():
        score = paper_data["score"]
        score_groups[score].append(filename)

    # 输出统计
    total_papers = len(scores_dict)
    unique_scores = len(score_groups)
    duplicates = {score: files for score, files in score_groups.items() if len(files) > 1}

    print(f"\n总论文数: {total_papers}")
    print(f"唯一分数: {unique_scores}")
    print(f"同分组数: {len(duplicates)}")

    if duplicates:
        print(f"\n同分详情:")
        for score in sorted(duplicates.keys(), reverse=True):
            files = duplicates[score]
            print(f"\n  分数 {score}: {len(files)} 篇")
            for f in files:
                detail = scores_dict[f]['detail']
                systems = detail.get('systems', {})
                print(f"    {f}")
                print(f"      A={systems.get('A_total', 'N/A')}, "
                      f"B={systems.get('B_total', 'N/A')}, "
                      f"C={systems.get('C_total', 'N/A')}, "
                      f"rec={detail.get('recommendation', 'N/A')}, "
                      f"conf={detail.get('confidence', 'N/A')}")
    else:
        print("\n✓ 所有分数唯一！")

    # 分数分布
    print(f"\n分数分布:")
    score_dist = defaultdict(int)
    for score in score_groups.keys():
        score_range = f"{(score // 10) * 10}-{(score // 10) * 10 + 9}"
        score_dist[score_range] += len(score_groups[score])

    for range_label in sorted(score_dist.keys(), reverse=True):
        count = score_dist[range_label]
        bar = '█' * (count // 2)
        print(f"  {range_label}: {count:2d} {bar}")


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 test_deduplicator.py <input_json> [output_json]")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None

    # 读取输入
    logger.info(f"Loading input from {input_path}")
    with open(input_path, 'r', encoding='utf-8') as f:
        scores_dict = json.load(f)

    # 原始分析
    analyze_scores(scores_dict, "原始评分分析")

    # 执行去重
    logger.info("Starting deduplication...")
    deduplicator = get_deduplicator()
    dedup_scores = deduplicator.deduplicate(scores_dict)

    # 去重后分析
    analyze_scores(dedup_scores, "去重后评分分析")

    # 输出调整统计
    adjusted_count = sum(1 for p in dedup_scores.values() if p['detail'].get('adjusted', False))
    print(f"\n调整统计:")
    print(f"  调整的论文数: {adjusted_count}")
    print(f"  未调整的论文数: {len(dedup_scores) - adjusted_count}")

    # 显示主要调整
    print(f"\n主要调整:")
    adjustments = []
    for filename, paper_data in dedup_scores.items():
        if paper_data['detail'].get('adjusted', False):
            original = paper_data['detail']['original_score']
            new = paper_data['score']
            diff = new - original
            adjustments.append((filename, original, new, diff))

    # 按调整幅度排序
    adjustments.sort(key=lambda x: abs(x[3]), reverse=True)
    for filename, original, new, diff in adjustments[:10]:
        print(f"  {filename}: {original} -> {new} ({diff:+d})")
    if len(adjustments) > 10:
        print(f"  ... 还有 {len(adjustments) - 10} 个调整")

    # 保存输出
    if output_path:
        logger.info(f"Saving output to {output_path}")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(dedup_scores, f, ensure_ascii=False, indent=2)
        print(f"\n✓ 已保存到: {output_path}")
    else:
        print(f"\n(未指定输出文件，不保存)")


if __name__ == "__main__":
    main()
