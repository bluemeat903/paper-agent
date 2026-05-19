#!/usr/bin/env python3
"""手动准备calibration数据"""

import json
from collections import defaultdict

# 加载baseline和categories
with open('glm_baseline.json', 'r') as f:
    baseline = json.load(f)

with open('paper_categories.json', 'r') as f:
    categories = json.load(f)

# 按category分组论文
papers_by_category = defaultdict(list)

for filename, result in baseline.items():
    paper_id = filename.replace('.pdf', '')
    # categories的键包含.pdf后缀
    category = categories.get(filename) or categories.get(paper_id)

    if category:
        papers_by_category[category].append({
            'id': paper_id,
            'filename': filename,
            'score': result['score'],
            'summary': result['detail'].get('summary', ''),
            'strengths': result['detail'].get('strengths', []),
            'reasoning': result['detail'].get('reasoning', '')
        })

# 提取每个category的top 3
gt_data = []
calibration_justifications = defaultdict(list)

for category, papers in papers_by_category.items():
    # 按分数排序
    sorted_papers = sorted(papers, key=lambda p: p['score'], reverse=True)

    # 取top 3
    top_papers = sorted_papers[:3]

    print(f"\n{category}:")
    for rank, paper in enumerate(top_papers, 1):
        print(f"  {rank}. {paper['id']} - Score: {paper['score']}")

        # 添加到GT数据
        gt_data.append({
            'id': paper['id'],
            'rank': rank,
            'category': category
        })

        # 创建匿名化理由
        justification = f"该论文{paper['summary']}"
        if paper['strengths']:
            justification += f"；优势：{paper['strengths'][0]}"
            if len(paper['strengths']) > 1:
                justification += f"；{paper['strengths'][1]}"

        calibration_justifications[category].append(justification)

# 保存calibration data
calibration_data = dict(calibration_justifications)
with open('backend/scoring_v2/data/calibration_data.json', 'w', encoding='utf-8') as f:
    json.dump(calibration_data, f, indent=2, ensure_ascii=False)

# 保存GT data
with open('backend/scoring_v2/data/gt_data.json', 'w', encoding='utf-8') as f:
    json.dump(gt_data, f, indent=2, ensure_ascii=False)

print(f"\n\n总共提取了 {len(gt_data)} 篇论文作为GT数据")
print(f"Calibration数据保存到: backend/scoring_v2/data/calibration_data.json")
print(f"GT数据保存到: backend/scoring_v2/data/gt_data.json")
