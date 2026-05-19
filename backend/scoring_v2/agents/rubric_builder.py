"""
Rubric Builder - 规则库构建器
从校准数据（匿名化理由）生成各子类的评分规则
"""

import json
import logging
from pathlib import Path
from typing import Dict, List
import sys
import os

# 添加父目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)


# 默认维度权重（作为初始值）
DEFAULT_WEIGHTS = {
    'cs.CV': {
        'architecture_primitive': 0.28,
        'alignment_posttrain': 0.22,
        'reasoning_method': 0.18,
        'engineering_practicality': 0.14,
        'evidence_repro': 0.10,
        'responsibility_fairness': 0.08
    },
    'math.PR': {
        'architecture_primitive': 0.18,
        'alignment_posttrain': 0.08,
        'reasoning_method': 0.16,
        'engineering_practicality': 0.08,
        'evidence_repro': 0.40,
        'responsibility_fairness': 0.10
    },
    'cs.CL': {
        'architecture_primitive': 0.22,
        'alignment_posttrain': 0.20,
        'reasoning_method': 0.20,
        'engineering_practicality': 0.12,
        'evidence_repro': 0.16,
        'responsibility_fairness': 0.10
    },
    'quant-ph': {
        'architecture_primitive': 0.18,
        'alignment_posttrain': 0.08,
        'reasoning_method': 0.16,
        'engineering_practicality': 0.08,
        'evidence_repro': 0.42,
        'responsibility_fairness': 0.08
    },
    'cs.SE': {
        'architecture_primitive': 0.20,
        'alignment_posttrain': 0.10,
        'reasoning_method': 0.16,
        'engineering_practicality': 0.24,
        'evidence_repro': 0.22,
        'responsibility_fairness': 0.08
    }
}


