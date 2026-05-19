#!/usr/bin/env python3
"""
高质量评分运行脚本

特点：
1. 启用vision模式
2. 使用calibration数据
3. 分批次运行，确保每批质量
4. 详细日志记录
5. 自动错误恢复
"""

import os
import sys
import json
import logging
import argparse
import asyncio
from pathlib import Path
from datetime import datetime

# 添加backend到Python路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from scoring_v2.main import ScoringPipelineV2

# 先创建logger，在main中配置文件handler
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)


def load_paper_list(papers_dir: str, categories_path: str):
    """加载论文列表"""
    # 加载分类
    with open(categories_path, 'r') as f:
        categories = json.load(f)

    # 获取PDF文件列表
    papers_path = Path(papers_dir)
    pdf_files = list(papers_path.glob("*.pdf"))

    # 按类别分组
    papers_by_category = {}
    for pdf_file in pdf_files:
        paper_id = pdf_file.stem
        category = categories.get(f"{paper_id}.pdf") or categories.get(paper_id)
        if category:
            if category not in papers_by_category:
                papers_by_category[category] = []
            papers_by_category[category].append(paper_id)

    return papers_by_category, categories


def create_batches(papers_by_category: dict, batch_size: int = 8):
    """创建批次

    策略：每批包含同一类别的论文，以便进行有效的pairwise/listwise比较

    Args:
        papers_by_category: 按类别分组的论文
        batch_size: 每批大小

    Returns:
        批次列表
    """
    batches = []

    for category, paper_ids in papers_by_category.items():
        # 对每个类别，创建多个批次
        for i in range(0, len(paper_ids), batch_size):
            batch = {
                'category': category,
                'paper_ids': paper_ids[i:i+batch_size],
                'batch_id': len(batches) + 1
            }
            batches.append(batch)

    logger.info(f"Created {len(batches)} batches from {sum(len(p) for p in papers_by_category.values())} papers")
    return batches


async def run_batch(
    pipeline: ScoringPipelineV2,
    batch: dict,
    papers_dir: str,
    categories: dict,
    calibration_data: dict,
    output_dir: Path
):
    """运行单个批次

    Args:
        pipeline: 评分pipeline
        batch: 批次信息
        papers_dir: 论文目录
        categories: 论文分类
        calibration_data: 校准数据
        output_dir: 输出目录
    """
    batch_id = batch['batch_id']
    category = batch['category']
    paper_ids = batch['paper_ids']

    logger.info(f"\n{'='*80}")
    logger.info(f"Running Batch {batch_id}: {category} - {len(paper_ids)} papers")
    logger.info(f"Papers: {', '.join(paper_ids)}")
    logger.info(f"{'='*80}\n")

    # 准备paper_categories字典（只包含当前批次）
    batch_categories = {pid: category for pid in paper_ids}

    try:
        # 运行pipeline
        results = await pipeline.run(
            paper_ids=paper_ids,
            paper_categories=batch_categories,
            calibration_data=calibration_data,
            gt_data=None  # 不需要GT data（已经在calibration中使用）
        )

        # 保存批次结果
        batch_output = output_dir / f"batch_{batch_id:02d}_{category}.json"
        with open(batch_output, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)

        logger.info(f"✅ Batch {batch_id} completed successfully")
        logger.info(f"   Output: {batch_output}")

        # 打印top 3
        if 'final_ranking' in results:
            logger.info(f"   Top 3 papers in batch:")
            for i, item in enumerate(results['final_ranking'][:3], 1):
                logger.info(f"     {i}. {item['id']} - Score: {item['score']:.2f}")

        return True, results

    except Exception as e:
        logger.error(f"❌ Batch {batch_id} failed: {e}", exc_info=True)
        return False, None


async def merge_batch_results(batch_results: list, output_path: Path):
    """合并批次结果

    Args:
        batch_results: 批次结果列表
        output_path: 输出文件路径
    """
    logger.info("\n" + "="*80)
    logger.info("Merging batch results...")
    logger.info("="*80)

    # 收集所有论文的最终分数
    all_papers = {}
    for success, result in batch_results:
        if success and result and 'final_ranking' in result:
            for item in result['final_ranking']:
                all_papers[item['id']] = item

    # 按分数排序
    sorted_papers = sorted(
        all_papers.values(),
        key=lambda x: x['score'],
        reverse=True
    )

    # 构建最终输出格式（兼容V1格式）
    final_output = {}
    for rank, paper in enumerate(sorted_papers, 1):
        paper_id = paper['id']
        final_output[f"{paper_id}.pdf"] = {
            'score': int(paper['score'] * 20),  # 转换为0-100分制
            'rank': rank,
            'detail': {
                'total_score': int(paper['score'] * 20),
                'dimensions': paper.get('dimensions', {}),
                'category': paper.get('category', 'unknown'),
                'summary': paper.get('takeaway', ''),
                'v2_raw_score': paper['score']
            }
        }

    # 保存
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(final_output, f, indent=2, ensure_ascii=False)

    logger.info(f"✅ Merged results saved to: {output_path}")
    logger.info(f"   Total papers: {len(sorted_papers)}")
    logger.info(f"   Score range: {sorted_papers[-1]['score']:.2f} - {sorted_papers[0]['score']:.2f}")

    # 打印Top 10
    logger.info("\nTop 10 papers overall:")
    for i, paper in enumerate(sorted_papers[:10], 1):
        logger.info(f"  {i:2d}. [{paper.get('category', 'N/A')}] {paper['id']} - Score: {paper['score']:.2f}")

    return final_output


