"""
文件上传解析服务：支持 PDF、DOCX、Markdown、TXT
"""
import os
import re
import logging
from typing import Optional, Tuple
from pathlib import Path
import tempfile

# PDF 解析
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

# DOCX 解析
try:
    from docx import Document
    HAS_PYTHON_DOCX = True
except ImportError:
    HAS_PYTHON_DOCX = False

# 字符编码检测
try:
    import chardet
    HAS_CHARDET = True
except ImportError:
    HAS_CHARDET = False

from services.glm_client import get_glm_client

logger = logging.getLogger(__name__)

# 文件大小限制：20MB
MAX_FILE_SIZE = 20 * 1024 * 1024
# 文本最大字符数：40k
MAX_TEXT_LENGTH = 40000
# 分块大小（用于长文本）
CHUNK_SIZE = 8000


def validate_file(file_path: str, allowed_extensions: list[str]) -> Tuple[bool, Optional[str]]:
    """
    验证文件大小和格式

    Args:
        file_path: 文件路径
        allowed_extensions: 允许的扩展名列表

    Returns:
        (is_valid, error_message)
    """
    # 检查文件是否存在
    if not os.path.exists(file_path):
        return False, "文件不存在"

    # 检查文件大小
    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE:
        return False, f"文件大小超过限制（最大 {MAX_FILE_SIZE // (1024*1024)}MB）"

    if file_size == 0:
        return False, "文件为空"

    # 检查扩展名
    ext = Path(file_path).suffix.lower()
    if ext not in allowed_extensions:
        return False, f"不支持的文件格式，仅支持：{', '.join(allowed_extensions)}"

    return True, None


def clean_text(text: str) -> str:
    """
    清理文本：去除控制字符、合并多余空格

    Args:
        text: 原始文本

    Returns:
        清理后的文本
    """
    if not text:
        return ""

    # 去除控制字符（保留换行和制表符）
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)

    # 合并多个空格为一个
    text = re.sub(r' +', ' ', text)

    # 合并多个换行为最多两个
    text = re.sub(r'\n{3,}', '\n\n', text)

    # 去除首尾空白
    text = text.strip()

    return text


def extract_text_from_pdf(file_path: str) -> str:
    """
    从 PDF 提取纯文本

    Args:
        file_path: PDF 文件路径

    Returns:
        提取的文本
    """
    if not HAS_PYMUPDF:
        raise ImportError("需要安装 PyMuPDF：pip install pymupdf")

    try:
        doc = fitz.open(file_path)
        text_parts = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            if text:
                text_parts.append(text)

        doc.close()

        full_text = "\n".join(text_parts)
        return clean_text(full_text)

    except Exception as e:
        logger.error(f"PDF 解析失败: {e}")
        raise ValueError(f"PDF 解析失败: {str(e)}")


def extract_text_from_docx(file_path: str) -> str:
    """
    从 DOCX 提取纯文本

    Args:
        file_path: DOCX 文件路径

    Returns:
        提取的文本
    """
    if not HAS_PYTHON_DOCX:
        raise ImportError("需要安装 python-docx：pip install python-docx")

    try:
        doc = Document(file_path)
        paragraphs = []

        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)

        full_text = "\n".join(paragraphs)
        return clean_text(full_text)

    except Exception as e:
        logger.error(f"DOCX 解析失败: {e}")
        raise ValueError(f"DOCX 解析失败: {str(e)}")


