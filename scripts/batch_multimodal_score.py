#!/usr/bin/env python3
"""
批量多模态评分 - 结合文本+图表的深度理解

特性：
1. 自动按类别分组
2. 提取PDF图片 + GLM-4V视觉分析
3. 融合文本+视觉特征
4. 使用v5 anchor-aware prompt
5. 类内De-Tie确保唯一分数
"""

import json
import sys
import time
import argparse
from pathlib import Path
from typing import Dict, List
import tempfile

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.scoring.pdf_ingest import PDFParser
from backend.scoring.pdf_image_extractor import extract_paper_figures
from backend.scoring.glm4v_client import get_glm4v_client
from backend.scoring.prompt_v5_anchor_aware import get_anchor_aware_prompt


def extract_multimodal_features(
    pdf_path: str,
    extract_images: bool = True,
    max_images: int = 3,
    use_glm4v: bool = False
) -> Dict:
    """
    提取论文的多模态特征

    Args:
        pdf_path: PDF路径
        extract_images: 是否提取图片
        max_images: 最多提取图片数
        use_glm4v: 是否使用GLM-4V分析（需要API）

    Returns:
        多模态特征字典
    """
    filename = Path(pdf_path).name

    # 1. 提取文本
    parser = PDFParser()
    title, abstract, sections, arxiv_cat = parser.extract_sections(pdf_path)

    features = {
        'filename': filename,
        'title': title or 'Unknown',
        'abstract': abstract or '',
        'sections': {
            'intro': sections.intro if sections else None,
            'method': sections.method if sections else None,
            'experiments': sections.experiments if sections else None,
            'theory': sections.theory if sections else None,
        },
        'arxiv_category': arxiv_cat,
        'figures': [],
        'visual_analysis': None
    }

    # 2. 提取图片
    if extract_images:
        try:
            temp_dir = tempfile.mkdtemp(prefix=f"figures_{Path(pdf_path).stem}_")

            figure_paths = extract_paper_figures(
                pdf_path,
                max_figures=max_images,
                output_dir=temp_dir
            )

            features['figures'] = figure_paths

        except Exception as e:
            print(f"    ⚠️  Figure extraction failed: {e}")
            features['figures'] = []

    # 3. 用GLM-4V分析图表
    if use_glm4v and features['figures']:
        try:
            # 使用plus版本，支持本地图片base64编码
            # flash版本免费但仅支持URL，不适合本地文件
            glm4v = get_glm4v_client(model="glm-4v-plus-0111")

            visual_analysis = glm4v.analyze_paper_figures(
                figure_paths=features['figures'],
                paper_title=features['title'],
                paper_abstract=features['abstract'][:500]
            )

            features['visual_analysis'] = visual_analysis

        except Exception as e:
            print(f"    ⚠️  Visual analysis failed: {e}")
            features['visual_analysis'] = None

    return features


def format_multimodal_content(features: Dict) -> str:
    """格式化多模态内容供prompt使用"""
    sections = features.get('sections', {})
    visual = features.get('visual_analysis')

    content = f"""
## {features['filename']}

**Title**: {features.get('title', 'N/A')}

**Abstract**:
{features.get('abstract', 'N/A')[:1500]}

**Introduction**:
{sections.get('intro', 'N/A')[:1000] if sections.get('intro') else 'N/A'}

**Method**:
{sections.get('method', 'N/A')[:1500] if sections.get('method') else 'N/A'}

**Experiments**:
{sections.get('experiments', 'N/A')[:1000] if sections.get('experiments') else 'N/A'}
"""

    # 添加视觉分析结果
    if visual:
        content += f"""

---
### 📊 Visual Analysis (Enhanced by GLM-4V)

**Figures Analyzed**: {len(features.get('figures', []))} images

**Overall Assessment**: {visual.get('overall_analysis', 'N/A')}

**Technical Depth**: {visual.get('technical_depth', 'unknown')}

**Innovation Signals**: {', '.join(visual.get('innovation_signals', []))}

**Experiment Quality**: {visual.get('experiment_quality', 'unknown')}

**Key Visual Findings**: {', '.join(visual.get('key_findings', []))}

💡 **Scoring Guidance from Visual Evidence**:
- Use this to calibrate Technical Depth Score (complex architectures, math formulas)
- Adjust Experiments Score (comprehensive evaluation, ablation studies)
- Factor into Innovation Score (novel visual designs, significant improvements)
"""
    elif features.get('figures'):
        content += f"""

---
### 📊 Visual Context

**Figures Extracted**: {len(features['figures'])} images available
(Note: GLM-4V analysis not performed - using text-only evaluation)
"""

    return content.strip()


