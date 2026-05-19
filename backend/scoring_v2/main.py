"""
Main Pipeline for V2 Scoring System

完整流水线：
1. 数据预处理（PDF阅读）
2. 规则库构建（离线，基于校准数据）
3. 单篇评分
4. 成对/小组比较
5. BTL/PL聚合
6. 校准
7. 输出结果
"""

import asyncio
import logging
import json
from pathlib import Path
from typing import Dict, List
import numpy as np
import sys
import os
from tqdm.asyncio import tqdm

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from agents.reader import PDFReader
from agents.rubric_builder import RubricBuilder
from agents.single_scorer import SingleScorer
from agents.pairwise_referee import PairwiseReferee
from agents.listwise_referee import ListwiseReferee
from agents.rank_aggregator import RankAggregator
from agents.calibrator import Calibrator
from agents.writer import ResultWriter

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ScoringPipelineV2:
    """
    V2评分系统主流水线
    """

    def __init__(
        self,
        papers_dir: str,
        rubrics_dir: str = None,
        output_dir: str = None,
        use_vision: bool = True
    ):
        """
        Args:
            papers_dir: 论文PDF目录
            rubrics_dir: 规则库目录
            output_dir: 输出目录
            use_vision: 是否使用视觉模型
        """
        self.papers_dir = Path(papers_dir)
        self.use_vision = use_vision

        # 初始化各组件
        self.reader = PDFReader(max_pages=20, max_images=5)
        self.rubric_builder = RubricBuilder(rubrics_dir)
        self.rank_aggregator = RankAggregator()
        self.writer = ResultWriter(output_dir)

        # 存储中间结果
        self.rubrics = {}
        self.paper_data = {}
        self.single_scores = {}
        self.pairwise_results = {}
        self.category_papers = {}

    async def run(
        self,
        paper_ids: List[str],
        paper_categories: Dict[str, str],
        calibration_data: Dict[str, List[str]] = None,
        gt_data: List[Dict] = None
    ):
        """
        运行完整流水线

        Args:
            paper_ids: 论文ID列表
            paper_categories: 论文类别映射 {paper_id: category}
            calibration_data: 校准数据（匿名化理由） {category: [justifications]}
            gt_data: GT数据（用于校准） [{id, rank, category}]
        """
        logger.info(f"Starting V2 scoring pipeline for {len(paper_ids)} papers")

        # Step 1: 构建规则库（如果提供了校准数据）
        if calibration_data:
            await self._build_rubrics(calibration_data)
        else:
            # 使用默认规则库
            self._load_rubrics(set(paper_categories.values()))

        # Step 2: 读取所有论文
        await self._read_papers(paper_ids, paper_categories)

        # Step 3: 单篇评分
        await self._score_all_papers()

        # Step 4: 按子类分组
        self._group_by_category(paper_categories)

        # Step 5: 子类内成对比较 + 小组排序
        await self._compare_within_categories()

        # Step 6: BTL聚合 + 融合
        self._aggregate_rankings()

        # Step 7: 子类内强制分散
        self._enforce_dispersion()

        # Step 8: 跨类对齐
        self._cross_category_align()

        # Step 9: 校准（如果有GT）
        if gt_data:
            await self._calibrate(gt_data)

        # Step 10: 生成最终结果
        results = self._generate_final_results()

        # Step 11: 写入输出
        output_path = self.writer.write_results(results, 'glm_ranking_v2.json')
        ranking_path = self.writer.write_ranking(results, 'ranking_v2.txt')

        logger.info(f"Pipeline completed. Results: {output_path}, Ranking: {ranking_path}")

        return results

    async def _build_rubrics(self, calibration_data: Dict[str, List[str]]):
        """构建规则库"""
        logger.info("Building rubrics from calibration data...")
        self.rubrics = await self.rubric_builder.build_all_rubrics(calibration_data)

    def _load_rubrics(self, categories: set):
        """加载已有规则库"""
        logger.info("Loading existing rubrics...")
        for category in categories:
            self.rubrics[category] = self.rubric_builder.load_rubric(category)

    async def _read_papers(self, paper_ids: List[str], paper_categories: Dict[str, str]):
        """读取所有论文"""
        logger.info(f"Reading {len(paper_ids)} papers...")

        tasks = []
        for paper_id in paper_ids:
            pdf_path = self.papers_dir / f"{paper_id}.pdf"
            if pdf_path.exists():
                tasks.append(self._read_single_paper(paper_id, pdf_path, paper_categories.get(paper_id)))

        # 并发读取
        await asyncio.gather(*tasks)

        logger.info(f"Read {len(self.paper_data)} papers successfully")

    async def _read_single_paper(self, paper_id: str, pdf_path: Path, category: str):
        """读取单篇论文"""
        try:
            data = self.reader.read_paper(str(pdf_path), use_vision=self.use_vision)
            data['paper_id'] = paper_id
            data['category'] = category
            self.paper_data[paper_id] = data
        except Exception as e:
            logger.error(f"Failed to read {paper_id}: {e}")

    async def _score_all_papers(self):
        """对所有论文进行单篇评分"""
        logger.info("Scoring all papers...")

        tasks = []
        for paper_id, data in self.paper_data.items():
            category = data.get('category')
            if category and category in self.rubrics:
                tasks.append(self._score_single_paper(paper_id, data, category))

        # 并发评分
        await asyncio.gather(*tasks)

        logger.info(f"Scored {len(self.single_scores)} papers")

    async def _score_single_paper(self, paper_id: str, data: Dict, category: str):
        """评分单篇论文"""
        try:
            rubric = self.rubrics[category]
            scorer = SingleScorer(rubric, use_vision=self.use_vision)

            score_result = await scorer.score_single(data, category)
            score_result['paper_id'] = paper_id
            score_result['category'] = category

            self.single_scores[paper_id] = score_result
        except Exception as e:
            logger.error(f"Failed to score {paper_id}: {e}")

    def _group_by_category(self, paper_categories: Dict[str, str]):
        """按子类分组"""
        for paper_id, category in paper_categories.items():
            if category not in self.category_papers:
                self.category_papers[category] = []
            if paper_id in self.single_scores:
                self.category_papers[category].append(paper_id)

        for cat, papers in self.category_papers.items():
            logger.info(f"Category {cat}: {len(papers)} papers")

    async def _compare_within_categories(self):
        """子类内成对比较和小组排序"""
        logger.info("Comparing papers within categories...")

        for category, paper_ids in self.category_papers.items():
            if len(paper_ids) < 2:
                continue

            rubric = self.rubrics.get(category)
            if not rubric:
                continue

            # 成对比较（采样）
            await self._pairwise_comparisons(category, paper_ids, rubric)

            # 小组排序（top-k）
            await self._listwise_ranking(category, paper_ids, rubric)

    async def _pairwise_comparisons(self, category: str, paper_ids: List[str], rubric: Dict):
        """成对比较（组内完全两两对比 - 所有可能的配对）"""
        if category not in self.pairwise_results:
            self.pairwise_results[category] = []

        # 按分数排序
        sorted_ids = sorted(
            paper_ids,
            key=lambda pid: self.single_scores[pid].get('WPS', 0),
            reverse=True
        )

        referee = PairwiseReferee(rubric)

        # 计算所有可能的配对数量 C(n,2) = n*(n-1)/2
        n = len(sorted_ids)
        total_pairs = n * (n - 1) // 2

        logger.info(f"Starting FULL pairwise comparisons for {category}: {total_pairs} pairs (C({n},2))")

        # 生成所有可能的配对
        pair_count = 0
        for i in range(len(sorted_ids)):
            for j in range(i + 1, len(sorted_ids)):
                pair_count += 1
                id_A = sorted_ids[i]
                id_B = sorted_ids[j]

                paper_A = self._pack_paper_for_comparison(id_A)
                paper_B = self._pack_paper_for_comparison(id_B)

                # 使用带重试的compare方法（max_retries=3）
                result = await referee.compare(paper_A, paper_B, max_retries=3)

                self.pairwise_results[category].append({
                    'A': id_A,
                    'B': id_B,
                    'result': result
                })

                logger.info(f"[{category}] Completed comparison {pair_count}/{total_pairs}: {id_A} vs {id_B}")

    async def _listwise_ranking(self, category: str, paper_ids: List[str], rubric: Dict):
        """小组排序（带重试）"""
        # 选择top-5论文
        top_ids = sorted(
            paper_ids,
            key=lambda pid: self.single_scores[pid].get('WPS', 0),
            reverse=True
        )[:5]

        if len(top_ids) < 2:
            return

        referee = ListwiseReferee(rubric)

        papers = [self._pack_paper_for_comparison(pid) for pid in top_ids]

        # 使用带重试的rank_group方法（max_retries=3）
        ranking_result = await referee.rank_group(papers, max_retries=3)
        # 存储结果（可用于进一步优化）
        logger.info(f"Listwise ranking for {category}: {ranking_result.get('ranking', [])}")

    def _pack_paper_for_comparison(self, paper_id: str) -> Dict:
        """打包论文数据用于比较"""
        score_data = self.single_scores.get(paper_id, {})
        paper_data = self.paper_data.get(paper_id, {})

        return {
            'id': paper_id,
            'title': paper_data.get('title', 'N/A'),
            'abstract': paper_data.get('abstract', 'N/A'),
            'evidence': paper_data.get('evidence_snippets', 'N/A'),
            'scores': score_data.get('scores', {}),
            'wps': score_data.get('WPS', 0)
        }

    def _aggregate_rankings(self):
        """BTL聚合并融合分数"""
        logger.info("Aggregating rankings with BTL...")

        for category, paper_ids in self.category_papers.items():
            if len(paper_ids) < 2:
                continue

            # 提取成对比较结果
            pairs = []
            pairwise = self.pairwise_results.get(category, [])

            # 构建id到索引的映射
            id_to_idx = {pid: i for i, pid in enumerate(paper_ids)}

            for pw in pairwise:
                id_A = pw['A']
                id_B = pw['B']
                result = pw['result']

                if id_A in id_to_idx and id_B in id_to_idx:
                    idx_A = id_to_idx[id_A]
                    idx_B = id_to_idx[id_B]

                    winner = result.get('winner')
                    margin_weight = result.get('margin_weight', 1)

                    if winner == 'A':
                        pairs.append((idx_A, idx_B, margin_weight))
                    elif winner == 'B':
                        pairs.append((idx_B, idx_A, margin_weight))

            # BTL聚合
            if pairs:
                btl_scores = self.rank_aggregator.fit_btl(pairs, len(paper_ids))
            else:
                btl_scores = np.ones(len(paper_ids)) * 2.5

            # 提取WPS分数
            wps_scores = np.array([
                self.single_scores[pid].get('WPS', 2.5)
                for pid in paper_ids
            ])

            # 融合
            fused_scores = self.rank_aggregator.fuse_scores(wps_scores, btl_scores)

            # 存储融合分数
            for pid, score in zip(paper_ids, fused_scores):
                self.single_scores[pid]['fused_score'] = float(score)

    def _enforce_dispersion(self):
        """子类内强制分散"""
        logger.info("Enforcing score dispersion within categories...")

        for category, paper_ids in self.category_papers.items():
            if len(paper_ids) < 2:
                continue

            rubric = self.rubrics.get(category)
            if not rubric:
                continue

            # 提取分数
            fused_scores = np.array([
                self.single_scores[pid].get('fused_score', 2.5)
                for pid in paper_ids
            ])

            # 提取维度分数
            dimension_scores = {}
            for dim_def in rubric.get('dimension_defs', []):
                dim_name = dim_def['name']
                dimension_scores[dim_name] = np.array([
                    self.single_scores[pid].get('scores', {}).get(dim_name, 0)
                    for pid in paper_ids
                ])

            # 强制分散
            adjusted_scores, audit = self.rank_aggregator.enforce_dispersion(
                fused_scores,
                paper_ids,
                rubric.get('priority', []),
                dimension_scores
            )

            # 更新分数
            for pid, score in zip(paper_ids, adjusted_scores):
                self.single_scores[pid]['adjusted_score'] = float(score)

            # 记录审计信息
            if audit:
                logger.info(f"Dispersion adjustments for {category}: {len(audit)} pairs adjusted")

    def _cross_category_align(self):
        """跨类对齐"""
        logger.info("Aligning scores across categories...")

        scores_by_category = {}

        for category, paper_ids in self.category_papers.items():
            scores = np.array([
                self.single_scores[pid].get('adjusted_score', self.single_scores[pid].get('fused_score', 2.5))
                for pid in paper_ids
            ])
            scores_by_category[category] = scores

        # 对齐
        aligned_scores_dict = self.rank_aggregator.cross_category_align(scores_by_category)

        # 更新分数
        for category, aligned_scores in aligned_scores_dict.items():
            paper_ids = self.category_papers[category]
            for pid, score in zip(paper_ids, aligned_scores):
                self.single_scores[pid]['final_score'] = float(score)

    async def _calibrate(self, gt_data: List[Dict]):
        """校准参数"""
        logger.info("Calibrating parameters with GT data...")

        # 按子类分组GT
        gt_by_category = {}
        for gt in gt_data:
            cat = gt.get('category')
            if cat not in gt_by_category:
                gt_by_category[cat] = []
            gt_by_category[cat].append(gt)

        # 对每个子类校准
        for category, gt_list in gt_by_category.items():
            if category not in self.rubrics:
                continue

            # 准备预测数据
            pred_data = []
            for pid in self.category_papers.get(category, []):
                score_info = self.single_scores.get(pid, {})
                pred_data.append({
                    'id': pid,
                    'wps': score_info.get('WPS', 0),
                    'scores': score_info.get('scores', {}),
                    'category': category
                })

            # 校准
            calibrator = Calibrator(
                initial_alpha=self.rank_aggregator.alpha,
                initial_weights={
                    dim['name']: dim.get('weight_hint', 1.0 / 6)
                    for dim in self.rubrics[category].get('dimension_defs', [])
                }
            )

            params = calibrator.calibrate(gt_list, pred_data, category)

            # 更新参数
            self.rank_aggregator.alpha = params.get('alpha', self.rank_aggregator.alpha)
            logger.info(f"Calibrated {category}: alpha={params.get('alpha', 0):.3f}")

    def _generate_final_results(self) -> List[Dict]:
        """生成最终结果"""
        logger.info("Generating final results...")

        all_results = []

        for paper_id, score_info in self.single_scores.items():
            final_score = score_info.get('final_score', score_info.get('fused_score', score_info.get('WPS', 0)))

            result = {
                'paper_id': paper_id,
                'final_score': final_score,
                'scores': score_info.get('scores', {}),
                'wps': score_info.get('WPS', 0),
                'takeaway': score_info.get('takeaway', ''),
                'strengths': self._extract_strengths(score_info),
                'weaknesses': self._extract_weaknesses(score_info),
                'rank': 0,  # 将在排序后填充
                'category': score_info.get('category', ''),
                'rank_notes': '',
                'api_model': score_info.get('_model_used', 'glm-4-plus'),
                'token_usage': {}
            }

            all_results.append(result)

        # 排序
        all_results.sort(key=lambda x: x['final_score'], reverse=True)

        # 填充rank
        for i, result in enumerate(all_results, 1):
            result['rank'] = i

        return all_results

    def _extract_strengths(self, score_info: Dict) -> List[str]:
        """提取优点"""
        strengths = []
        scores = score_info.get('scores', {})

        for dim, score in scores.items():
            if score >= 4.0:
                strengths.append(f"Strong {dim.replace('_', ' ')}: {score:.1f}/5")

        if not strengths:
            strengths.append(score_info.get('takeaway', 'N/A'))

        return strengths[:3]

    def _extract_weaknesses(self, score_info: Dict) -> List[str]:
        """提取缺点"""
        weaknesses = []
        scores = score_info.get('scores', {})

        for dim, score in scores.items():
            if score < 3.0:
                weaknesses.append(f"Weak {dim.replace('_', ' ')}: {score:.1f}/5")

        if not weaknesses:
            weaknesses.append("No significant weaknesses identified")

        return weaknesses[:3]


async def main():
    """主函数示例"""
    # 配置
    papers_dir = "/path/to/papers"  # 替换为实际路径
    paper_ids = ["2510.12345v1", "2510.67890v1"]  # 示例ID
    paper_categories = {
        "2510.12345v1": "cs.CV",
        "2510.67890v1": "cs.CV"
    }

    # 校准数据（可选）
    calibration_data = {
        'cs.CV': [
            "该论文提出了原生VLM架构，引入Native-RoPE，属于架构/原语级创新",
            "该论文提出DPO型后训练方法，属于对齐新范式"
        ]
    }

    # GT数据（可选）
    gt_data = [
        {'id': '2510.12345v1', 'rank': 1, 'category': 'cs.CV'}
    ]

    # 运行流水线
    pipeline = ScoringPipelineV2(
        papers_dir=papers_dir,
        use_vision=True
    )

    results = await pipeline.run(
        paper_ids=paper_ids,
        paper_categories=paper_categories,
        calibration_data=calibration_data,
        gt_data=gt_data
    )

    print(f"Completed! Processed {len(results)} papers.")


if __name__ == "__main__":
    asyncio.run(main())