def extract_text_from_markdown(file_path: str) -> str:
    """
    从 Markdown 提取纯文本（去除标记）

    Args:
        file_path: Markdown 文件路径

    Returns:
        提取的文本
    """
    try:
        # 尝试检测编码
        with open(file_path, 'rb') as f:
            raw_data = f.read()

        if HAS_CHARDET:
            detected = chardet.detect(raw_data)
            encoding = detected['encoding'] or 'utf-8'
        else:
            encoding = 'utf-8'

        # 读取文本
        text = raw_data.decode(encoding, errors='ignore')

        # 去除常见 Markdown 标记
        # 去除代码块
        text = re.sub(r'```[\s\S]*?```', '', text)
        text = re.sub(r'`[^`]+`', '', text)

        # 去除标题标记
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)

        # 去除链接（保留文本）
        text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)

        # 去除图片
        text = re.sub(r'!\[([^\]]*)\]\([^\)]+\)', '', text)

        # 去除粗体/斜体标记
        text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
        text = re.sub(r'\*([^\*]+)\*', r'\1', text)
        text = re.sub(r'__([^_]+)__', r'\1', text)
        text = re.sub(r'_([^_]+)_', r'\1', text)

        return clean_text(text)

    except Exception as e:
        logger.error(f"Markdown 解析失败: {e}")
        raise ValueError(f"Markdown 解析失败: {str(e)}")


def extract_text_from_txt(file_path: str) -> str:
    """
    从 TXT 读取纯文本

    Args:
        file_path: TXT 文件路径

    Returns:
        文本内容
    """
    try:
        # 尝试检测编码
        with open(file_path, 'rb') as f:
            raw_data = f.read()

        if HAS_CHARDET:
            detected = chardet.detect(raw_data)
            encoding = detected['encoding'] or 'utf-8'
        else:
            encoding = 'utf-8'

        text = raw_data.decode(encoding, errors='ignore')
        return clean_text(text)

    except Exception as e:
        logger.error(f"TXT 读取失败: {e}")
        raise ValueError(f"TXT 读取失败: {str(e)}")


async def compress_text_chunks(text: str) -> str:
    """
    压缩长文本：分块摘要后合并（Map-Reduce）

    Args:
        text: 长文本

    Returns:
        压缩后的文本
    """
    if len(text) <= MAX_TEXT_LENGTH:
        return text

    logger.info(f"文本过长（{len(text)} 字符），开始分块压缩...")

    # 分块
    chunks = []
    for i in range(0, len(text), CHUNK_SIZE):
        chunk = text[i:i + CHUNK_SIZE]
        if chunk.strip():
            chunks.append(chunk)

    logger.info(f"分为 {len(chunks)} 个块")

    # 为每个块生成摘要
    client = get_glm_client()
    chunk_summaries = []

    for idx, chunk in enumerate(chunks):
        try:
            prompt = f"""请用中文总结以下文本内容（4-6 句话，保留关键信息）：

{chunk}

总结："""

            messages = [{"role": "user", "content": prompt}]
            response = await client.chat(
                messages,
                model="glm-4-flash",
                temperature=0.3,
                max_tokens=300
            )

            summary = response.strip()
            if summary:
                chunk_summaries.append(f"[块 {idx+1}] {summary}")
                logger.info(f"块 {idx+1} 摘要完成（{len(summary)} 字符）")

        except Exception as e:
            logger.warning(f"块 {idx+1} 摘要失败: {e}")
            # 失败则截取原文前部分
            chunk_summaries.append(chunk[:500] + "...")

    # 合并所有摘要
    compressed = "\n\n".join(chunk_summaries)
    logger.info(f"压缩完成：{len(text)} -> {len(compressed)} 字符")

    return compressed


