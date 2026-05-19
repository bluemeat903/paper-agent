"""
类别识别模块

支持的类别：
- cs.CV（视觉/多模态）
- cs.CL（语言/推理）
- cs.SE（软工）
- math.PR（概率/理论）
- quant-ph（量子物理）

识别策略：
1. 优先使用显式category字段
2. 从arXiv ID中提取类别前缀
3. 从文本关键词启发式映射
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


# 类别关键词映射
CATEGORY_KEYWORDS = {
    "cs.CV": [
        "vision", "visual", "image", "video", "multimodal", "detection", "segmentation",
        "object detection", "image classification", "visual representation", "diffusion model",
        "vision-language", "vit", "clip", "stable diffusion", "gan", "neural rendering"
    ],
    "cs.CL": [
        "language", "nlp", "transformer", "llm", "large language model", "bert", "gpt",
        "reasoning", "question answering", "machine translation", "text generation",
        "prompt", "chatbot", "dialogue", "named entity", "sentiment analysis"
    ],
    "cs.SE": [
        "software engineering", "program analysis", "code", "debugging", "testing",
        "software development", "bug", "software defect", "program verification",
        "software maintenance", "refactoring", "software architecture", "DevOps"
    ],
    "math.PR": [
        "probability", "stochastic", "random", "markov", "bayesian", "statistical",
        "distribution", "convergence", "central limit", "monte carlo", "sampling theory",
        "ergodic", "concentration inequality", "martingale"
    ],
    "quant-ph": [
        "quantum", "qubit", "entanglement", "superposition", "quantum computing",
        "quantum circuit", "quantum algorithm", "quantum information", "quantum error",
        "quantum gate", "quantum state", "hilbert space", "quantum mechanics"
    ]
}


# arXiv类别前缀映射
ARXIV_CATEGORY_MAPPING = {
    "cs.CV": "cs.CV",
    "cs.CL": "cs.CL",
    "cs.SE": "cs.SE",
    "cs.AI": "cs.CL",  # 默认映射到CL
    "cs.LG": "cs.CV",  # 默认映射到CV（可根据内容细化）
    "math.PR": "math.PR",
    "math.ST": "math.PR",  # 统计映射到概率
    "quant-ph": "quant-ph",
    "physics.quant-ph": "quant-ph"
}


def extract_category_from_arxiv_id(arxiv_id: str) -> Optional[str]:
    """
    从arXiv ID中提取类别

    示例：
    - "2510.12345v1" -> 无法提取（旧格式无类别前缀）
    - "cs.CV/2510123" -> "cs.CV"
    - "quant-ph/0501234" -> "quant-ph"

    Args:
        arxiv_id: arXiv ID

    Returns:
        类别字符串或None
    """
    # 尝试匹配 "category/number" 格式
    match = re.match(r"([a-z]+\.[A-Z]+|[a-z]+-[a-z]+)/\d+", arxiv_id)
    if match:
        category_prefix = match.group(1)
        return ARXIV_CATEGORY_MAPPING.get(category_prefix)

    # 尝试匹配 "category.number" 格式（少见）
    match = re.match(r"([a-z]+\.[A-Z]+)\.\d+", arxiv_id)
    if match:
        category_prefix = match.group(1)
        return ARXIV_CATEGORY_MAPPING.get(category_prefix)

    return None


def extract_category_from_text(
    title: Optional[str] = None,
    abstract: Optional[str] = None,
    threshold: int = 2
) -> Optional[str]:
    """
    从文本关键词启发式映射类别

    策略：统计各类别关键词出现次数，超过阈值则判定为该类别

    Args:
        title: 论文标题
        abstract: 论文摘要
        threshold: 关键词命中阈值（默认2）

    Returns:
        类别字符串或None
    """
    if not title and not abstract:
        return None

    # 合并文本并转小写
    combined_text = " ".join([
        (title or "").lower(),
        (abstract or "").lower()
    ])

    # 统计各类别关键词命中次数
    category_hits = {}
    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw.lower() in combined_text)
        if hits >= threshold:
            category_hits[category] = hits

    # 返回命中最多的类别
    if category_hits:
        best_category = max(category_hits, key=category_hits.get)
        logger.info(f"Text-based category: {best_category} (hits={category_hits[best_category]})")
        return best_category

    return None


def identify_category(
    paper_id: Optional[str] = None,
    explicit_category: Optional[str] = None,
    title: Optional[str] = None,
    abstract: Optional[str] = None
) -> str:
    """
    识别论文类别（综合策略）

    优先级：
    1. 显式category参数
    2. arXiv ID中的类别前缀
    3. 文本关键词启发式
    4. 默认返回"cs.CV"

    Args:
        paper_id: arXiv ID或自定义ID
        explicit_category: 显式指定的类别
        title: 论文标题
        abstract: 论文摘要

    Returns:
        识别出的类别字符串（保证非空）
    """
    # 1. 优先使用显式category
    if explicit_category:
        if explicit_category in CATEGORY_KEYWORDS:
            logger.info(f"Using explicit category: {explicit_category}")
            return explicit_category
        else:
            logger.warning(f"Unknown explicit category: {explicit_category}, falling back")

    # 2. 从arXiv ID提取
    if paper_id:
        arxiv_category = extract_category_from_arxiv_id(paper_id)
        if arxiv_category:
            logger.info(f"Category from arXiv ID: {arxiv_category}")
            return arxiv_category

    # 3. 从文本关键词提取
    text_category = extract_category_from_text(title, abstract)
    if text_category:
        return text_category

    # 4. 默认返回cs.CV
    logger.warning("No category identified, defaulting to cs.CV")
    return "cs.CV"


def validate_category(category: str) -> bool:
    """
    验证类别是否支持

    Args:
        category: 类别字符串

    Returns:
        是否为支持的类别
    """
    return category in CATEGORY_KEYWORDS
