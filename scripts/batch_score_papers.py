#!/usr/bin/env python3
"""
批量评分脚本 - 使用新的多体系评分系统

用法：
    python3 scripts/batch_score_papers.py --input papers/ --output my_score.json
"""
import sys
import os
import json
import asyncio
from pathlib import Path
from typing import List, Dict

# 添加backend到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from scoring.pdf_ingest import get_pdf_parser
from scoring.category import identify_category
from scoring.calibrator import get_calibrator
from scoring.agents import get_scoring_agent
from scoring.llm_client import get_scoring_glm_client
from scoring.schemas import ScoringInput, PaperIn, PaperSections, PaperSignals
from settings import get_settings

settings = get_settings()


async def extract_pdf_metadata(pdf_path: str) -> Dict:
    """
    提取PDF元数据

    Args:
        pdf_path: PDF文件路径

    Returns:
        包含title、abstract、sections的字典
    """
    parser = get_pdf_parser()

    try:
        title, abstract, sections = parser.extract_sections(pdf_path)

        # 从文件名提取ID
        filename = Path(pdf_path).name
        paper_id = filename.replace('.pdf', '')

        return {
            "filename": filename,
            "id": paper_id,
            "title": title or f"Paper {paper_id}",
            "abstract": abstract or "Abstract not available",
            "sections": sections
        }
    except Exception as e:
        print(f"Error extracting {pdf_path}: {e}")
        filename = Path(pdf_path).name
        paper_id = filename.replace('.pdf', '')

        # 返回基本信息
        return {
            "filename": filename,
            "id": paper_id,
            "title": f"Paper {paper_id}",
            "abstract": "Extraction failed",
            "sections": None
        }


async def score_batch(
    papers: List[Dict],
    category: str = "cs.CV"
) -> Dict:
    """
    批量评分（最多4篇）

    Args:
        papers: 论文元数据列表
        category: 类别

    Returns:
        评分结果字典
    """
    if len(papers) > 4:
        raise ValueError(f"Batch size {len(papers)} exceeds limit of 4")

    # 构造PaperIn对象
    paper_ins = []
    for p in papers:
        sections = None
        if p.get("sections"):
            sections = PaperSections(
                intro=p["sections"].intro if p["sections"] else None,
                method=p["sections"].method if p["sections"] else None,
                experiments=p["sections"].experiments if p["sections"] else None,
                theory=p["sections"].theory if p["sections"] else None
            )

        paper_in = PaperIn(
            filename=p["filename"],
            id=p["id"],
            title=p.get("title"),
            abstract=p.get("abstract"),
            sections=sections,
            signals=None  # 可以添加信号检测逻辑
        )
        paper_ins.append(paper_in)

    # 构造ScoringInput
    scoring_input = ScoringInput(
        mode="SCORE",
        category=category,
        papers=paper_ins
    )

    # 调用GLM评分
    client = get_scoring_glm_client(settings.glm_api_key)

    try:
        glm_response = await client.score(scoring_input)

        # 应用三体系与校准
        agent = get_scoring_agent()
        calibrator = get_calibrator()

        result = {}
        for paper_in in paper_ins:
            filename = paper_in.filename
            if filename not in glm_response:
                print(f"Warning: Missing score for {filename}")
                continue

            paper_data = glm_response[filename]
            detail = paper_data.get("detail", {})

            # 提取五维度分数
            dimension_scores = {
                "innovation": detail.get("innovation_score", 0),
                "technical_depth": detail.get("technical_depth_score", 0),
                "practical_value": detail.get("practical_value_score", 0),
                "experiments": detail.get("experiments_score", 0),
                "writing": detail.get("writing_score", 0)
            }

            # 计算三体系分数
            systems = agent.calculate_systems(dimension_scores, None)

            # 校准
            calibrated, confidence = calibrator.calibrate(
                consensus_raw=systems["consensus_raw"],
                category=category,
                signals=None,
                paper_id=paper_in.id
            )

            # 更新detail
            detail["systems"] = {
                "A_total": systems["A_total"],
                "B_total": systems["B_total"],
                "C_total": systems["C_total"],
                "consensus_raw": systems["consensus_raw"],
                "calibrated": calibrated
            }
            detail["total_score"] = calibrated

            if "confidence" not in detail:
                detail["confidence"] = confidence

            result[filename] = {
                "score": calibrated,
                "detail": detail
            }

        return result

    except Exception as e:
        print(f"Error scoring batch: {e}")
        raise


async def main():
    import argparse

    parser = argparse.ArgumentParser(description="批量评分PDF文件")
    parser.add_argument("--input", required=True, help="输入目录（包含PDF文件）")
    parser.add_argument("--output", default="my_score.json", help="输出JSON文件")
    parser.add_argument("--category", default="cs.CV", help="论文类别")
    parser.add_argument("--batch-size", type=int, default=4, help="批次大小（最多4）")
    parser.add_argument("--delay", type=int, default=3, help="批次间延迟（秒）")

    args = parser.parse_args()

    # 检查输入目录
    input_dir = Path(args.input)
    if not input_dir.exists():
        print(f"Error: Input directory {input_dir} does not exist")
        return

    # 获取所有PDF文件
    pdf_files = sorted(input_dir.glob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files")

    if len(pdf_files) == 0:
        print("No PDF files found")
        return

    # 步骤1: 提取所有PDF元数据
    print("\n=== Step 1: Extracting PDF metadata ===")
    papers_metadata = []
    for i, pdf_path in enumerate(pdf_files, 1):
        print(f"[{i}/{len(pdf_files)}] Extracting {pdf_path.name}...")
        metadata = await extract_pdf_metadata(str(pdf_path))
        papers_metadata.append(metadata)

    print(f"Extracted metadata for {len(papers_metadata)} papers")

    # 步骤2: 分批评分
    print(f"\n=== Step 2: Scoring in batches (size={args.batch_size}) ===")
    batch_size = min(args.batch_size, 4)  # 最多4篇
    all_scores = {}

    for i in range(0, len(papers_metadata), batch_size):
        batch = papers_metadata[i:i+batch_size]
        batch_num = i // batch_size + 1
        total_batches = (len(papers_metadata) + batch_size - 1) // batch_size

        print(f"\n[Batch {batch_num}/{total_batches}] Scoring {len(batch)} papers...")
        for p in batch:
            print(f"  - {p['filename']}")

        try:
            batch_scores = await score_batch(batch, args.category)
            all_scores.update(batch_scores)

            print(f"✓ Batch {batch_num} completed: {len(batch_scores)} papers scored")

            # 批次间延迟（避免速率限制）
            if i + batch_size < len(papers_metadata):
                print(f"Waiting {args.delay}s before next batch...")
                await asyncio.sleep(args.delay)

        except Exception as e:
            print(f"✗ Batch {batch_num} failed: {e}")
            # 继续下一批
            continue

    # 步骤3: 保存结果
    print(f"\n=== Step 3: Saving results to {args.output} ===")
    output_path = Path(args.output)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(all_scores, f, ensure_ascii=False, indent=2)

    print(f"✓ Results saved to {output_path}")
    print(f"\nSummary:")
    print(f"  Total papers: {len(pdf_files)}")
    print(f"  Successfully scored: {len(all_scores)}")
    print(f"  Failed: {len(pdf_files) - len(all_scores)}")

    # 统计
    if all_scores:
        scores = [s["score"] for s in all_scores.values()]
        print(f"\nScore statistics:")
        print(f"  Average: {sum(scores) / len(scores):.1f}")
        print(f"  Min: {min(scores)}")
        print(f"  Max: {max(scores)}")


if __name__ == "__main__":
    asyncio.run(main())
