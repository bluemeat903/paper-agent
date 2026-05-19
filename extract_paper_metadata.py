"""
从PDF论文中提取元数据（标题、摘要等）
"""
import os
import json
import PyPDF2
import re
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def extract_text_from_pdf(pdf_path: str, max_pages: int = 2) -> str:
    """从PDF前几页提取文本"""
    try:
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""

            pages_to_read = min(max_pages, len(pdf_reader.pages))

            for page_num in range(pages_to_read):
                page = pdf_reader.pages[page_num]
                text += page.extract_text()

            return text
    except Exception as e:
        logger.error(f"提取PDF文本失败 {pdf_path}: {e}")
        return ""


def extract_title_and_abstract(text: str) -> tuple:
    """从文本中提取标题和摘要"""
    lines = text.split('\n')

    # 清理空行
    lines = [line.strip() for line in lines if line.strip()]

    # 尝试找到标题（通常是第一行或前几行较短的文本）
    title = ""
    abstract = ""

    # 标题通常在前5行内
    for i, line in enumerate(lines[:10]):
        if len(line) > 10 and len(line) < 200:
            title = line
            break

    # 查找Abstract部分
    abstract_start = -1
    for i, line in enumerate(lines):
        if re.match(r'abstract', line, re.IGNORECASE):
            abstract_start = i + 1
            break

    if abstract_start > 0:
        # 提取摘要内容（通常在Abstract标题后，到Introduction或1之前）
        abstract_lines = []
        for i in range(abstract_start, min(abstract_start + 30, len(lines))):
            line = lines[i]

            # 停止条件
            if re.match(r'^(introduction|1\s+introduction|\d+\s+\w+)', line, re.IGNORECASE):
                break

            abstract_lines.append(line)

        abstract = ' '.join(abstract_lines).strip()

    return title, abstract


def extract_papers_metadata(papers_dir: str, categories_file: str, output_file: str):
    """提取所有论文的元数据"""

    # 加载类别信息
    with open(categories_file, 'r') as f:
        categories = json.load(f)

    papers_metadata = {}

    papers_dir_path = Path(papers_dir)

    for pdf_file, category in categories.items():
        pdf_path = papers_dir_path / pdf_file

        if not pdf_path.exists():
            logger.warning(f"PDF文件不存在: {pdf_path}")
            continue

        logger.info(f"处理: {pdf_file}")

        # 提取文本
        text = extract_text_from_pdf(str(pdf_path))

        if not text:
            logger.warning(f"无法提取文本: {pdf_file}")
            continue

        # 提取标题和摘要
        title, abstract = extract_title_and_abstract(text)

        # arxiv_id
        arxiv_id = pdf_file.replace('.pdf', '')

        papers_metadata[arxiv_id] = {
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": abstract,
            "category": category,
            "pdf_file": pdf_file
        }

        logger.info(f"  标题: {title[:80]}...")
        logger.info(f"  摘要长度: {len(abstract)} 字符")

    # 保存到JSON
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(papers_metadata, f, indent=2, ensure_ascii=False)

    logger.info(f"\n提取完成！共处理 {len(papers_metadata)} 篇论文")
    logger.info(f"结果保存到: {output_file}")

    return papers_metadata


if __name__ == "__main__":
    papers_dir = "papers"
    categories_file = "paper_categories_final.json"
    output_file = "papers_metadata.json"

    extract_papers_metadata(papers_dir, categories_file, output_file)