async def extract_title_and_abstract(
    text: str,
    prefer_title: Optional[str] = None,
    prefer_abstract: Optional[str] = None
) -> Tuple[str, str]:
    """
    从文本中提取标题和摘要

    Args:
        text: 文档文本
        prefer_title: 用户提供的标题（优先使用）
        prefer_abstract: 用户提供的摘要（优先使用）

    Returns:
        (title, abstract)
    """
    # 如果用户已提供，直接使用
    if prefer_title and prefer_abstract:
        return prefer_title, prefer_abstract

    # 压缩文本（如果过长）
    condensed_text = await compress_text_chunks(text)

    client = get_glm_client()

    # 提取标题
    if not prefer_title:
        try:
            # 尝试从文档首部推断
            first_lines = text[:500]

            title_prompt = f"""请从以下文档开头提取论文标题（仅输出标题，不要其他解释）：

{first_lines}

标题："""

            messages = [{"role": "user", "content": title_prompt}]
            title_response = await client.chat(
                messages,
                model="glm-4-flash",
                temperature=0.1,
                max_tokens=100
            )

            extracted_title = title_response.strip()
            # 去除常见前缀
            extracted_title = re.sub(r'^(标题[:：]|Title[:：])\s*', '', extracted_title, flags=re.IGNORECASE)
            prefer_title = extracted_title if extracted_title else "未命名文档"

            logger.info(f"提取标题: {prefer_title}")

        except Exception as e:
            logger.warning(f"标题提取失败: {e}")
            prefer_title = "未命名文档"

    # 提取摘要
    if not prefer_abstract:
        try:
            abstract_prompt = f"""请为以下论文生成一个简洁的中文摘要（150-250 字，包含：研究背景、主要方法、核心贡献、实验结果）：

{condensed_text[:3000]}

中文摘要："""

            messages = [{"role": "user", "content": abstract_prompt}]
            abstract_response = await client.chat(
                messages,
                model="glm-4-flash",
                temperature=0.3,
                max_tokens=400
            )

            prefer_abstract = abstract_response.strip()
            logger.info(f"生成摘要: {len(prefer_abstract)} 字符")

        except Exception as e:
            logger.warning(f"摘要生成失败: {e}")
            # 失败则使用文档前部分
            prefer_abstract = condensed_text[:500] + "..."

    return prefer_title, prefer_abstract


async def parse_uploaded_file(
    file_path: str,
    filename: str,
    prefer_title: Optional[str] = None,
    prefer_abstract: Optional[str] = None
) -> dict:
    """
    解析上传的文件

    Args:
        file_path: 文件路径
        filename: 原始文件名
        prefer_title: 用户提供的标题（可选）
        prefer_abstract: 用户提供的摘要（可选）

    Returns:
        {
            "title": str,
            "abstract": str,
            "full_text": str,
            "word_count": int,
            "success": bool,
            "error": Optional[str]
        }
    """
    try:
        # 确定文件类型
        ext = Path(filename).suffix.lower()
        allowed_extensions = ['.pdf', '.docx', '.md', '.txt']

        # 验证文件
        is_valid, error_msg = validate_file(file_path, allowed_extensions)
        if not is_valid:
            return {
                "success": False,
                "error": error_msg
            }

        # 提取文本
        logger.info(f"开始解析文件: {filename} ({ext})")

        if ext == '.pdf':
            full_text = extract_text_from_pdf(file_path)
        elif ext == '.docx':
            full_text = extract_text_from_docx(file_path)
        elif ext == '.md':
            full_text = extract_text_from_markdown(file_path)
        elif ext == '.txt':
            full_text = extract_text_from_txt(file_path)
        else:
            return {
                "success": False,
                "error": f"不支持的文件格式: {ext}"
            }

        if not full_text or len(full_text) < 50:
            return {
                "success": False,
                "error": "文件内容为空或过短"
            }

        # 提取标题和摘要
        title, abstract = await extract_title_and_abstract(
            full_text,
            prefer_title=prefer_title,
            prefer_abstract=prefer_abstract
        )

        # 统计字数
        word_count = len(full_text)

        logger.info(f"解析成功: {title} ({word_count} 字符)")

        return {
            "success": True,
            "title": title,
            "abstract": abstract,
            "full_text": full_text[:MAX_TEXT_LENGTH],  # 限制长度
            "word_count": word_count,
            "error": None
        }

    except Exception as e:
        logger.error(f"文件解析失败: {e}")
        return {
            "success": False,
            "error": f"文件解析失败: {str(e)}"
        }