class RubricBuilder:
    """
    规则库构建器

    从校准数据的匿名化理由中归纳出评分规则
    """

    def __init__(self, rubrics_dir: str = None):
        """
        Args:
            rubrics_dir: 规则库输出目录
        """
        if rubrics_dir is None:
            rubrics_dir = Path(__file__).parent.parent / "rubrics"
        self.rubrics_dir = Path(rubrics_dir)
        self.rubrics_dir.mkdir(parents=True, exist_ok=True)

        self.glm_client = get_glm_client()

    async def build_rubric(
        self,
        category: str,
        calibration_justifications: List[str],
        prompt_template_path: str = None
    ) -> Dict:
        """
        构建单个子类的rubric

        Args:
            category: 子类名称（如 cs.CV）
            calibration_justifications: 校准数据的匿名化理由列表
            prompt_template_path: Prompt模板路径

        Returns:
            Rubric字典
        """
        # 读取prompt模板
        if prompt_template_path is None:
            prompt_template_path = Path(__file__).parent.parent / "prompts" / "rule_induction.md"

        with open(prompt_template_path, 'r', encoding='utf-8') as f:
            template = f.read()

        # 构建用户消息
        justifications_text = "\n".join([f"- {j}" for j in calibration_justifications])

        user_message = f"""
子类：{category}

理由语句示例（匿名化）：
{justifications_text}

请归纳出该子类的评分rubric。
"""

        # 调用GLM
        messages = [
            {"role": "system", "content": self._extract_system_prompt(template)},
            {"role": "user", "content": user_message}
        ]

        logger.info(f"Building rubric for {category}...")

        try:
            response = await self.glm_client.chat_json(
                messages=messages,
                model="glm-4-plus",
                temperature=0.3
            )

            # 添加默认权重（作为备用）
            if category in DEFAULT_WEIGHTS:
                for dim in response.get('dimension_defs', []):
                    dim_name = dim['name']
                    if dim_name in DEFAULT_WEIGHTS[category]:
                        dim['weight_hint'] = DEFAULT_WEIGHTS[category][dim_name]

            # 保存到文件
            output_path = self.rubrics_dir / f"{category.replace('/', '_')}.json"
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(response, f, indent=2, ensure_ascii=False)

            logger.info(f"Rubric saved to {output_path}")

            return response

        except Exception as e:
            logger.error(f"Failed to build rubric for {category}: {e}")
            # 返回默认rubric
            return self._get_default_rubric(category)

    def _extract_system_prompt(self, template: str) -> str:
        """从模板中提取SYSTEM部分"""
        if "## SYSTEM" in template:
            parts = template.split("## USER")
            system_part = parts[0].replace("# Rule Induction Prompt", "").replace("## SYSTEM", "").strip()
            return system_part
        return template

    def _get_default_rubric(self, category: str) -> Dict:
        """
        获取默认rubric（当LLM调用失败时）

        Args:
            category: 子类名称

        Returns:
            默认的rubric字典
        """
        weights = DEFAULT_WEIGHTS.get(category, DEFAULT_WEIGHTS['cs.CV'])

        return {
            "dimension_defs": [
                {
                    "name": "architecture_primitive",
                    "description": "架构与原语级创新：是否引入新的体系结构、计算单元或原语级创新",
                    "weight_hint": weights['architecture_primitive']
                },
                {
                    "name": "alignment_posttrain",
                    "description": "对齐与后训练范式：是否提出新的对齐目标、损失函数或后训练方法",
                    "weight_hint": weights['alignment_posttrain']
                },
                {
                    "name": "reasoning_method",
                    "description": "推理范式与方法学：是否提出系统化的推理范式或方法论",
                    "weight_hint": weights['reasoning_method']
                },
                {
                    "name": "engineering_practicality",
                    "description": "工程可用性/训练免：是否训练免、易部署、有开源实现",
                    "weight_hint": weights['engineering_practicality']
                },
                {
                    "name": "evidence_repro",
                    "description": "证据完整与可复现：实验是否充分、有消融研究、可复现",
                    "weight_hint": weights['evidence_repro']
                },
                {
                    "name": "responsibility_fairness",
                    "description": "责任/公平/风险缓解：是否考虑公平性、鲁棒性、伦理问题",
                    "weight_hint": weights['responsibility_fairness']
                }
            ],
            "priority": [
                "architecture_primitive",
                "alignment_posttrain",
                "reasoning_method",
                "engineering_practicality",
                "evidence_repro",
                "responsibility_fairness"
            ],
            "positive_evidence_patterns": {
                "architecture_primitive": [
                    "架构图/流程图展示新颖组织",
                    "引入新的原语或计算单元",
                    "预训练/后处理的创新组织"
                ],
                "alignment_posttrain": [
                    "新的对齐目标或损失函数",
                    "DPO/RLHF等后训练创新",
                    "避免reward hacking的设计"
                ],
                "reasoning_method": [
                    "系统化的推理范式",
                    "多阶段推理流程",
                    "显著的性能提升"
                ],
                "engineering_practicality": [
                    "训练免/采样期优化",
                    "可直接部署",
                    "开源代码与数据"
                ],
                "evidence_repro": [
                    "详细实验设置",
                    "消融实验",
                    "公开benchmark"
                ],
                "responsibility_fairness": [
                    "公平性分析",
                    "偏见缓解",
                    "伦理考量"
                ]
            },
            "negative_patterns": {
                "architecture_primitive": [
                    "仅调参/微调",
                    "无架构创新"
                ],
                "alignment_posttrain": [
                    "标准监督学习",
                    "无对齐创新"
                ],
                "reasoning_method": [
                    "简单prompt工程",
                    "无方法论"
                ],
                "engineering_practicality": [
                    "需大规模训练",
                    "无开源"
                ],
                "evidence_repro": [
                    "缺实验细节",
                    "无消融"
                ],
                "responsibility_fairness": [
                    "忽略公平性",
                    "无风险评估"
                ]
            }
        }

    def load_rubric(self, category: str) -> Dict:
        """
        加载已保存的rubric

        Args:
            category: 子类名称

        Returns:
            Rubric字典
        """
        rubric_path = self.rubrics_dir / f"{category.replace('/', '_')}.json"

        if rubric_path.exists():
            with open(rubric_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            logger.warning(f"Rubric not found for {category}, using default")
            return self._get_default_rubric(category)

    async def build_all_rubrics(
        self,
        calibration_data: Dict[str, List[str]]
    ) -> Dict[str, Dict]:
        """
        构建所有子类的rubrics

        Args:
            calibration_data: {category: [justifications]}

        Returns:
            {category: rubric}
        """
        rubrics = {}

        for category, justifications in calibration_data.items():
            rubric = await self.build_rubric(category, justifications)
            rubrics[category] = rubric

        logger.info(f"Built {len(rubrics)} rubrics")
        return rubrics


async def test_rubric_builder():
    """测试函数"""
    import asyncio

    builder = RubricBuilder()

    # 模拟校准数据（匿名化理由）
    calibration_data = {
        'cs.CV': [
            "该论文提出了原生VLM架构，引入Native-RoPE和pre-Buffer/post-LLM两段式组织，属于架构/原语级创新",
            "该论文提出以真视频作win样本的DPO型后训练方法，属于对齐新范式",
            "该论文系统化实现视觉CoT落地数学推理，有两阶段数据和3K基准，86%相对提升"
        ]
    }

    rubrics = await builder.build_all_rubrics(calibration_data)

    for category, rubric in rubrics.items():
        print(f"\n{category}:")
        print(json.dumps(rubric, indent=2, ensure_ascii=False)[:500])


if __name__ == "__main__":
    import asyncio
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_rubric_builder())
