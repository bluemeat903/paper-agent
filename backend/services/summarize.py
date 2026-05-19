"""
Paper summarization service using GLM-4V
"""
import logging
from schemas import Paper
from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)

SUMMARY_PROMPT_TEMPLATE = """你是学术助手。给定论文标题与摘要，请用 4-6 句总结其关键贡献、方法、实验对象与局限，不要夸张措辞，不要编造。输出纯文本中文段落。

**论文标题**：{title}

**论文摘要**：
{abstract}

请提供简洁的中文总结："""


async def summarize_paper(paper: Paper) -> str:
    """
    Generate a concise summary of a paper using GLM-4V

    Args:
        paper: Paper object with title and abstract

    Returns:
        Chinese text summary (4-6 sentences)
    """
    client = get_glm_client()

    prompt = SUMMARY_PROMPT_TEMPLATE.format(
        title=paper.title,
        abstract=paper.summary
    )

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    try:
        summary = await client.chat(messages)
        logger.info(f"Generated summary for paper {paper.arxiv_id}")
        return summary.strip()
    except Exception as e:
        logger.error(f"Error generating summary for {paper.arxiv_id}: {e}")
        raise


async def generate_chinese_summary(title: str, abstract: str) -> str:
    """
    Generate a Chinese summary from title and abstract strings.
    Used by the /api/summarize endpoint.

    Args:
        title: Paper title
        abstract: Paper abstract

    Returns:
        Chinese text summary (4-6 sentences)

    Raises:
        Exception: If GLM API call fails
    """
    client = get_glm_client()

    prompt = SUMMARY_PROMPT_TEMPLATE.format(
        title=title,
        abstract=abstract
    )

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    try:
        summary = await client.chat(
            messages,
            temperature=0.3,
            max_tokens=500
        )
        logger.info(f"Generated Chinese summary for: {title[:50]}...")
        return summary.strip()
    except Exception as e:
        logger.error(f"Error generating Chinese summary: {e}")
        raise
