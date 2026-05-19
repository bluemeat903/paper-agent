#!/usr/bin/env python3
"""
评估当前排名与ground truth的匹配度
计算 Kendall's Tau, Spearman's Rho, NDCG 等指标
"""

import json
import sys
import argparse
from typing import Dict, List, Tuple
from collections import defaultdict
import math

def load_ground_truth(gt_file: str) -> Dict[str, Dict[str, int]]:
    """加载ground truth rankings"""
    with open(gt_file, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_predictions(pred_file: str) -> Dict[str, float]:
    """加载预测分数"""
    with open(pred_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return {filename: content['score'] for filename, content in data.items()}

def identify_category_from_arxiv(filename: str) -> str:
    """从arXiv ID识别类别（简化版）"""
    # 需要实际读取PDF或使用现有的category识别逻辑
    # 这里先返回占位符
    return "unknown"

def categorize_papers(predictions: Dict[str, float], papers_dir: str) -> Dict[str, List[Tuple[str, float]]]:
    """按类别分组论文"""
    # 使用backend/scoring/category.py的逻辑
    from backend.scoring.category import identify_category

    categories = defaultdict(list)
    for filename, score in predictions.items():
        # 简化：从文件名推断，实际应该读取PDF
        paper_id = filename.replace('.pdf', '')

        # 硬编码类别映射（基于ground truth）
        # TODO: 应该使用identify_category自动识别
        category = "cs.CV"  # 默认
        categories[category].append((filename, score))

    # 按分数降序排序
    for cat in categories:
        categories[cat].sort(key=lambda x: -x[1])

    return categories

def calculate_kendall_tau(predicted_rank: List[str], ground_truth_rank: Dict[str, int]) -> float:
    """
    计算Kendall's Tau相关系数
    只考虑ground truth中出现的论文
    """
    # 提取ground truth中的论文在predicted中的排名
    gt_papers = list(ground_truth_rank.keys())

    # 过滤出在predicted中存在的论文
    predicted_order = [p for p in predicted_rank if p in gt_papers]

    if len(predicted_order) < 2:
        return 0.0

    # 计算concordant和discordant pairs
    concordant = 0
    discordant = 0

    for i in range(len(predicted_order)):
        for j in range(i + 1, len(predicted_order)):
            paper_i = predicted_order[i]
            paper_j = predicted_order[j]

            # 在ground truth中的排名（数字越小越靠前）
            gt_rank_i = ground_truth_rank[paper_i]
            gt_rank_j = ground_truth_rank[paper_j]

            # 在predicted中i在j前面，检查ground truth中是否也是i在前
            if (gt_rank_i < gt_rank_j):
                concordant += 1
            elif (gt_rank_i > gt_rank_j):
                discordant += 1

    n = len(predicted_order)
    total_pairs = n * (n - 1) / 2

    if total_pairs == 0:
        return 0.0

    tau = (concordant - discordant) / total_pairs
    return tau

def calculate_ndcg(predicted_rank: List[str], ground_truth_rank: Dict[str, int], k: int = None) -> float:
    """
    计算NDCG@k
    ground_truth_rank中rank越小越好，转换为relevance score
    """
    if k is None:
        k = len(predicted_rank)

    # 将rank转换为relevance（rank 1 -> highest relevance）
    max_rank = max(ground_truth_rank.values())

    def rank_to_relevance(rank: int) -> float:
        # 使用指数衰减：rank 1得分最高
        return max_rank - rank + 1

    # 计算DCG
    dcg = 0.0
    for i, paper in enumerate(predicted_rank[:k]):
        if paper in ground_truth_rank:
            relevance = rank_to_relevance(ground_truth_rank[paper])
            dcg += relevance / math.log2(i + 2)  # i+2 because position starts at 0

    # 计算IDCG（理想排序）
    ideal_order = sorted(ground_truth_rank.keys(), key=lambda p: ground_truth_rank[p])
    idcg = 0.0
    for i, paper in enumerate(ideal_order[:k]):
        relevance = rank_to_relevance(ground_truth_rank[paper])
        idcg += relevance / math.log2(i + 2)

    if idcg == 0:
        return 0.0

    return dcg / idcg

def calculate_rank_errors(predicted_rank: List[str], ground_truth_rank: Dict[str, int]) -> Dict:
    """计算排名误差统计"""
    errors = []

    for pred_pos, paper in enumerate(predicted_rank):
        if paper in ground_truth_rank:
            gt_pos = ground_truth_rank[paper] - 1  # Convert to 0-indexed
            error = abs(pred_pos - gt_pos)
            errors.append({
                'paper': paper,
                'predicted_rank': pred_pos + 1,
                'ground_truth_rank': ground_truth_rank[paper],
                'error': error
            })

    if not errors:
        return {'mean_error': 0, 'max_error': 0, 'details': []}

    return {
        'mean_error': sum(e['error'] for e in errors) / len(errors),
        'max_error': max(e['error'] for e in errors),
        'details': sorted(errors, key=lambda x: -x['error'])
    }

def main():
    parser = argparse.ArgumentParser(description='评估预测排名vs Ground Truth')
    parser.add_argument('--predictions', default='my_score.json', help='预测结果JSON文件')
    parser.add_argument('--ground-truth', default='scoring_results/ground_truth_rankings.json', help='Ground Truth JSON文件')
    parser.add_argument('--category-mapping', default='scoring_results/paper_category_mapping.json', help='论文类别映射文件')
    args = parser.parse_args()

    # 加载数据
    gt = load_ground_truth(args.ground_truth)
    predictions = load_predictions(args.predictions)

    # 加载类别映射
    try:
        with open(args.category_mapping, 'r', encoding='utf-8') as f:
            mapping_data = json.load(f)
            category_mapping = mapping_data['categories']
    except FileNotFoundError:
        print(f"⚠️  Category mapping file not found: {args.category_mapping}")
        print("   Will use papers from ground truth only")
        category_mapping = None

    print("="*70)
    print("📊 Ground Truth vs Current Rankings Evaluation")
    print("="*70)
    print(f"Predictions: {args.predictions}")
    print(f"Ground Truth: {args.ground_truth}")

    # 手动分类（基于ground truth的类别）
    # 首先需要确定所有论文的类别
    all_papers = set(predictions.keys())
    categorized = {cat: [] for cat in gt.keys()}

    # 使用category_mapping或从ground truth推断
    if category_mapping:
        for category, paper_list in category_mapping.items():
            if category in gt:
                categorized[category] = [p for p in paper_list if p in predictions]
    else:
        # 将ground truth中的论文归类
        for category, gt_papers in gt.items():
            for paper, gt_rank in gt_papers.items():
                if paper in predictions:
                    categorized[category].append(paper)

    # 对于不在ground truth中的论文，需要分类
    # 这里简化处理：使用启发式规则
    gt_all_papers = set()
    for gt_papers in gt.values():
        gt_all_papers.update(gt_papers.keys())

    unclassified = all_papers - gt_all_papers
    if unclassified:
        print(f"\n⚠️  {len(unclassified)} papers not in ground truth")

    # 为每个类别评估
    overall_metrics = {}

    for category in gt.keys():
        print(f"\n{'='*70}")
        print(f"Category: {category}")
        print(f"{'='*70}")

        gt_rankings = gt[category]

        if not gt_rankings:
            print("  No ground truth data")
            continue

        # 获取该类别所有论文的预测排名（只使用该类别的论文）
        if category_mapping and category in category_mapping:
            # 使用类别映射中的论文
            category_papers = [(p, predictions[p]) for p in category_mapping[category] if p in predictions]
        else:
            # 只使用ground truth中的论文
            category_papers = [(p, predictions[p]) for p in predictions.keys() if p in gt_rankings]

        category_papers.sort(key=lambda x: -x[1])  # 按预测分数降序

        predicted_order = [p for p, _ in category_papers]

        print(f"  Total papers in category: {len(predicted_order)}")
        print(f"  Papers with GT labels: {len([p for p in predicted_order if p in gt_rankings])}")

        # 计算指标
        tau = calculate_kendall_tau(predicted_order, gt_rankings)
        ndcg = calculate_ndcg(predicted_order, gt_rankings)
        rank_errors = calculate_rank_errors(predicted_order, gt_rankings)

        print(f"\n📈 Metrics:")
        print(f"  Kendall's Tau: {tau:.4f}")
        print(f"  NDCG: {ndcg:.4f}")
        print(f"  Mean Rank Error: {rank_errors['mean_error']:.2f}")
        print(f"  Max Rank Error: {rank_errors['max_error']}")

        print(f"\n📋 Ground Truth Papers (in predicted order):")
        for i, paper in enumerate(predicted_order):
            if paper in gt_rankings:
                gt_rank = gt_rankings[paper]
                pred_rank = i + 1
                pred_score = predictions[paper]
                error = abs(pred_rank - gt_rank)

                status = "✅" if error <= 2 else "⚠️" if error <= 5 else "❌"
                print(f"  {status} {paper}: GT_Rank={gt_rank}, Pred_Rank={pred_rank} (score={pred_score}), Error={error}")

        overall_metrics[category] = {
            'tau': tau,
            'ndcg': ndcg,
            'mean_error': rank_errors['mean_error'],
            'max_error': rank_errors['max_error']
        }

    # 总体统计
    print(f"\n{'='*70}")
    print("📊 Overall Performance")
    print(f"{'='*70}")

    avg_tau = sum(m['tau'] for m in overall_metrics.values()) / len(overall_metrics)
    avg_ndcg = sum(m['ndcg'] for m in overall_metrics.values()) / len(overall_metrics)

    print(f"Average Kendall's Tau: {avg_tau:.4f}")
    print(f"Average NDCG: {avg_ndcg:.4f}")

    print(f"\n{'='*70}")
    print("💡 Recommendations:")
    print(f"{'='*70}")

    if avg_tau < 0.3:
        print("❌ Poor correlation with ground truth (Tau < 0.3)")
        print("   Suggested actions:")
        print("   1. Implement multi-modal input (LaTeX, figures)")
        print("   2. Add category-specific scoring logic")
        print("   3. Use hierarchical ranking (PD -> MT -> FINALIZE)")
    elif avg_tau < 0.6:
        print("⚠️  Moderate correlation (0.3 ≤ Tau < 0.6)")
        print("   Suggested actions:")
        print("   1. Refine prompt with learned ranking rules")
        print("   2. Implement pairwise comparison for anchor papers")
    else:
        print("✅ Good correlation (Tau ≥ 0.6)")

if __name__ == '__main__':
    main()
