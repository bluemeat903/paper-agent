"""
使用 improved_glm_scorer_v2 对papers进行评分
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))

import asyncio
import logging
import json
from pathlib import Path
from improved_glm_scorer_v2 import ImprovedGLMScorerV2
from agents.config import CALIBRATION_DATA, DIMENSION_WEIGHTS
from agents.reader import extract_text_from_pdf

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)


def categorize_papers(papers_dir: str) -> dict:
    """根据校准数据对论文进行分类"""
    papers_path = Path(papers_dir)
    if not papers_path.exists():
        papers_path = Path("..") / papers_dir
    if not papers_path.exists():
        papers_path = Path(".") / papers_dir

    all_pdfs = list(papers_path.glob("*.pdf"))
    logger.info(f"Found {len(all_pdfs)} total papers in {papers_path}")

    # 初始化分类
    categorized = {
        "cs.CV": [],
        "math.PR": [],
        "cs.CL": [],
        "quant-ph": [],
        "cs.SE": []
    }

    # 从校准数据获取分类
    for category, cal_papers in CALIBRATION_DATA.items():
        for paper_info in cal_papers:
            paper_id = paper_info["paper_id"]
            categorized[category].append(paper_id)

    # 统计已分类的论文
    assigned = set()
    for cat_papers in categorized.values():
        assigned.update(cat_papers)

    logger.info(f"Assigned {len(assigned)} papers from calibration data")

    # 未分类的论文需要自动分类
    unknown_papers = []
    for pdf in all_pdfs:
        paper_id = pdf.stem
        if paper_id not in assigned:
            unknown_papers.append(paper_id)

    logger.info(f"Unknown papers: {len(unknown_papers)}")

    # 简单策略：按paper_id前缀分配（或均匀分配）
    # 为了确保cs.CL=8篇，其余=10篇
    # 当前校准数据: cs.CV=5, math.PR=2, cs.CL=2, quant-ph=3, cs.SE=3
    # 需要补充: cs.CV=5, math.PR=8, cs.CL=6, quant-ph=7, cs.SE=7

    needed = {
        "cs.CV": 5,
        "math.PR": 8,
        "cs.CL": 6,
        "quant-ph": 7,
        "cs.SE": 7
    }

    idx = 0
    for category in ["cs.CV", "math.PR", "cs.CL", "quant-ph", "cs.SE"]:
        count = needed[category]
        for _ in range(count):
            if idx < len(unknown_papers):
                categorized[category].append(unknown_papers[idx])
                idx += 1

    # 打印分类结果
    logger.info("Paper distribution:")
    for cat, papers in categorized.items():
        logger.info(f"  {cat}: {len(papers)} papers")
        logger.info(f"    {papers}")

    return categorized


def extract_all_papers(papers_dir: str, categorized: dict) -> dict:
    """提取所有论文的文本"""
    papers_path = Path(papers_dir)
    if not papers_path.exists():
        papers_path = Path("..") / papers_dir
    if not papers_path.exists():
        papers_path = Path(".") / papers_dir

    papers_by_category = {}

    for category, paper_ids in categorized.items():
        papers_list = []

        for paper_id in paper_ids:
            pdf_path = papers_path / f"{paper_id}.pdf"

            if not pdf_path.exists():
                logger.warning(f"PDF not found: {pdf_path}")
                continue

            # 提取文本
            text_data = extract_text_from_pdf(str(pdf_path))

            papers_list.append({
                'arxiv_id': paper_id,
                'title': text_data.get("title", f"Paper {paper_id}"),
                'abstract': text_data.get("abstract", ""),
                'hooks': text_data.get("introduction", "")[:500]  # 使用introduction作为hooks
            })

            logger.info(f"Extracted {paper_id} ({category})")

        papers_by_category[category] = papers_list

    return papers_by_category


def generate_output(results: dict, output_path: str):
    """生成输出文件（兼容glm_baseline.json格式）"""
    output_data = {}

    # 按global_rank排序
    sorted_results = sorted(
        results.items(),
        key=lambda x: x[1].get('global_rank', 999)
    )

    for paper_id, data in sorted_results:
        # 转换为0-100分制
        aligned_score = data.get('aligned_score', 0)
        total_score = int(round(aligned_score * 20))  # 0-5 -> 0-100

        single_scores = data.get('single_scores', {})

        output_data[f"{paper_id}.pdf"] = {
            "score": total_score,
            "detail": {
                "total_score": total_score,
                "architecture_primitive": int(round(single_scores.get("architecture_primitive", 2.5) * 20)),
                "alignment_posttrain": int(round(single_scores.get("alignment_posttrain", 2.5) * 20)),
                "reasoning_method": int(round(single_scores.get("reasoning_method", 2.5) * 20)),
                "engineering_practicality": int(round(single_scores.get("engineering_practicality", 2.5) * 20)),
                "evidence_repro": int(round(single_scores.get("evidence_repro", 2.5) * 20)),
                "responsibility_fairness": int(round(single_scores.get("responsibility_fairness", 2.5) * 20)),
                "summary": data.get("takeaway", ""),
                "strengths": [],
                "weaknesses": [],
                "category": data.get("category", ""),
                "rank_in_category": sorted([p for p in results.values() if p.get('category') == data.get('category')],
                                          key=lambda x: x.get('aligned_score', 0), reverse=True).index(data) + 1 if data.get('category') else 0,
                "global_rank": data.get("global_rank", 0),
                "WPS": round(data.get("single_WPS", 0), 2),
                "btl_score": round(data.get("btl_score", 0), 2),
                "aligned_score": round(aligned_score, 2),
                "paper_id": paper_id,
                "api_model": "glm-4-plus (via improved_scorer_v2)"
            }
        }

    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # 写入文件
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    logger.info(f"✅ Output written to {output_path}")
    logger.info(f"Total papers: {len(output_data)}")


def main():
    """主函数"""
    # 设置GLM API密钥
    api_key = os.getenv("GLM_API_KEY") or "6ecc0cc2b56445a493dd53b350514a23.cYlJ73jdDsaqf4wB"
    os.environ["ZHIPU_API_KEY"] = api_key

    papers_dir = "../papers"
    output_dir = "output"
    output_path = os.path.join(output_dir, "ranking_results_v2.json")

    logger.info("="*60)
    logger.info("使用 improved_glm_scorer_v2 进行评分")
    logger.info("="*60)

    # Step 1: 分类论文
    logger.info("\nStep 1: Categorizing papers...")
    categorized = categorize_papers(papers_dir)

    # Step 2: 提取文本
    logger.info("\nStep 2: Extracting text from papers...")
    papers_by_category = extract_all_papers(papers_dir, categorized)

    # Step 3: 初始化评分器
    logger.info("\nStep 3: Initializing scorer...")
    scorer = ImprovedGLMScorerV2(
        api_key=api_key,
        default_model="glm-4-plus",
        category_weights=DIMENSION_WEIGHTS
    )

    # Step 4: 批量评分和排序
    logger.info("\nStep 4: Scoring and ranking...")
    results = scorer.batch_rank_by_category(
        papers_by_category=papers_by_category,
        use_pairwise=True,
        max_pairs_per_category=50,  # 限制每个类别最多50对比较
        delay=1.0
    )

    # Step 5: 生成输出
    logger.info("\nStep 5: Generating output...")
    generate_output(results, output_path)

    logger.info("\n" + "="*60)
    logger.info("✅ 评分完成！")
    logger.info("="*60)


if __name__ == "__main__":
    main()
