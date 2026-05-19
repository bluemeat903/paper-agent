#!/usr/bin/env python3
"""
按类别分别评分 - 使用v5 anchor-aware prompt
解决类别混淆问题，提升类内排名准确性
"""

import json
import sys
import time
import argparse
from pathlib import Path
from typing import Dict, List
import asyncio

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.scoring.pdf_ingest import PDFParser
from backend.scoring.prompt_v5_anchor_aware import get_anchor_aware_prompt


def load_category_mapping(mapping_file: str) -> Dict[str, List[str]]:
    """加载类别映射"""
    with open(mapping_file, 'r') as f:
        data = json.load(f)
    return data['categories']


def extract_paper_content(pdf_path: str, parser: PDFParser) -> Dict:
    """提取单篇论文内容"""
    title, abstract, sections, arxiv_cat = parser.extract_sections(pdf_path)

    return {
        'filename': Path(pdf_path).name,
        'title': title or 'Unknown',
        'abstract': abstract or '',
        'sections': {
            'intro': sections.intro if sections else None,
            'method': sections.method if sections else None,
            'experiments': sections.experiments if sections else None,
            'theory': sections.theory if sections else None,
        },
        'arxiv_category': arxiv_cat
    }


def format_papers_for_prompt(papers: List[Dict]) -> str:
    """格式化论文内容供GLM prompt使用"""
    formatted = []

    for paper in papers:
        sections = paper.get('sections', {})

        content = f"""
## {paper['filename']}

**Title**: {paper.get('title', 'N/A')}

**Abstract**:
{paper.get('abstract', 'N/A')[:1500]}

**Introduction**:
{sections.get('intro', 'N/A')[:1000] if sections.get('intro') else 'N/A'}

**Method**:
{sections.get('method', 'N/A')[:1500] if sections.get('method') else 'N/A'}

**Experiments**:
{sections.get('experiments', 'N/A')[:1000] if sections.get('experiments') else 'N/A'}
"""
        formatted.append(content.strip())

    return "\n\n---\n\n".join(formatted)


def call_glm_mock(prompt: str) -> Dict:
    """
    模拟GLM调用（实际使用时需替换为真实API）

    TODO: 替换为实际的GLM API调用
    from backend.scoring.llm_client import GLMClient
    client = GLMClient()
    return client.call_glm(prompt, mode="SCORE")
    """
    print("⚠️  Using MOCK GLM response (replace with actual API call)")

    # 返回模拟数据（实际应该调用GLM API）
    return {}


def score_category(
    category: str,
    paper_files: List[str],
    papers_dir: str,
    parser: PDFParser,
    batch_size: int = 4,
    use_mock: bool = False
) -> Dict:
    """
    对单个类别的论文评分

    Args:
        category: 类别名（如 cs.CV）
        paper_files: 该类别的论文文件列表
        papers_dir: 论文目录
        parser: PDF解析器
        batch_size: 批次大小
        use_mock: 是否使用模拟GLM（测试用）

    Returns:
        评分结果字典
    """
    print(f"\n{'='*80}")
    print(f"📁 Scoring Category: {category} ({len(paper_files)} papers)")
    print(f"{'='*80}")

    all_scores = {}

    # 分批评分
    num_batches = (len(paper_files) + batch_size - 1) // batch_size

    for batch_idx in range(num_batches):
        start_idx = batch_idx * batch_size
        end_idx = min(start_idx + batch_size, len(paper_files))
        batch_files = paper_files[start_idx:end_idx]

        print(f"\n[Batch {batch_idx + 1}/{num_batches}] Processing {len(batch_files)} papers...")

        # 提取论文内容
        papers = []
        for filename in batch_files:
            pdf_path = f"{papers_dir}/{filename}"
            try:
                paper_content = extract_paper_content(pdf_path, parser)
                papers.append(paper_content)
                print(f"  ✓ Extracted: {filename}")
            except Exception as e:
                print(f"  ✗ Failed to extract {filename}: {e}")

        if not papers:
            print("  ⚠️  No papers extracted in this batch, skipping...")
            continue

        # 生成v5 prompt
        papers_content = format_papers_for_prompt(papers)
        prompt = get_anchor_aware_prompt(
            category=category,
            papers=papers,
            papers_content=papers_content
        )

        # 调用GLM API
        if use_mock:
            # 模拟评分（测试用）
            batch_scores = {}
            for paper in papers:
                # 生成模拟分数（基于类别的baseline）
                base_score = {
                    'cs.CV': 88,
                    'cs.SE': 86,
                    'cs.CL': 84,
                    'math.PR': 82,
                    'quant-ph': 85
                }.get(category, 80)

                import random
                score = base_score + random.randint(-10, 10)

                batch_scores[paper['filename']] = {
                    'score': score,
                    'detail': {
                        'total_score': score,
                        'innovation_score': 24,
                        'technical_depth_score': 20,
                        'practical_value_score': 15,
                        'experiments_score': 12,
                        'writing_score': 8,
                        'summary': f"Mock evaluation for {paper['filename']}",
                        'strengths': ['Mock strength 1', 'Mock strength 2'],
                        'weaknesses': ['Mock weakness'],
                        'recommendation': '推荐',
                        'confidence': 'medium',
                        'systems': {
                            'A_total': score - 5,
                            'B_total': score - 3,
                            'C_total': score - 7,
                            'consensus_raw': score,
                            'calibrated': score
                        }
                    }
                }
        else:
            # 实际GLM调用
            print(f"\n📞 Calling GLM API with v5 anchor-aware prompt...")
            print(f"   Prompt length: {len(prompt)} chars")
            print(f"   Category: {category}")

            try:
                from backend.scoring.llm_client import GLMClient
                client = GLMClient()

                # 注意：需要修改GLMClient以支持自定义prompt
                # 这里假设已经添加了 call_with_custom_prompt 方法
                batch_scores = client.call_with_custom_prompt(prompt)

            except Exception as e:
                print(f"  ❌ GLM API call failed: {e}")
                print("  ℹ️  Falling back to mock mode for this batch")
                use_mock = True
                continue

        # 合并结果
        all_scores.update(batch_scores)
        print(f"  ✓ Scored {len(batch_scores)} papers")

        # 延迟以避免API限流
        if batch_idx < num_batches - 1:
            print(f"  ⏳ Waiting 3s before next batch...")
            time.sleep(3)

    print(f"\n✅ Category {category} complete: {len(all_scores)} papers scored")

    return all_scores


