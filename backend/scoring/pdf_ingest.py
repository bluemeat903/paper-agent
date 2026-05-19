"""
PDF解析与文本提取模块

功能：
1. 从PDF中提取title、abstract、sections
2. 支持PyMuPDF(fitz)和pdfminer作为后备
3. 可配置页数上限与文本清洗
4. 返回PaperSections对象

使用：
>>> parser = PDFParser()
>>> sections = parser.extract_sections("paper.pdf")
>>> print(sections.title, sections.abstract)
"""
import re
import logging
from typing import Optional, Tuple
from pathlib import Path

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    logging.warning("PyMuPDF not available, falling back to pdfminer")

try:
    from pdfminer.high_level import extract_text as pdfminer_extract
    HAS_PDFMINER = True
except ImportError:
    HAS_PDFMINER = False
    logging.warning("pdfminer not available")

from .schemas import PaperSections

logger = logging.getLogger(__name__)


class PDFParser:
    """
    PDF解析器

    优先使用PyMuPDF（速度快），退化到pdfminer
    """

    def __init__(
        self,
        max_pages: int = 20,
        max_chars_per_section: int = 5000
    ):
        """
        初始化解析器

        Args:
            max_pages: 最大处理页数（防止超大PDF）
            max_chars_per_section: 每个section最大字符数
        """
        self.max_pages = max_pages
        self.max_chars_per_section = max_chars_per_section

    def extract_sections(
        self,
        pdf_path: str
    ) -> Tuple[Optional[str], Optional[str], Optional[PaperSections], Optional[str]]:
        """
        提取PDF的title、abstract、sections和arXiv类别

        Args:
            pdf_path: PDF文件路径

        Returns:
            (title, abstract, sections, arxiv_category) 元组
        """
        if not Path(pdf_path).exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return None, None, None, None

        # 提取全文
        full_text = self._extract_text(pdf_path)
        if not full_text:
            logger.error(f"Failed to extract text from PDF: {pdf_path}")
            return None, None, None, None

        # 提取title
        title = self._extract_title(full_text)

        # 提取abstract
        abstract = self._extract_abstract(full_text)

        # 提取sections
        sections = self._extract_structured_sections(full_text)

        # 提取arXiv类别
        arxiv_category = self._extract_arxiv_category(full_text)

        logger.info(
            f"Extracted from {Path(pdf_path).name}: "
            f"title={'Yes' if title else 'No'}, "
            f"abstract={len(abstract) if abstract else 0} chars, "
            f"category={arxiv_category or 'N/A'}"
        )

        return title, abstract, sections, arxiv_category

    def _extract_text(self, pdf_path: str) -> Optional[str]:
        """
        提取PDF全文（优先PyMuPDF）

        Args:
            pdf_path: PDF路径

        Returns:
            提取的文本或None
        """
        # 优先使用PyMuPDF
        if HAS_PYMUPDF:
            try:
                doc = fitz.open(pdf_path)
                text_parts = []
                for page_num in range(min(len(doc), self.max_pages)):
                    page = doc[page_num]
                    text_parts.append(page.get_text())
                doc.close()
                return "\n".join(text_parts)
            except Exception as e:
                logger.warning(f"PyMuPDF extraction failed: {e}, trying pdfminer")

        # 退化到pdfminer
        if HAS_PDFMINER:
            try:
                return pdfminer_extract(pdf_path, maxpages=self.max_pages)
            except Exception as e:
                logger.error(f"pdfminer extraction failed: {e}")
                return None

        logger.error("No PDF extraction library available")
        return None

    def _extract_title(self, text: str) -> Optional[str]:
        """
        提取标题（启发式）

        策略：
        1. 取前500个字符
        2. 找第一个长行（通常是标题）
        3. 清洗并截断

        Args:
            text: 全文

        Returns:
            标题或None
        """
        # 取前500字符
        head = text[:500]
        lines = [line.strip() for line in head.split('\n') if line.strip()]

        # 找第一个较长的行（>10字符）
        for line in lines:
            if len(line) > 10 and len(line) < 200:
                # 清洗（去掉多余空格、特殊字符）
                title = re.sub(r'\s+', ' ', line)
                title = re.sub(r'[^\w\s\-:,]', '', title)
                return title.strip()

        return None

    def _extract_abstract(self, text: str) -> Optional[str]:
        """
        提取摘要

        策略：
        1. 查找"abstract"关键词
        2. 提取其后到"introduction"之间的文本
        3. 限制长度

        Args:
            text: 全文

        Returns:
            摘要或None
        """
        # 转小写便于匹配
        text_lower = text.lower()

        # 查找abstract位置
        abstract_match = re.search(r'\babstract\b', text_lower)
        if not abstract_match:
            return None

        start_idx = abstract_match.end()

        # 查找introduction位置（作为结束标记）
        intro_match = re.search(r'\b(introduction|1\.|i\.)\b', text_lower[start_idx:])
        if intro_match:
            end_idx = start_idx + intro_match.start()
        else:
            end_idx = start_idx + 2000  # 默认取2000字符

        # 提取并清洗
        abstract = text[start_idx:end_idx]
        abstract = re.sub(r'\s+', ' ', abstract).strip()

        # 限制长度
        if len(abstract) > 1500:
            abstract = abstract[:1500] + "..."

        return abstract if abstract else None

    def _extract_structured_sections(self, text: str) -> PaperSections:
        """
        提取结构化章节（intro, method, experiments, theory）

        策略：
        - 基于关键词匹配各章节
        - 每个章节截取固定长度

        Args:
            text: 全文

        Returns:
            PaperSections对象
        """
        text_lower = text.lower()

        # Introduction
        intro = self._extract_section_by_keywords(
            text, text_lower,
            start_keywords=["introduction", "1.", "i."],
            end_keywords=["related work", "background", "method", "2."]
        )

        # Method
        method = self._extract_section_by_keywords(
            text, text_lower,
            start_keywords=["method", "approach", "algorithm", "framework"],
            end_keywords=["experiment", "evaluation", "result"]
        )

        # Experiments
        experiments = self._extract_section_by_keywords(
            text, text_lower,
            start_keywords=["experiment", "evaluation", "result"],
            end_keywords=["conclusion", "discussion", "related work"]
        )

        # Theory (可选)
        theory = self._extract_section_by_keywords(
            text, text_lower,
            start_keywords=["theory", "proof", "analysis", "theorem"],
            end_keywords=["experiment", "conclusion"]
        )

        return PaperSections(
            intro=intro,
            method=method,
            experiments=experiments,
            theory=theory
        )

    def _extract_section_by_keywords(
        self,
        text: str,
        text_lower: str,
        start_keywords: list,
        end_keywords: list
    ) -> Optional[str]:
        """
        根据关键词提取章节

        Args:
            text: 原文
            text_lower: 小写原文
            start_keywords: 开始关键词列表
            end_keywords: 结束关键词列表

        Returns:
            章节文本或None
        """
        # 查找起始位置
        start_idx = None
        for kw in start_keywords:
            match = re.search(rf'\b{kw}\b', text_lower)
            if match:
                start_idx = match.end()
                break

        if start_idx is None:
            return None

        # 查找结束位置
        end_idx = None
        for kw in end_keywords:
            match = re.search(rf'\b{kw}\b', text_lower[start_idx:])
            if match:
                end_idx = start_idx + match.start()
                break

        if end_idx is None:
            end_idx = start_idx + self.max_chars_per_section

        # 提取并清洗
        section_text = text[start_idx:end_idx]
        section_text = re.sub(r'\s+', ' ', section_text).strip()

        # 限制长度
        if len(section_text) > self.max_chars_per_section:
            section_text = section_text[:self.max_chars_per_section] + "..."

        return section_text if section_text else None

    def _extract_arxiv_category(self, text: str) -> Optional[str]:
        """
        从PDF首页提取arXiv类别

        常见格式：
        - arXiv:2510.14979v1 [cs.CV] 25 Oct 2024
        - arXiv:2510.14284v1  [math.PR]
        - [cs.SE]
        - Subject: Computer Science - Software Engineering (cs.SE)

        Args:
            text: PDF全文（通常只需首页）

        Returns:
            类别字符串（如"cs.CV"）或None
        """
        # 检查前5000字符（首页通常足够，但arXiv标识可能在页尾）
        first_page = text[:5000]

        # 模式1: arXiv:XXXXXX [类别] （最常见且最可靠）
        # 注意：类别可能有空格分隔，如 "arXiv:2510.14979v1  [cs.CV]"
        pattern1 = r'arXiv:\d+\.\d+v?\d*\s+\[([a-z\-]+\.[A-Z]+)\]'
        match = re.search(pattern1, first_page, re.IGNORECASE)
        if match:
            category = match.group(1)
            # 标准化格式（确保小写.大写）
            parts = category.split('.')
            if len(parts) == 2:
                return f"{parts[0].lower()}.{parts[1].upper()}"

        # 模式2: 单独的[类别]标签（需要确保是合法arXiv类别）
        valid_categories = {'cs.CV', 'cs.CL', 'cs.SE', 'cs.LG', 'cs.AI', 'cs.RO',
                           'math.PR', 'math.ST', 'stat.ML', 'quant-ph', 'physics.optics'}
        pattern2 = r'\[([a-z\-]+\.[A-Z]+)\]'
        for match in re.finditer(pattern2, first_page):
            category = match.group(1)
            parts = category.split('.')
            if len(parts) == 2:
                normalized = f"{parts[0].lower()}.{parts[1].upper()}"
                if normalized in valid_categories or parts[0] in ['cs', 'math', 'stat', 'physics']:
                    return normalized

        # 模式3: Subject: ... (cs.XX)
        pattern3 = r'Subject:.*?\(([a-z\-]+\.[A-Z]+)\)'
        match = re.search(pattern3, first_page, re.IGNORECASE)
        if match:
            category = match.group(1)
            parts = category.split('.')
            if len(parts) == 2:
                return f"{parts[0].lower()}.{parts[1].upper()}"

        return None


# 全局单例
_parser: Optional[PDFParser] = None


def get_pdf_parser() -> PDFParser:
    """获取全局PDF解析器实例"""
    global _parser
    if _parser is None:
        _parser = PDFParser()
    return _parser
