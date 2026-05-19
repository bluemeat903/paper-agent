"""
PDF图片提取模块
从PDF中提取图表、图片，用于多模态分析
"""

import logging
from pathlib import Path
from typing import List, Optional, Tuple
import tempfile

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    logging.warning("PyMuPDF not available")

logger = logging.getLogger(__name__)


class PDFImageExtractor:
    """
    PDF图片提取器

    功能：
    - 提取PDF中的所有图片
    - 智能筛选（过滤小图标、logo等）
    - 按页码排序
    - 支持限制提取数量
    """

    def __init__(
        self,
        min_width: int = 200,
        min_height: int = 200,
        max_images: int = 5,
        output_format: str = "png"
    ):
        """
        初始化提取器

        Args:
            min_width: 最小图片宽度（像素）
            min_height: 最小图片高度（像素）
            max_images: 最多提取图片数
            output_format: 输出格式 (png, jpg)
        """
        if not HAS_PYMUPDF:
            raise ImportError("PyMuPDF required: pip install pymupdf")

        self.min_width = min_width
        self.min_height = min_height
        self.max_images = max_images
        self.output_format = output_format

    def extract_images(
        self,
        pdf_path: str,
        output_dir: Optional[str] = None,
        page_range: Optional[Tuple[int, int]] = None
    ) -> List[str]:
        """
        从PDF提取图片

        Args:
            pdf_path: PDF文件路径
            output_dir: 输出目录（如果为None，使用临时目录）
            page_range: 页码范围 (start, end)，如 (0, 10) 表示前10页

        Returns:
            提取的图片路径列表
        """
        if not Path(pdf_path).exists():
            logger.error(f"PDF not found: {pdf_path}")
            return []

        # 设置输出目录
        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="pdf_images_")
        else:
            Path(output_dir).mkdir(parents=True, exist_ok=True)

        extracted_images = []

        try:
            doc = fitz.open(pdf_path)

            # 确定页码范围
            if page_range:
                start_page, end_page = page_range
                end_page = min(end_page, len(doc))
            else:
                start_page, end_page = 0, min(len(doc), 20)  # 默认前20页

            logger.info(f"Extracting images from {pdf_path}, pages {start_page}-{end_page}")

            for page_num in range(start_page, end_page):
                if len(extracted_images) >= self.max_images:
                    break

                page = doc[page_num]
                image_list = page.get_images()

                for img_index, img_info in enumerate(image_list):
                    if len(extracted_images) >= self.max_images:
                        break

                    try:
                        xref = img_info[0]
                        base_image = doc.extract_image(xref)

                        # 检查图片尺寸
                        if base_image["width"] < self.min_width or base_image["height"] < self.min_height:
                            continue

                        # 保存图片
                        image_bytes = base_image["image"]
                        image_ext = base_image["ext"]

                        output_path = Path(output_dir) / f"page_{page_num+1}_img_{img_index+1}.{self.output_format}"

                        with open(output_path, "wb") as img_file:
                            img_file.write(image_bytes)

                        extracted_images.append(str(output_path))

                        logger.info(f"Extracted image: {output_path.name} ({base_image['width']}x{base_image['height']})")

                    except Exception as e:
                        logger.warning(f"Failed to extract image {img_index} from page {page_num}: {e}")

            doc.close()

            logger.info(f"Total extracted: {len(extracted_images)} images")

        except Exception as e:
            logger.error(f"PDF image extraction failed: {e}")

        return extracted_images

    def extract_page_screenshots(
        self,
        pdf_path: str,
        output_dir: Optional[str] = None,
        pages: Optional[List[int]] = None,
        dpi: int = 150
    ) -> List[str]:
        """
        提取整页截图（用于提取复杂图表、公式等）

        Args:
            pdf_path: PDF路径
            output_dir: 输出目录
            pages: 要截图的页码列表，如 [0, 1, 2] 表示前3页
            dpi: 分辨率

        Returns:
            截图路径列表
        """
        if not Path(pdf_path).exists():
            return []

        if output_dir is None:
            output_dir = tempfile.mkdtemp(prefix="pdf_screenshots_")
        else:
            Path(output_dir).mkdir(parents=True, exist_ok=True)

        screenshots = []

        try:
            doc = fitz.open(pdf_path)

            if pages is None:
                # 默认前5页
                pages = list(range(min(5, len(doc))))

            for page_num in pages:
                if page_num >= len(doc):
                    break

                page = doc[page_num]

                # 渲染页面为图片
                pix = page.get_pixmap(dpi=dpi)

                output_path = Path(output_dir) / f"page_{page_num+1}_screenshot.png"

                pix.save(str(output_path))
                screenshots.append(str(output_path))

                logger.info(f"Screenshot saved: {output_path.name}")

            doc.close()

        except Exception as e:
            logger.error(f"Page screenshot failed: {e}")

        return screenshots


def extract_paper_figures(
    pdf_path: str,
    max_figures: int = 5,
    output_dir: Optional[str] = None
) -> List[str]:
    """
    便捷函数：提取论文关键图表

    策略：
    1. 先提取嵌入的图片（过滤小图标）
    2. 如果图片不足，补充整页截图

    Args:
        pdf_path: PDF路径
        max_figures: 最多提取图表数
        output_dir: 输出目录

    Returns:
        图片路径列表
    """
    extractor = PDFImageExtractor(
        min_width=300,
        min_height=200,
        max_images=max_figures
    )

    # 提取嵌入图片
    images = extractor.extract_images(
        pdf_path,
        output_dir=output_dir,
        page_range=(0, 20)  # 前20页
    )

    # 如果图片不足，补充截图
    if len(images) < 3:
        logger.info("Not enough embedded images, adding page screenshots")
        screenshots = extractor.extract_page_screenshots(
            pdf_path,
            output_dir=output_dir,
            pages=[0, 1, 2],  # 前3页
            dpi=120
        )
        images.extend(screenshots[:max_figures - len(images)])

    return images[:max_figures]


# 全局实例
_extractor: Optional[PDFImageExtractor] = None


def get_pdf_image_extractor() -> PDFImageExtractor:
    """获取全局PDF图片提取器"""
    global _extractor
    if _extractor is None:
        _extractor = PDFImageExtractor()
    return _extractor


if __name__ == "__main__":
    # 测试
    import sys

    if len(sys.argv) > 1:
        pdf_file = sys.argv[1]
        images = extract_paper_figures(pdf_file, max_figures=3)
        print(f"Extracted {len(images)} images:")
        for img in images:
            print(f"  - {img}")
    else:
        print("Usage: python pdf_image_extractor.py <pdf_file>")
