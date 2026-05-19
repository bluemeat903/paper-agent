#!/usr/bin/env python3
"""
多模态论文评分 - 结合文本+图表的深度理解

流程：
1. 提取PDF文本（title, abstract, sections）
2. 提取PDF图表（figures, tables）
3. 用GLM-4V分析图表
4. 融合文本+视觉信息，用v5 prompt评分
"""

import json
import sys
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
    max_images: int = 3
) -> Dict:
    """
    提取论文的多模态特征

    Args:
        pdf_path: PDF路径
        extract_images: 是否提取图片
        max_images: 最多提取图片数

    Returns:
        多模态特征字典
    """
    print(f"📄 Processing: {Path(pdf_path).name}")

    # 1. 提取文本
    parser = PDFParser()
    title, abstract, sections, arxiv_cat = parser.extract_sections(pdf_path)

    features = {
        'filename': Path(pdf_path).name,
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
        print(f"  🖼️  Extracting figures...")
        try:
            # 创建临时目录
            temp_dir = tempfile.mkdtemp(prefix=f"figures_{Path(pdf_path).stem}_")

            figure_paths = extract_paper_figures(
                pdf_path,
                max_figures=max_images,
                output_dir=temp_dir
            )

            features['figures'] = figure_paths
            print(f"  ✅ Extracted {len(figure_paths)} figures")

        except Exception as e:
            print(f"  ⚠️  Figure extraction failed: {e}")
            features['figures'] = []

    # 3. 用GLM-4V分析图表
    if features['figures']:
        print(f"  🔍 Analyzing figures with GLM-4V...")
        try:
            glm4v = get_glm4v_client()  # 默认使用免费的glm-4v-flash

            visual_analysis = glm4v.analyze_paper_figures(
                figure_paths=features['figures'],
                paper_title=features['title'],
                paper_abstract=features['abstract'][:500]
            )

            features['visual_analysis'] = visual_analysis
            print(f"  ✅ Visual analysis complete")
            print(f"     Technical depth: {visual_analysis.get('technical_depth', 'N/A')}")
            print(f"     Experiment quality: {visual_analysis.get('experiment_quality', 'N/A')}")

        except Exception as e:
            print(f"  ⚠️  Visual analysis failed: {e}")
            features['visual_analysis'] = None

    return features


def format_multimodal_content(features: Dict) -> str:
    """
    格式化多模态内容供prompt使用

    Args:
        features: 多模态特征

    Returns:
        格式化的文本
    """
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
### 📊 Visual Analysis (from GLM-4V)

**Overall Assessment**: {visual.get('overall_analysis', 'N/A')}

**Technical Depth**: {visual.get('technical_depth', 'unknown')}

**Innovation Signals**: {', '.join(visual.get('innovation_signals', []))}

**Experiment Quality**: {visual.get('experiment_quality', 'unknown')}

**Key Findings from Figures**: {', '.join(visual.get('key_findings', []))}

💡 This visual evidence should be factored into:
- Technical Depth Score (if figures show complex architectures/math)
- Experiments Score (if results show comprehensive evaluation)
- Innovation Score (if figures reveal novel approaches)
"""

    return content.strip()


def score_with_multimodal(
    papers: List[Dict],
    category: str,
    use_mock: bool = False
) -> Dict:
    """
    使用多模态信息评分

    Args:
        papers: 论文特征列表（已提取multimodal features）
        category: 类别
        use_mock: 是否使用mock评分

    Returns:
        评分结果
    """
    # 格式化论文内容
    papers_content = "\n\n---\n\n".join([
        format_multimodal_content(p) for p in papers
    ])

    # 生成v5 prompt
    prompt = get_anchor_aware_prompt(
        category=category,
        papers=papers,
        papers_content=papers_content
    )

    if use_mock:
        # Mock评分（测试用）
        print("\n⚠️  Using MOCK scoring (replace with real GLM API)")
        scores = {}
        for paper in papers:
            import random
            base_score = {'cs.CV': 88, 'cs.SE': 86, 'cs.CL': 84, 'math.PR': 82, 'quant-ph': 85}.get(category, 80)

            # 如果有视觉分析，根据质量调整分数
            visual = paper.get('visual_analysis')
            if visual:
                if visual.get('technical_depth') == 'high':
                    base_score += 5
                if visual.get('experiment_quality') == 'excellent':
                    base_score += 3

            score = min(96, base_score + random.randint(-8, 8))

            scores[paper['filename']] = {
                'score': score,
                'detail': {
                    'total_score': score,
                    'innovation_score': 24,
                    'technical_depth_score': 22 if visual and visual.get('technical_depth') == 'high' else 18,
                    'practical_value_score': 15,
                    'experiments_score': 14 if visual and visual.get('experiment_quality') in ['excellent', 'good'] else 10,
                    'writing_score': 8,
                    'summary': f"Multimodal evaluation for {paper['filename']}",
                    'strengths': visual.get('innovation_signals', [])[:3] if visual else ['Mock strength'],
                    'weaknesses': ['Mock weakness'],
                    'recommendation': '推荐',
                    'confidence': 'high' if visual else 'medium',
                    'systems': {
                        'A_total': score - 3,
                        'B_total': score - 2,
                        'C_total': score - 5,
                        'consensus_raw': score,
                        'calibrated': score
                    },
                    'visual_enhanced': bool(visual)
                }
            }
        return scores

    else:
        # 真实GLM API调用
        print("\n📞 Calling GLM API with multimodal-enhanced prompt...")
        try:
            from backend.scoring.llm_client import GLMClient
            client = GLMClient()

            # 这里需要GLMClient支持自定义prompt
            # batch_scores = client.call_with_custom_prompt(prompt)

            raise NotImplementedError(
                "Real GLM API call not implemented yet. "
                "Please add call_with_custom_prompt method to GLMClient, "
                "or use --mock mode for testing."
            )

        except Exception as e:
            print(f"❌ GLM API call failed: {e}")
            return {}


def main():
    parser = argparse.ArgumentParser(description='多模态论文评分')
    parser.add_argument('--pdf', required=True, help='PDF文件路径')
    parser.add_argument('--category', default='cs.CV', help='论文类别')
    parser.add_argument('--max-images', type=int, default=3, help='最多提取图片数')
    parser.add_argument('--mock', action='store_true', help='使用mock评分')
    parser.add_argument('--output', default='multimodal_score.json', help='输出文件')

    args = parser.parse_args()

    print("="*80)
    print("🎨 Multimodal Paper Scoring (Text + Vision)")
    print("="*80)

    # 提取多模态特征
    features = extract_multimodal_features(
        args.pdf,
        extract_images=True,
        max_images=args.max_images
    )

    # 评分
    scores = score_with_multimodal(
        papers=[features],
        category=args.category,
        use_mock=args.mock
    )

    # 保存结果
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(scores, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Results saved to: {output_path}")

    # 显示结果
    if scores:
        for filename, result in scores.items():
            print(f"\n📊 {filename}")
            print(f"   Score: {result['score']}")
            print(f"   Visual Enhanced: {result['detail'].get('visual_enhanced', False)}")
            if result['detail'].get('visual_enhanced'):
                print(f"   Innovation Signals: {', '.join(result['detail']['strengths'][:3])}")


if __name__ == '__main__':
    main()
