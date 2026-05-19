"""
基于ImprovedGLMScorerV2的论文评分系统主程序（测试版本 - 仅评分每个类别前3篇）
"""
import os
import json
import logging
from collections import defaultdict
from improved_glm_scorer_v2 import ImprovedGLMScorerV2
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scoring_test.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def load_papers_metadata(metadata_file: str) -> dict:
    """加载论文元数据"""
    logger.info(f"加载论文元数据: {metadata_file}")
    with open(metadata_file, 'r', encoding='utf-8') as f:
        metadata = json.load(f)
    logger.info(f"成功加载 {len(metadata)} 篇论文的元数据")
    return metadata


def group_papers_by_category(papers_metadata: dict, max_per_category: int = 3) -> dict:
    """按类别分组论文（每个类别最多取max_per_category篇）"""
    grouped = defaultdict(list)

    for arxiv_id, paper_data in papers_metadata.items():
        category = paper_data.get('category', 'unknown')

        # 准备论文数据格式
        paper = {
            'arxiv_id': arxiv_id,
            'id': arxiv_id,
            'title': paper_data.get('title', ''),
            'abstract': paper_data.get('abstract', ''),
            'hooks': ''  # 可选：添加关键信息摘录
        }

        # 只取每个类别的前max_per_category篇
        if len(grouped[category]) < max_per_category:
            grouped[category].append(paper)

    logger.info(f"论文按类别分组完成（每类最多{max_per_category}篇）:")
    for category, papers in grouped.items():
        logger.info(f"  {category}: {len(papers)} 篇")

    return dict(grouped)


def save_results(results: dict, output_file: str):
    """保存评分结果"""
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    logger.info(f"评分结果已保存到: {output_file}")


def generate_ranking_report(results: dict, output_file: str):
    """生成排名报告"""
    # 按全局排名排序
    ranked_papers = []
    for paper_id, data in results.items():
        ranked_papers.append({
            'paper_id': paper_id,
            'global_rank': data.get('global_rank', 999),
            'aligned_score': data.get('aligned_score', 0),
            'final_score': data.get('final_score', 0),
            'category': data.get('category', 'unknown'),
            'takeaway': data.get('takeaway', '')
        })

    ranked_papers.sort(key=lambda x: x['global_rank'])

    # 生成文本报告
    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("论文评分与排名报告（测试版本）")
    report_lines.append("=" * 80)
    report_lines.append(f"\n总计: {len(ranked_papers)} 篇论文\n")

    for paper in ranked_papers:
        report_lines.append(f"#{paper['global_rank']:02d} | {paper['paper_id']}")
        report_lines.append(f"    类别: {paper['category']}")
        report_lines.append(f"    对齐分数: {paper['aligned_score']:.3f}")
        report_lines.append(f"    最终分数: {paper['final_score']:.3f}")
        report_lines.append(f"    要点: {paper['takeaway']}")
        report_lines.append("")

    report_lines.append("=" * 80)

    report_text = "\n".join(report_lines)

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(report_text)

    logger.info(f"排名报告已保存到: {output_file}")

    # 同时打印到控制台
    print("\n" + report_text)


def main():
    """主程序"""
    logger.info("=" * 80)
    logger.info("基于ImprovedGLMScorerV2的论文评分系统（测试版本）")
    logger.info("=" * 80)

    # 配置
    metadata_file = "papers_metadata.json"
    output_json = "scoring_results_test.json"
    output_report = "scoring_report_test.txt"

    # 检查API密钥
    api_key = os.getenv("ZHIPU_API_KEY")
    if not api_key:
        logger.error("错误: 未设置ZHIPU_API_KEY环境变量")
        logger.error("请在.env文件中设置: ZHIPU_API_KEY=your_api_key")
        return

    # 加载论文元数据
    papers_metadata = load_papers_metadata(metadata_file)

    # 按类别分组（每类最多3篇）
    papers_by_category = group_papers_by_category(papers_metadata, max_per_category=3)

    # 初始化评分器
    logger.info("\n初始化ImprovedGLMScorerV2...")
    scorer = ImprovedGLMScorerV2(
        api_key=api_key,
        default_model="glm-4"
    )

    # 执行评分
    logger.info("\n开始评分...")
    logger.info("=" * 80)

    try:
        results = scorer.batch_rank_by_category(
            papers_by_category=papers_by_category,
            use_pairwise=True,  # 使用成对比较+BTL聚合
            max_pairs_per_category=10,  # 限制成对比较次数（测试）
            delay=1.5  # API调用间隔（秒）
        )

        # 保存结果
        save_results(results, output_json)

        # 生成排名报告
        generate_ranking_report(results, output_report)

        logger.info("\n" + "=" * 80)
        logger.info("评分完成！")
        logger.info("=" * 80)

    except Exception as e:
        logger.error(f"评分过程中出错: {e}", exc_info=True)


if __name__ == "__main__":
    main()