async def main():
    parser = argparse.ArgumentParser(description='Run high-quality scoring with vision and calibration')

    parser.add_argument('--papers_dir', type=str, required=True, help='Papers directory')
    parser.add_argument('--categories', type=str, required=True, help='Paper categories JSON')
    parser.add_argument('--calibration', type=str, default='backend/scoring_v2/data/calibration_data.json',
                        help='Calibration data JSON')
    parser.add_argument('--output_dir', type=str, default='backend/scoring_v2/output/high_quality_run',
                        help='Output directory')
    parser.add_argument('--batch_size', type=int, default=8, help='Batch size (default: 8)')
    parser.add_argument('--use_vision', action='store_true', default=False, help='Enable vision mode')

    args = parser.parse_args()

    # 创建输出目录
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 配置文件日志
    file_handler = logging.FileHandler(output_dir / 'run.log', encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logging.getLogger().addHandler(file_handler)

    # 记录开始时间
    start_time = datetime.now()
    logger.info("\n" + "="*80)
    logger.info("HIGH-QUALITY SCORING RUN")
    logger.info(f"Start time: {start_time}")
    logger.info("="*80)
    logger.info(f"Papers directory: {args.papers_dir}")
    logger.info(f"Categories file: {args.categories}")
    logger.info(f"Calibration data: {args.calibration}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Batch size: {args.batch_size}")
    logger.info(f"Vision mode: {args.use_vision}")
    logger.info("="*80 + "\n")

    # 加载calibration数据
    with open(args.calibration, 'r', encoding='utf-8') as f:
        calibration_data = json.load(f)
    logger.info(f"Loaded calibration data for {len(calibration_data)} categories")

    # 加载论文列表
    papers_by_category, categories = load_paper_list(args.papers_dir, args.categories)
    logger.info(f"Loaded {sum(len(p) for p in papers_by_category.values())} papers across {len(papers_by_category)} categories")

    # 创建批次
    batches = create_batches(papers_by_category, args.batch_size)

    # 初始化pipeline
    pipeline = ScoringPipelineV2(
        papers_dir=args.papers_dir,
        use_vision=args.use_vision
    )

    # 运行所有批次
    batch_results = []
    for batch in batches:
        success, result = await run_batch(
            pipeline,
            batch,
            args.papers_dir,
            categories,
            calibration_data,
            output_dir
        )
        batch_results.append((success, result))

        # 短暂暂停以避免API限流
        await asyncio.sleep(2)

    # 统计成功率
    successful = sum(1 for s, _ in batch_results if s)
    logger.info(f"\n{'='*80}")
    logger.info(f"Batch execution summary: {successful}/{len(batches)} successful")
    logger.info(f"{'='*80}\n")

    # 合并结果
    final_output_path = output_dir.parent.parent / "glm_ranking_v2_high_quality.json"
    final_output = await merge_batch_results(batch_results, final_output_path)

    # 生成文本报告
    report_path = output_dir.parent.parent / "ranking_v2_high_quality.txt"
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("="*80 + "\n")
        f.write("Paper Ranking (V2 High-Quality Run)\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*80 + "\n\n")

        sorted_papers = sorted(
            final_output.items(),
            key=lambda x: x[1]['score'],
            reverse=True
        )

        for rank, (paper_id, data) in enumerate(sorted_papers, 1):
            paper_id_clean = paper_id.replace('.pdf', '')
            category = data['detail'].get('category', 'unknown')
            score = data['detail'].get('v2_raw_score', 0)
            summary = data['detail'].get('summary', '')

            f.write(f"{rank}. [{category}] {paper_id_clean}\n")
            f.write(f"   Score: {score:.2f}/5.0\n")
            if summary:
                f.write(f"   {summary}\n")
            f.write("\n")

    logger.info(f"✅ Text report saved to: {report_path}")

    # 记录结束时间
    end_time = datetime.now()
    duration = end_time - start_time
    logger.info("\n" + "="*80)
    logger.info("RUN COMPLETED")
    logger.info(f"End time: {end_time}")
    logger.info(f"Duration: {duration}")
    logger.info(f"Results: {final_output_path}")
    logger.info("="*80)


if __name__ == "__main__":
    asyncio.run(main())