def score_batch_multimodal(
    papers: List[Dict],
    category: str,
    use_mock: bool = False
) -> Dict:
    """
    批量评分（多模态增强）

    Args:
        papers: 论文特征列表
        category: 类别
        use_mock: 是否使用mock

    Returns:
        评分结果
    """
    # 格式化内容
    papers_content = "\n\n---\n\n".join([
        format_multimodal_content(p) for p in papers
    ])

    # 生成prompt
    prompt = get_anchor_aware_prompt(
        category=category,
        papers=papers,
        papers_content=papers_content
    )

    if use_mock:
        # Mock评分
        scores = {}
        for paper in papers:
            import random
            base_score = {
                'cs.CV': 88, 'cs.SE': 86, 'cs.CL': 84,
                'math.PR': 82, 'quant-ph': 85
            }.get(category, 80)

            # 视觉增强调整
            visual = paper.get('visual_analysis')
            if visual:
                if visual.get('technical_depth') == 'high':
                    base_score += 4
                if visual.get('experiment_quality') == 'excellent':
                    base_score += 3

            score = min(96, base_score + random.randint(-8, 8))

            scores[paper['filename']] = {
                'score': score,
                'detail': {
                    'total_score': score,
                    'innovation_score': 24 + (2 if visual and len(visual.get('innovation_signals', [])) > 2 else 0),
                    'technical_depth_score': 22 if visual and visual.get('technical_depth') == 'high' else 18,
                    'practical_value_score': 15,
                    'experiments_score': 14 if visual and visual.get('experiment_quality') in ['excellent', 'good'] else 10,
                    'writing_score': 8,
                    'summary': f"Multimodal evaluation: {paper.get('title', 'N/A')[:80]}",
                    'strengths': visual.get('innovation_signals', ['Mock strength'])[:3] if visual else ['Text-based strength'],
                    'weaknesses': ['Limited scope'] if not visual else [],
                    'recommendation': '推荐' if score >= 85 else '中立',
                    'confidence': 'high' if visual else 'medium',
                    'systems': {
                        'A_total': score - 3,
                        'B_total': score - 2,
                        'C_total': score - 5,
                        'consensus_raw': score,
                        'calibrated': score
                    },
                    'visual_enhanced': bool(visual),
                    'num_figures_analyzed': len(visual.get('key_findings', [])) if visual else 0
                }
            }

        return scores

    else:
        # 真实GLM API调用
        print(f"\n📞 Calling GLM API with multimodal prompt (category: {category})...")
        try:
            import os
            from zhipuai import ZhipuAI

            api_key = os.getenv("ZHIPUAI_API_KEY")
            if not api_key:
                raise ValueError("ZHIPUAI_API_KEY environment variable not set")

            client = ZhipuAI(api_key=api_key)

            # 调用GLM-4 API
            response = client.chat.completions.create(
                model="glm-4-flash",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=8000
            )

            # 解析JSON响应
            content = response.choices[0].message.content

            # 提取JSON部分
            import re
            json_match = re.search(r'\{[\s\S]*\}', content)
            if not json_match:
                raise ValueError(f"No JSON found in response: {content[:200]}")

            scores = json.loads(json_match.group())
            print(f"✅ GLM API returned {len(scores)} scores")
            return scores

        except Exception as e:
            print(f"❌ GLM API failed: {e}")
            import traceback
            traceback.print_exc()
            return {}


