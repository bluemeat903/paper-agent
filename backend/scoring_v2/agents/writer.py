"""
Writer - 结果写入器
输出与glm_baseline.json兼容的格式
"""

import json
import logging
from pathlib import Path
from typing import Dict, List
from datetime import datetime

logger = logging.getLogger(__name__)


class ResultWriter:
    """
    结果写入器

    输出格式与glm_baseline.json兼容
    """

    def __init__(self, output_dir: str = None):
        """
        Args:
            output_dir: 输出目录
        """
        if output_dir is None:
            output_dir = Path(__file__).parent.parent / "output"

        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def write_results(
        self,
        results: List[Dict],
        output_filename: str = None
    ) -> str:
        """
        写入结果

        Args:
            results: 结果列表
                [
                    {
                        'paper_id': str,
                        'final_score': float (0-5),
                        'scores': {dim: score},
                        'wps': float,
                        'takeaway': str,
                        'strengths': list,
                        'weaknesses': list,
                        'rank': int,
                        'category': str,
                        'rank_notes': str,
                        'api_model': str,
                        'token_usage': dict
                    },
                    ...
                ]
            output_filename: 输出文件名

        Returns:
            输出文件路径
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"glm_ranking_v2_{timestamp}.json"

        output_path = self.output_dir / output_filename

        # 转换为glm_baseline格式
        output_data = {}

        for result in results:
            paper_id = result.get('paper_id', 'unknown')
            paper_filename = f"{paper_id}.pdf"

            # 转换分数到0-100
            final_score_0_5 = result.get('final_score', 2.5)
            score_0_100 = int(round(final_score_0_5 * 20))

            # 提取维度分数（也转为0-100）
            scores_dict = result.get('scores', {})
            dim_scores_0_100 = {
                dim: int(round(score * 20))
                for dim, score in scores_dict.items()
            }

            # 构建detail
            detail = {
                'total_score': score_0_100,
                'summary': result.get('takeaway', ''),
                'strengths': result.get('strengths', []),
                'weaknesses': result.get('weaknesses', []),
                'rank': result.get('rank', 0),
                'category': result.get('category', ''),
                'rank_notes': result.get('rank_notes', ''),
                'paper_id': paper_id,
                'api_model': result.get('api_model', 'glm-4-plus'),
                'token_usage': result.get('token_usage', {})
            }

            # 添加维度分数
            detail.update(dim_scores_0_100)

            # 添加到输出
            output_data[paper_filename] = {
                'score': score_0_100,
                'detail': detail
            }

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

        logger.info(f"Results written to {output_path}")
        return str(output_path)

    def write_ranking(
        self,
        results: List[Dict],
        output_filename: str = None
    ) -> str:
        """
        写入排序结果（简化版）

        Args:
            results: 结果列表（已排序）
            output_filename: 输出文件名

        Returns:
            输出文件路径
        """
        if output_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"ranking_v2_{timestamp}.txt"

        output_path = self.output_dir / output_filename

        lines = []
        lines.append("=" * 80)
        lines.append("Paper Ranking (V2 Scoring System)")
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 80)
        lines.append("")

        for i, result in enumerate(results, 1):
            lines.append(f"{i}. [{result.get('category', 'N/A')}] {result.get('paper_id', 'N/A')}")
            lines.append(f"   Score: {result.get('final_score', 0):.2f}/5.0")
            lines.append(f"   {result.get('takeaway', 'N/A')}")
            lines.append("")

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))

        logger.info(f"Ranking written to {output_path}")
        return str(output_path)


def test_writer():
    """测试函数"""
    writer = ResultWriter()

    # 模拟结果
    results = [
        {
            'paper_id': '2510.12345v1',
            'final_score': 4.2,
            'scores': {
                'architecture_primitive': 4.5,
                'alignment_posttrain': 4.0,
                'reasoning_method': 4.0,
                'engineering_practicality': 3.5,
                'evidence_repro': 4.5,
                'responsibility_fairness': 3.5
            },
            'wps': 4.1,
            'takeaway': 'Novel architecture with strong evidence',
            'strengths': ['Innovative design', 'Thorough experiments'],
            'weaknesses': ['Limited discussion on limitations'],
            'rank': 1,
            'category': 'cs.CV',
            'rank_notes': 'Top-ranked in cs.CV',
            'api_model': 'glm-4v-plus',
            'token_usage': {'total_tokens': 5000}
        },
        {
            'paper_id': '2510.67890v1',
            'final_score': 3.5,
            'scores': {
                'architecture_primitive': 3.0,
                'alignment_posttrain': 4.0,
                'reasoning_method': 3.5,
                'engineering_practicality': 3.5,
                'evidence_repro': 3.5,
                'responsibility_fairness': 3.5
            },
            'wps': 3.5,
            'takeaway': 'Solid alignment work',
            'strengths': ['Good alignment strategy'],
            'weaknesses': ['Incremental contribution'],
            'rank': 2,
            'category': 'cs.CV',
            'rank_notes': '',
            'api_model': 'glm-4-plus',
            'token_usage': {'total_tokens': 4500}
        }
    ]

    # 写入
    json_path = writer.write_results(results, 'test_output.json')
    ranking_path = writer.write_ranking(results, 'test_ranking.txt')

    print(f"JSON written to: {json_path}")
    print(f"Ranking written to: {ranking_path}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_writer()
