"""
Configuration for paper ranking system
"""

# Calibration data: Ground truth rankings for 15 papers
CALIBRATION_DATA = {
    "cs.CV": [
        {"paper_id": "2510.14979v1", "rank": 1},
        {"paper_id": "2510.14955v1", "rank": 2},
        {"paper_id": "2510.14958v1", "rank": 3},
        {"paper_id": "2510.14981v1", "rank": 4},
        {"paper_id": "2510.14949v1", "rank": 5},
    ],
    "math.PR": [
        {"paper_id": "2510.14284v1", "rank": 1},
        {"paper_id": "2510.13733v1", "rank": 6},
    ],
    "quant-ph": [
        {"paper_id": "2510.14811v1", "rank": 3},
        {"paper_id": "2510.14740v1", "rank": 7},
        {"paper_id": "2510.14679v1", "rank": 9},
    ],
    "cs.SE": [
        {"paper_id": "2510.14036v1", "rank": 1},
        {"paper_id": "2510.14279v1", "rank": 2},
        {"paper_id": "2510.14341v1", "rank": 7},
    ],
    "cs.CL": [
        {"paper_id": "2510.14913v1", "rank": 2},
        {"paper_id": "2510.14936v1", "rank": 8},
    ],
}

# Dimension weights for each category (initial values, will be calibrated)
DIMENSION_WEIGHTS = {
    "cs.CV": {
        "architecture_primitive": 0.28,
        "alignment_posttrain": 0.22,
        "reasoning_method": 0.18,
        "engineering_practicality": 0.14,
        "evidence_repro": 0.10,
        "responsibility_fairness": 0.08,
    },
    "math.PR": {
        "architecture_primitive": 0.18,
        "alignment_posttrain": 0.08,
        "reasoning_method": 0.16,
        "engineering_practicality": 0.08,
        "evidence_repro": 0.40,
        "responsibility_fairness": 0.10,
    },
    "cs.CL": {
        "architecture_primitive": 0.22,
        "alignment_posttrain": 0.20,
        "reasoning_method": 0.20,
        "engineering_practicality": 0.12,
        "evidence_repro": 0.16,
        "responsibility_fairness": 0.10,
    },
    "quant-ph": {
        "architecture_primitive": 0.18,
        "alignment_posttrain": 0.08,
        "reasoning_method": 0.16,
        "engineering_practicality": 0.08,
        "evidence_repro": 0.42,
        "responsibility_fairness": 0.08,
    },
    "cs.SE": {
        "architecture_primitive": 0.20,
        "alignment_posttrain": 0.10,
        "reasoning_method": 0.16,
        "engineering_practicality": 0.24,
        "evidence_repro": 0.22,
        "responsibility_fairness": 0.08,
    },
}

# Dimension definitions
DIMENSIONS = [
    "architecture_primitive",
    "alignment_posttrain",
    "reasoning_method",
    "engineering_practicality",
    "evidence_repro",
    "responsibility_fairness",
]

# Score scale
MIN_SCORE = 0.0
MAX_SCORE = 5.0
SCORE_STEP = 0.5

# Fusion parameter (will be calibrated)
ALPHA = 0.45

# Minimum gap between adjacent papers in final ranking (0-5 scale)
MIN_GAP = 0.7

# Model configuration - using glm-4-plus for better quality
MODEL_NAME = "glm-4-plus"
MODEL_TEMPERATURE = 0.3
MODEL_MAX_TOKENS = 2048

# Helper function to get calibration reference info for a category
def get_calibration_reference(category: str) -> str:
    """
    Generate calibration reference text for prompts

    Args:
        category: Paper category

    Returns:
        Formatted calibration reference text
    """
    if category not in CALIBRATION_DATA:
        return ""

    cal_papers = CALIBRATION_DATA[category]
    if not cal_papers:
        return ""

    # Sort by rank
    cal_papers_sorted = sorted(cal_papers, key=lambda x: x["rank"])

    ref_lines = ["【本类别已知排名参考（作为锚点）】"]
    for paper in cal_papers_sorted[:3]:  # Show top 3 as reference
        rank = paper["rank"]
        paper_id = paper["paper_id"]
        ref_lines.append(f"- 排名第{rank}位: {paper_id}")

    ref_lines.append("\n请根据这些参考锚点，为当前论文给出合理的相对评分。")

    return "\n".join(ref_lines)


# Category-specific evidence focus (what to look for in papers)
CATEGORY_EVIDENCE_FOCUS = {
    "cs.CV": [
        "架构创新（如新的视觉-语言原语、Native RoPE等）",
        "对齐范式（如RealDPO）",
        "推理范式（如视觉CoT）",
        "训练组织（pre-Buffer/post-LLM）",
        "训练效率或训练免方法",
        "开源代码/数据",
    ],
    "math.PR": [
        "定理的严密性",
        "必要充分条件",
        "极限定理",
        "闭式解",
        "可验证的数学推导",
        "相变与渐近分析",
    ],
    "cs.CL": [
        "测试时计算策略",
        "预算感知方法",
        "验证器设计",
        "生成质量",
        "可复现性（代码/数据）",
        "实证证据完整性",
    ],
    "quant-ph": [
        "理论界限的逼近",
        "鲁棒性分析",
        "量子算法效率",
        "形式化证明",
        "实验验证",
        "系统参数优化",
    ],
    "cs.SE": [
        "规模化实证证据",
        "生产环境适配",
        "缺陷发现/修复效果",
        "工具可用性",
        "大规模评估",
        "实际部署效果",
    ],
}