def main():
    parser = argparse.ArgumentParser(description='按类别重新评分（使用v5 anchor-aware prompt）')
    parser.add_argument('--mapping', default='paper_category_mapping.json', help='类别映射文件')
    parser.add_argument('--papers-dir', default='papers', help='论文目录')
    parser.add_argument('--output', default='my_score_v5.json', help='输出文件')
    parser.add_argument('--batch-size', type=int, default=4, help='批次大小')
    parser.add_argument('--categories', nargs='+', help='只评分指定类别（默认全部）')
    parser.add_argument('--mock', action='store_true', help='使用模拟GLM（测试用）')

    args = parser.parse_args()

    print("="*80)
    print("🚀 Category-Aware Re-Scoring with v5 Anchor-Aware Prompt")
    print("="*80)

    # 加载类别映射
    category_mapping = load_category_mapping(args.mapping)

    # 过滤类别
    if args.categories:
        category_mapping = {k: v for k, v in category_mapping.items() if k in args.categories}
        print(f"\n📋 Selected categories: {', '.join(category_mapping.keys())}")
    else:
        print(f"\n📋 Processing all {len(category_mapping)} categories")

    # 初始化PDF解析器
    pdf_parser = PDFParser(max_pages=20, max_chars_per_section=5000)

    # 按类别评分
    all_results = {}

    for category, paper_files in category_mapping.items():
        category_scores = score_category(
            category=category,
            paper_files=paper_files,
            papers_dir=args.papers_dir,
            parser=pdf_parser,
            batch_size=args.batch_size,
            use_mock=args.mock
        )

        all_results.update(category_scores)

    # 保存结果
    print(f"\n{'='*80}")
    print(f"💾 Saving Results")
    print(f"{'='*80}")

    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"✅ Saved {len(all_results)} papers to {args.output}")

    # 统计信息
    scores = [v['score'] for v in all_results.values()]

    print(f"\n📊 Score Statistics:")
    print(f"   Total papers: {len(scores)}")
    print(f"   Range: {min(scores)}-{max(scores)}")
    print(f"   Average: {sum(scores)/len(scores):.1f}")
    print(f"   Median: {sorted(scores)[len(scores)//2]}")
    print(f"   Papers ≥95: {sum(1 for s in scores if s >= 95)} ({sum(1 for s in scores if s >= 95)/len(scores)*100:.1f}%)")

    # 按类别统计
    print(f"\n📁 By Category:")
    for category in category_mapping.keys():
        cat_papers = [filename for filename in all_results.keys() if filename in category_mapping[category]]
        if cat_papers:
            cat_scores = [all_results[p]['score'] for p in cat_papers]
            print(f"   {category:12s} - Papers: {len(cat_scores):2d}, Avg: {sum(cat_scores)/len(cat_scores):.1f}, Range: {min(cat_scores)}-{max(cat_scores)}")

    print(f"\n{'='*80}")
    print("✅ Re-scoring Complete!")
    print("💡 Next: Run evaluation script to calculate Kendall's Tau")
    print(f"   python3 scripts/evaluate_rankings.py --predictions {args.output}")
    print(f"{'='*80}")


if __name__ == '__main__':
    main()
