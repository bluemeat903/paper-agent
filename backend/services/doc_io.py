"""
Document import/export service
支持 .pdf, .docx, .tex, .md, .txt 的导入导出
优先使用 Pandoc（如果可用），否则降级方案
"""
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import logging

logger = logging.getLogger(__name__)

# 检测 Pandoc 是否可用
PANDOC_AVAILABLE = False
try:
    result = subprocess.run(
        ["pandoc", "--version"],
        capture_output=True,
        text=True,
        timeout=2
    )
    if result.returncode == 0:
        PANDOC_AVAILABLE = True
        logger.info("Pandoc is available for high-fidelity conversion")
except Exception:
    logger.warning("Pandoc not found, will use fallback converters")


def read_pdf(file_path: str) -> Dict[str, Any]:
    """
    读取 PDF 文件并提取文本
    优先使用 PyMuPDF (fitz)，回退到 pdfminer.six

    Returns:
        {
            'text': str,  # 提取的文本
            'pages': int,  # 页数
            'words': int,  # 字数
            'ocr_suggest': bool,  # 是否建议OCR（图片型PDF）
            'meta': dict  # 元数据
        }
    """
    result = {
        'text': '',
        'pages': 0,
        'words': 0,
        'ocr_suggest': False,
        'meta': {}
    }

    # 尝试 PyMuPDF
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(file_path)
        result['pages'] = len(doc)
        result['meta'] = doc.metadata

        text_parts = []
        total_chars = 0

        for page_num, page in enumerate(doc):
            page_text = page.get_text()
            text_parts.append(page_text)
            total_chars += len(page_text.strip())

        result['text'] = '\n'.join(text_parts)
        result['words'] = len(result['text'].split())

        # 检测是否为图片型PDF（平均每页字符数<100）
        avg_chars_per_page = total_chars / result['pages'] if result['pages'] > 0 else 0
        if avg_chars_per_page < 100:
            result['ocr_suggest'] = True
            logger.warning(f"PDF appears to be image-based (avg {avg_chars_per_page:.1f} chars/page)")

        doc.close()
        return result

    except ImportError:
        logger.warning("PyMuPDF not available, trying pdfminer.six")
    except Exception as e:
        logger.error(f"PyMuPDF failed: {e}, trying pdfminer.six")

    # 回退到 pdfminer.six
    try:
        from pdfminer.high_level import extract_text, extract_pages
        from pdfminer.layout import LAParams

        # 提取文本
        text = extract_text(file_path, laparams=LAParams())
        result['text'] = text
        result['words'] = len(text.split())

        # 计算页数
        pages = list(extract_pages(file_path))
        result['pages'] = len(pages)

        # 检测图片型PDF
        total_chars = len(text.strip())
        avg_chars_per_page = total_chars / result['pages'] if result['pages'] > 0 else 0
        if avg_chars_per_page < 100:
            result['ocr_suggest'] = True
            logger.warning(f"PDF appears to be image-based (avg {avg_chars_per_page:.1f} chars/page)")

        return result

    except ImportError:
        raise Exception("无法读取 PDF：缺少必要依赖（pymupdf 或 pdfminer.six）")
    except Exception as e:
        logger.error(f"Failed to read PDF: {e}")
        raise Exception(f"读取 PDF 文件失败: {str(e)}")


def read_pdf_with_bbox(file_path: str) -> list[Dict[str, Any]]:
    """
    读取 PDF 文件并提取带边界框的文本段落
    用于 PDF×LaTeX 对齐功能

    Returns:
        [
            {
                'page': int,
                'bbox': [x0, y0, x1, y1],
                'text': str,
                'pid': str  # paragraph id
            },
            ...
        ]
    """
    try:
        import fitz
        doc = fitz.open(file_path)
        paragraphs = []
        pid_counter = 0

        for page_num, page in enumerate(doc):
            blocks = page.get_text("dict")["blocks"]

            for block in blocks:
                if block['type'] == 0:  # text block
                    text_lines = []
                    for line in block.get('lines', []):
                        for span in line.get('spans', []):
                            text_lines.append(span['text'])

                    text = ' '.join(text_lines).strip()
                    if len(text) > 20:  # 至少20字符才算一个段落
                        paragraphs.append({
                            'page': page_num + 1,
                            'bbox': block['bbox'],
                            'text': text,
                            'pid': f'pdf_p{pid_counter}'
                        })
                        pid_counter += 1

        doc.close()
        return paragraphs

    except Exception as e:
        logger.error(f"Failed to extract PDF with bbox: {e}")
        raise Exception(f"提取 PDF 段落失败: {str(e)}")


