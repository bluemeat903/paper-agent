"""
PDF×LaTeX 段落对齐服务
使用 rapidfuzz 进行文本相似度匹配
"""
import re
import logging
from typing import List, Dict, Any, Optional
from rapidfuzz import fuzz
from services.doc_io import read_pdf_with_bbox

logger = logging.getLogger(__name__)


def segment_latex(latex_source: str) -> List[Dict[str, Any]]:
    """
    将 LaTeX 源码切分为段落

    切分策略：
    - 章节标题（\section, \subsection等）
    - 空行分隔的段落
    - \begin{...}/\end{...} 环境

    Returns:
        [
            {
                'pid': str,  # 段落ID
                'start': int,  # 起始字符位置
                'end': int,    # 结束字符位置
                'text': str,   # 纯文本内容（去除LaTeX命令）
                'raw': str     # 原始LaTeX代码
            },
            ...
        ]
    """
    paragraphs = []
    pid_counter = 0

    # 移除注释
    latex_no_comments = re.sub(r'%.*$', '', latex_source, flags=re.MULTILINE)

    # 按空行分割
    blocks = re.split(r'\n\s*\n', latex_no_comments)

    current_pos = 0
    for block in blocks:
        block = block.strip()
        if not block or len(block) < 20:
            current_pos += len(block) + 2  # +2 for \n\n
            continue

        # 查找原始位置
        start = latex_source.find(block, current_pos)
        if start == -1:
            current_pos += len(block) + 2
            continue

        end = start + len(block)

        # 提取纯文本（移除LaTeX命令）
        text = extract_plain_text(block)

        if len(text) > 20:  # 至少20字符
            paragraphs.append({
                'pid': f'tex_p{pid_counter}',
                'start': start,
                'end': end,
                'text': text,
                'raw': block
            })
            pid_counter += 1

        current_pos = end + 2

    return paragraphs


def extract_plain_text(latex_block: str) -> str:
    """
    从 LaTeX 块中提取纯文本

    移除：
    - 命令（\command{...}）
    - 数学公式（$...$, \[...\], \\begin{equation}...\\end{equation}）
    - 注释（%...）
    """
    text = latex_block

    # 移除注释
    text = re.sub(r'%.*$', '', text, flags=re.MULTILINE)

    # 移除数学环境
    text = re.sub(r'\$\$.*?\$\$', ' ', text, flags=re.DOTALL)  # $$...$$
    text = re.sub(r'\$[^\$]+?\$', ' ', text)  # $...$
    text = re.sub(r'\\begin\{equation\*?\}.*?\\end\{equation\*?\}', ' ', text, flags=re.DOTALL)
    text = re.sub(r'\\\[.*?\\\]', ' ', text, flags=re.DOTALL)  # \[...\]
    text = re.sub(r'\\\(.*?\\\)', ' ', text)  # \(...\)

    # 移除常见LaTeX命令（保留内容）
    text = re.sub(r'\\(text|emph|textbf|textit|texttt|underline)\{([^\}]+)\}', r'\2', text)
    text = re.sub(r'\\(title|author|section|subsection|subsubsection|chapter|paragraph)\{([^\}]+)\}', r'\2', text)

    # 移除其他命令
    text = re.sub(r'\\[a-zA-Z]+(\[.*?\])?\{[^\}]*\}', ' ', text)  # \command[opt]{arg}
    text = re.sub(r'\\[a-zA-Z]+', ' ', text)  # \command

    # 移除特殊字符
    text = re.sub(r'[\\{}\[\]]', ' ', text)

    # 规范化空白
    text = re.sub(r'\s+', ' ', text).strip()

    return text


def align(
    pdf_paragraphs: List[Dict[str, Any]],
    tex_paragraphs: List[Dict[str, Any]],
    threshold: float = 70.0
) -> List[Dict[str, Any]]:
    """
    对齐 PDF 和 LaTeX 段落

    使用 rapidfuzz 计算相似度，生成映射关系

    Args:
        pdf_paragraphs: PDF段落列表
        tex_paragraphs: LaTeX段落列表
        threshold: 相似度阈值（0-100），默认70

    Returns:
        [
            {
                'pdf': {
                    'pid': str,
                    'page': int,
                    'bbox': [x0, y0, x1, y1],
                    'text': str
                },
                'tex': {
                    'pid': str,
                    'start': int,
                    'end': int,
                    'text': str
                },
                'similarity': float  # 0-100
            },
            ...
        ]
    """
    anchors = []

    # 用于跟踪已匹配的段落（避免重复匹配）
    matched_tex = set()

    for pdf_para in pdf_paragraphs:
        pdf_text = pdf_para['text'].lower().strip()
        if len(pdf_text) < 20:
            continue

        best_match = None
        best_score = 0.0

        for tex_para in tex_paragraphs:
            if tex_para['pid'] in matched_tex:
                continue

            tex_text = tex_para['text'].lower().strip()
            if len(tex_text) < 20:
                continue

            # 使用 token_set_ratio（对单词顺序不敏感）
            score = fuzz.token_set_ratio(pdf_text, tex_text)

            # 也计算 partial_ratio（部分匹配）
            partial_score = fuzz.partial_ratio(pdf_text, tex_text)

            # 综合得分
            combined_score = (score * 0.6 + partial_score * 0.4)

            if combined_score > best_score and combined_score >= threshold:
                best_score = combined_score
                best_match = tex_para

        if best_match:
            matched_tex.add(best_match['pid'])
            anchors.append({
                'pdf': {
                    'pid': pdf_para['pid'],
                    'page': pdf_para['page'],
                    'bbox': pdf_para['bbox'],
                    'text': pdf_para['text'][:200]  # 只保留前200字符
                },
                'tex': {
                    'pid': best_match['pid'],
                    'start': best_match['start'],
                    'end': best_match['end'],
                    'text': best_match['text'][:200]
                },
                'similarity': round(best_score, 2)
            })

    logger.info(f"Aligned {len(anchors)} paragraph pairs (threshold={threshold})")
    return anchors


def align_from_files(
    pdf_path: str,
    latex_source: str,
    threshold: float = 70.0
) -> Dict[str, Any]:
    """
    从文件路径和LaTeX源码执行对齐

    Args:
        pdf_path: PDF文件路径
        latex_source: LaTeX源代码
        threshold: 相似度阈值

    Returns:
        {
            'anchors': List[...],
            'pdf_paragraph_count': int,
            'tex_paragraph_count': int,
            'matched_count': int
        }
    """
    # 提取PDF段落
    pdf_paragraphs = read_pdf_with_bbox(pdf_path)

    # 切分LaTeX段落
    tex_paragraphs = segment_latex(latex_source)

    # 执行对齐
    anchors = align(pdf_paragraphs, tex_paragraphs, threshold)

    return {
        'anchors': anchors,
        'pdf_paragraph_count': len(pdf_paragraphs),
        'tex_paragraph_count': len(tex_paragraphs),
        'matched_count': len(anchors)
    }
