"""
PDF阅读器 for Scoring V2
提取文本cues和页面图像，优先提取高价值证据
"""

import logging
import base64
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import tempfile
import re

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

logger = logging.getLogger(__name__)


class PDFReader:
    """
    PDF阅读器 - V2评分系统专用

    功能：
    1. 提取文本cues（摘要、引言、方法、结论）
    2. 提取页面图像（优先图1/2/方法框图）
    3. 智能采样（>20页时优先保留关键页）
    """

    def __init__(
        self,
        max_pages: int = 20,
        max_images: int = 5,
        dpi: int = 150,
        extract_images_from_content: bool = True
    ):
        """
        Args:
            max_pages: 最大处理页数
            max_images: 最大提取图像数
            dpi: 页面转图像的DPI
            extract_images_from_content: 是否提取嵌入的图像
        """
        if not HAS_PYMUPDF:
            raise ImportError("PyMuPDF required: pip install pymupdf")

        self.max_pages = max_pages
        self.max_images = max_images
        self.dpi = dpi
        self.extract_images_from_content = extract_images_from_content

    def read_paper(
        self,
        pdf_path: str,
        use_vision: bool = True
    ) -> Dict:
        """
        读取论文，提取文本和视觉证据

        Args:
            pdf_path: PDF文件路径
            use_vision: 是否提取图像

        Returns:
            {
                'title': str,
                'abstract': str,
                'evidence_snippets': str,  # 关键段落
                'page_images': List[str],  # base64编码的图像
                'metadata': dict
            }
        """
        if not Path(pdf_path).exists():
            logger.error(f"PDF not found: {pdf_path}")
            return self._empty_result()

        try:
            doc = fitz.open(pdf_path)
            num_pages = doc.page_count

            # 提取文本
            full_text = self._extract_full_text(doc)

            # 提取元信息
            title = self._extract_title(full_text, doc)
            abstract = self._extract_abstract(full_text)

            # 提取高价值证据片段
            evidence = self._extract_evidence_snippets(full_text, doc)

            # 提取图像（如果需要）
            page_images = []
            if use_vision:
                page_images = self._extract_page_images(doc, pdf_path)

            doc.close()

            result = {
                'title': title,
                'abstract': abstract,
                'evidence_snippets': evidence,
                'page_images': page_images,
                'metadata': {
                    'pdf_path': pdf_path,
                    'num_pages': num_pages,
                    'num_images': len(page_images)
                }
            }

            logger.info(
                f"Extracted from {Path(pdf_path).name}: "
                f"title={bool(title)}, abstract={len(abstract) if abstract else 0} chars, "
                f"evidence={len(evidence) if evidence else 0} chars, images={len(page_images)}"
            )

            return result

        except Exception as e:
            logger.error(f"Failed to read PDF {pdf_path}: {e}")
            return self._empty_result()

    def _extract_full_text(self, doc: fitz.Document) -> str:
        """提取全文"""
        pages_to_extract = min(self.max_pages, doc.page_count)
        text_parts = []

        for page_num in range(pages_to_extract):
            page = doc[page_num]
            text_parts.append(page.get_text())

        return "\n".join(text_parts)

    def _extract_title(self, full_text: str, doc: fitz.Document) -> Optional[str]:
        """提取标题"""
        # 尝试从第一页提取
        if doc.page_count > 0:
            first_page_text = doc[0].get_text()
            lines = [line.strip() for line in first_page_text.split('\n') if line.strip()]

            # 通常标题在前几行
            for line in lines[:10]:
                if len(line) > 10 and len(line) < 300 and not line.startswith('arXiv:'):
                    return line

        return None

    def _extract_abstract(self, full_text: str) -> Optional[str]:
        """提取摘要"""
        # 查找Abstract部分
        patterns = [
            r'Abstract\s*\n(.*?)\n\s*\n',
            r'ABSTRACT\s*\n(.*?)\n\s*\n',
            r'Abstract[:\.\-]\s*(.*?)\n\s*\n'
        ]

        for pattern in patterns:
            match = re.search(pattern, full_text, re.DOTALL | re.IGNORECASE)
            if match:
                abstract = match.group(1).strip()
                # 清理
                abstract = re.sub(r'\s+', ' ', abstract)
                return abstract[:1000]  # 限制长度

        return None

    def _extract_evidence_snippets(self, full_text: str, doc: fitz.Document) -> str:
        """
        提取高价值证据片段

        优先级：
        1. 方法部分（Method/Approach）
        2. 引言结尾（贡献点）
        3. 图题（Figure captions）
        4. 结论开头
        """
        snippets = []

        # 1. 提取方法部分（前500字）
        method_pattern = r'(?:Method|Approach|Methodology|Framework|Architecture)\s*\n(.*?)(?:\n\s*\n|\Z)'
        method_match = re.search(method_pattern, full_text, re.DOTALL | re.IGNORECASE)
        if method_match:
            method_text = method_match.group(1).strip()
            method_text = re.sub(r'\s+', ' ', method_text)
            snippets.append(f"[METHOD] {method_text[:500]}")

        # 2. 提取贡献点（Introduction末尾或Our contributions）
        contrib_pattern = r'(?:Our contributions?|We (?:propose|present|introduce)|Main contributions?)\s*(.*?)(?:\n\s*\n|\Z)'
        contrib_match = re.search(contrib_pattern, full_text, re.DOTALL | re.IGNORECASE)
        if contrib_match:
            contrib_text = contrib_match.group(1).strip()
            contrib_text = re.sub(r'\s+', ' ', contrib_text)
            snippets.append(f"[CONTRIBUTIONS] {contrib_text[:300]}")

        # 3. 提取图题（Figure 1, Figure 2最重要）
        figure_patterns = [
            r'Figure\s+([12])[:.\-]\s*(.*?)(?:\n|$)',
            r'Fig\.\s+([12])[:.\-]\s*(.*?)(?:\n|$)'
        ]
        for pattern in figure_patterns:
            for match in re.finditer(pattern, full_text, re.IGNORECASE):
                fig_num = match.group(1)
                caption = match.group(2).strip()
                caption = re.sub(r'\s+', ' ', caption)
                snippets.append(f"[FIG{fig_num}] {caption[:200]}")

        # 4. 提取结论开头
        conclusion_pattern = r'(?:Conclusion|Summary)\s*\n(.*?)(?:\n\s*\n|\Z)'
        conclusion_match = re.search(conclusion_pattern, full_text, re.DOTALL | re.IGNORECASE)
        if conclusion_match:
            conclusion_text = conclusion_match.group(1).strip()
            conclusion_text = re.sub(r'\s+', ' ', conclusion_text)
            snippets.append(f"[CONCLUSION] {conclusion_text[:300]}")

        return "\n\n".join(snippets)

    def _extract_page_images(self, doc: fitz.Document, pdf_path: str) -> List[str]:
        """
        提取页面图像（转为base64）

        优先级：
        1. 包含"Figure 1"/"Figure 2"的页面
        2. 包含"Method"/"Architecture"的页面
        3. 前几页
        """
        page_images = []

        # 找出高价值页面
        priority_pages = self._identify_priority_pages(doc)

        # 限制提取数量
        pages_to_extract = priority_pages[:self.max_images]

        for page_num in pages_to_extract:
            try:
                page = doc[page_num]

                # 渲染页面为图像
                mat = fitz.Matrix(self.dpi / 72, self.dpi / 72)
                pix = page.get_pixmap(matrix=mat)

                # 转为PNG bytes
                img_bytes = pix.tobytes("png")

                # 转为base64
                img_b64 = base64.b64encode(img_bytes).decode('utf-8')

                page_images.append(img_b64)

                logger.debug(f"Extracted page {page_num} as image")

            except Exception as e:
                logger.warning(f"Failed to extract page {page_num} as image: {e}")
                continue

        return page_images

    def _identify_priority_pages(self, doc: fitz.Document) -> List[int]:
        """
        识别高价值页面

        返回按优先级排序的页码列表
        """
        page_scores = []

        for page_num in range(min(self.max_pages, doc.page_count)):
            page = doc[page_num]
            text = page.get_text().lower()

            score = 0

            # 图1/图2
            if 'figure 1' in text or 'fig. 1' in text or 'fig.1' in text:
                score += 100
            if 'figure 2' in text or 'fig. 2' in text or 'fig.2' in text:
                score += 80

            # 方法/架构关键词
            if 'method' in text or 'approach' in text:
                score += 50
            if 'architecture' in text or 'framework' in text:
                score += 50
            if 'algorithm' in text:
                score += 30

            # 流程图/示意图关键词
            if 'pipeline' in text or 'workflow' in text:
                score += 40
            if 'overview' in text:
                score += 20

            # 前几页自然优先
            if page_num < 5:
                score += (5 - page_num) * 10

            page_scores.append((page_num, score))

        # 按分数排序
        page_scores.sort(key=lambda x: x[1], reverse=True)

        return [page_num for page_num, score in page_scores if score > 0]

    def _empty_result(self) -> Dict:
        """返回空结果"""
        return {
            'title': None,
            'abstract': None,
            'evidence_snippets': '',
            'page_images': [],
            'metadata': {}
        }


def test_reader():
    """测试函数"""
    reader = PDFReader(max_pages=20, max_images=3)

    # 假设有测试PDF
    test_pdf = "/path/to/test.pdf"
    if Path(test_pdf).exists():
        result = reader.read_paper(test_pdf)
        print(f"Title: {result['title']}")
        print(f"Abstract: {result['abstract'][:200]}...")
        print(f"Evidence: {result['evidence_snippets'][:500]}...")
        print(f"Images: {len(result['page_images'])}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_reader()