def main():
    parser = argparse.ArgumentParser(description='批量多模态论文评分')
    parser.add_argument('--input', default='papers', help='论文目录')
    parser.add_argument('--output', default='scoring_results/multimodal_scores.json', help='输出文件')
    parser.add_argument('--mapping', default='scoring_results/paper_category_mapping.json', help='类别映射文件')
    parser.add_argument('--batch-size', type=int, default=4, help='批次大小')
    parser.add_argument('--max-images', type=int, default=3, help='每篇论文最多提取图片数')
    parser.add_argument('--use-glm4v', action='store_true', help='使用GLM-4V分析图片（需要API）')
    parser.add_argument('--mock', action='store_true', help='Mock模式（不调用API）')
    parser.add_argument('--categories', nargs='+', help='只处理指定类别')
    parser.add_argument('--delay', type=int, default=3, help='批次间延迟（秒）')

    args = parser.parse_args()

    print("="*80)
    print("🎨 Batch Multimodal Paper Scoring")
    print("="*80)
    print(f"Mode: {'MOCK' if args.mock else 'REAL GLM API'}")
    print(f"GLM-4V Visual Analysis: {'ENABLED' if args.use_glm4v else 'DISABLED'}")
    print(f"Max Images per Paper: {args.max_images}")
    print("="*80)

    # 加载类别映射
    with open(args.mapping, 'r') as f:
        category_mapping = json.load(f)['categories']

    # 过滤类别
    if args.categories:
        category_mapping = {k: v for k, v in category_mapping.items() if k in args.categories}

    print(f"\n📋 Processing {len(category_mapping)} categories")

    all_scores = {}

    # 按类别处理
    for category, paper_files in category_mapping.items():
        print(f"\n{'='*80}")
        print(f"📁 Category: {category} ({len(paper_files)} papers)")
        print(f"{'='*80}")

        # 分批处理
        num_batches = (len(paper_files) + args.batch_size - 1) // args.batch_size

        for batch_idx in range(num_batches):
            start_idx = batch_idx * args.batch_size
            end_idx = min(start_idx + args.batch_size, len(paper_files))
            batch_files = paper_files[start_idx:end_idx]

            print(f"\n[Batch {batch_idx + 1}/{num_batches}] Processing {len(batch_files)} papers...")

            # 提取多模态特征
            batch_features = []
            for filename in batch_files:
                pdf_path = f"{args.input}/{filename}"
                print(f"  📄 {filename}")

                try:
                    features = extract_multimodal_features(
                        pdf_path,
                        extract_images=True,
                        max_images=args.max_images,
                        use_glm4v=args.use_glm4v
                    )

                    batch_features.append(features)

                    # 显示提取结果
                    num_figs = len(features.get('figures', []))
                    visual_status = "✅ Visual analysis" if features.get('visual_analysis') else "📝 Text only"
                    print(f"      {visual_status} | {num_figs} figures extracted")

                except Exception as e:
                    print(f"      ❌ Failed: {e}")

            if not batch_features:
                print("  ⚠️  No papers extracted, skipping batch")
                continue

            # 评分
            batch_scores = score_batch_multimodal(
                papers=batch_features,
                category=category,
                use_mock=args.mock
            )

            all_scores.update(batch_scores)

            print(f"  ✅ Batch complete: {len(batch_scores)} papers scored")

            # 延迟
            if batch_idx < num_batches - 1:
                print(f"  ⏳ Waiting {args.delay}s...")
                time.sleep(args.delay)

        print(f"\n✅ Category {category} complete: {len([s for s in all_scores if s in paper_files])} papers")

    # 保存结果
    print(f"\n{'='*80}")
    print("💾 Saving Results")
    print(f"{'='*80}")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_scores, f, ensure_ascii=False, indent=2)

    print(f"✅ Saved {len(all_scores)} papers to {output_path}")

    # 统计
    scores = [v['score'] for v in all_scores.values()]
    visual_enhanced = sum(1 for v in all_scores.values() if v['detail'].get('visual_enhanced'))

    print(f"\n📊 Summary Statistics:")
    print(f"   Total papers: {len(scores)}")
    print(f"   Visual enhanced: {visual_enhanced} ({visual_enhanced/len(scores)*100:.1f}%)")
    print(f"   Score range: {min(scores)}-{max(scores)}")
    print(f"   Average: {sum(scores)/len(scores):.1f}")
    print(f"   Papers ≥95: {sum(1 for s in scores if s >= 95)} ({sum(1 for s in scores if s >= 95)/len(scores)*100:.1f}%)")

    # 按类别统计
    print(f"\n📁 By Category:")
    for category, paper_files in category_mapping.items():
        cat_scores = [all_scores[f]['score'] for f in paper_files if f in all_scores]
        cat_visual = sum(1 for f in paper_files if f in all_scores and all_scores[f]['detail'].get('visual_enhanced'))

        if cat_scores:
            print(f"   {category:12s} - Papers: {len(cat_scores):2d}, Visual: {cat_visual:2d}, "
                  f"Avg: {sum(cat_scores)/len(cat_scores):.1f}, Range: {min(cat_scores)}-{max(cat_scores)}")

    print(f"\n{'='*80}")
    print("✅ Batch Multimodal Scoring Complete!")
    print(f"{'='*80}")


if __name__ == '__main__':
    main()