def read_docx(file_path: str) -> str:
    """
    读取 .docx 文件并转为 Markdown
    优先 Pandoc，降级 python-docx
    """
    if PANDOC_AVAILABLE:
        try:
            result = subprocess.run(
                ["pandoc", file_path, "-f", "docx", "-t", "markdown", "--wrap=none"],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                return result.stdout
        except Exception as e:
            logger.warning(f"Pandoc conversion failed: {e}, falling back")

    # 降级方案：python-docx
    try:
        from docx import Document
        doc = Document(file_path)
        lines = []
        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue
            # 简单处理标题级别
            if para.style.name.startswith('Heading'):
                level = para.style.name.replace('Heading ', '')
                if level.isdigit():
                    lines.append(f"{'#' * int(level)} {text}")
                else:
                    lines.append(f"## {text}")
            else:
                lines.append(text)
            lines.append("")  # 段落间空行
        return "\n".join(lines)
    except ImportError:
        logger.error("python-docx not installed, cannot read .docx")
        raise Exception("无法读取 .docx 文件：缺少必要依赖")
    except Exception as e:
        logger.error(f"Failed to read .docx: {e}")
        raise Exception(f"读取 .docx 文件失败: {str(e)}")


def read_tex(file_path: str) -> str:
    """读取 .tex 文件为纯文本"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Failed to read .tex: {e}")
        raise Exception(f"读取 .tex 文件失败: {str(e)}")


def read_md_txt(file_path: str) -> str:
    """读取 .md 或 .txt 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logger.error(f"Failed to read text file: {e}")
        raise Exception(f"读取文件失败: {str(e)}")


def export_docx(markdown_text: str) -> bytes:
    """
    将 Markdown 导出为 .docx
    优先 Pandoc，降级 python-docx
    """
    if PANDOC_AVAILABLE:
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as md_file:
                md_file.write(markdown_text)
                md_path = md_file.name

            with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as docx_file:
                docx_path = docx_file.name

            result = subprocess.run(
                ["pandoc", md_path, "-f", "markdown", "-t", "docx", "-o", docx_path],
                capture_output=True,
                timeout=15
            )

            if result.returncode == 0:
                with open(docx_path, 'rb') as f:
                    docx_bytes = f.read()
                os.unlink(md_path)
                os.unlink(docx_path)
                return docx_bytes
        except Exception as e:
            logger.warning(f"Pandoc export failed: {e}, falling back")
            if 'md_path' in locals():
                try:
                    os.unlink(md_path)
                except:
                    pass
            if 'docx_path' in locals():
                try:
                    os.unlink(docx_path)
                except:
                    pass

    # 降级方案：python-docx（简单转换）
    try:
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

        doc = Document()
        lines = markdown_text.split('\n')

        for line in lines:
            line = line.rstrip()
            if not line:
                continue

            # 处理标题
            heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            if heading_match:
                level = len(heading_match.group(1))
                title_text = heading_match.group(2)
                doc.add_heading(title_text, level=min(level, 3))
                continue

            # 处理列表
            if line.startswith('- ') or line.startswith('* '):
                p = doc.add_paragraph(line[2:], style='List Bullet')
                continue

            if re.match(r'^\d+\.\s', line):
                p = doc.add_paragraph(re.sub(r'^\d+\.\s', '', line), style='List Number')
                continue

            # 普通段落
            p = doc.add_paragraph(line)

        # 保存到内存
        with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as tmp:
            doc.save(tmp.name)
            tmp_path = tmp.name

        with open(tmp_path, 'rb') as f:
            docx_bytes = f.read()

        os.unlink(tmp_path)
        return docx_bytes

    except ImportError:
        raise Exception("无法导出 .docx：缺少必要依赖（python-docx）")
    except Exception as e:
        logger.error(f"Failed to export .docx: {e}")
        raise Exception(f"导出 .docx 失败: {str(e)}")


def export_tex(latex_text: str, template: str = "article") -> bytes:
    """
    导出 .tex 文件
    简单包装：添加文档类和必要宏包
    """
    # 检查是否已有完整文档结构
    if r'\documentclass' in latex_text and r'\begin{document}' in latex_text:
        # 已有完整结构，直接返回
        return latex_text.encode('utf-8')

    # 添加基本模板
    full_doc = f"""\\documentclass[11pt,a4paper]{{{template}}}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{amsmath,amssymb,amsthm}}
\\usepackage{{graphicx}}
\\usepackage{{hyperref}}
\\usepackage{{cite}}

\\title{{论文标题}}
\\author{{作者}}
\\date{{\\today}}

\\begin{{document}}

\\maketitle

{latex_text}

\\end{{document}}
"""
    return full_doc.encode('utf-8')


def detect_file_type(filename: str) -> str:
    """检测文件类型"""
    ext = Path(filename).suffix.lower()
    if ext in ['.pdf']:
        return 'pdf'
    elif ext in ['.docx']:
        return 'docx'
    elif ext in ['.tex', '.latex']:
        return 'tex'
    elif ext in ['.md', '.markdown']:
        return 'md'
    elif ext in ['.txt']:
        return 'txt'
    else:
        raise ValueError(f"不支持的文件类型: {ext}")


def import_file(file_path: str, mode: str = "auto") -> Tuple[str, str, Dict[str, Any]]:
    """
    导入文件并返回文本内容、推荐模式和元数据

    Returns:
        (content, recommended_mode, metadata)
    """
    file_type = detect_file_type(file_path)
    metadata = {'type': file_type}

    if file_type == 'pdf':
        pdf_result = read_pdf(file_path)
        content = pdf_result['text']
        recommended_mode = "doc"
        metadata.update({
            'pages': pdf_result['pages'],
            'words': pdf_result['words'],
            'ocr_suggest': pdf_result['ocr_suggest']
        })
    elif file_type == 'docx':
        content = read_docx(file_path)
        recommended_mode = "doc"
        metadata['words'] = len(content.split())
    elif file_type == 'tex':
        content = read_tex(file_path)
        recommended_mode = "latex"
        metadata['words'] = len(content.split())
    elif file_type in ['md', 'txt']:
        content = read_md_txt(file_path)
        # 检测内容中是否有大量 LaTeX 语法
        latex_pattern_count = len(re.findall(r'\\[a-zA-Z]+\{', content))
        recommended_mode = "latex" if latex_pattern_count > 10 else "doc"
        metadata['words'] = len(content.split())
    else:
        raise ValueError(f"不支持的文件类型: {file_type}")

    return content, recommended_mode, metadata
