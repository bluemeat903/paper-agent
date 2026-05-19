"""
Test PDF×LaTeX alignment
"""
import pytest
from services.aligner import segment_latex, align, extract_plain_text


def test_segment_latex():
    """测试LaTeX段落切分"""
    latex_source = """
\section{Introduction}

Deep learning has revolutionized computer vision.

Recent advances include transformers and diffusion models.

\section{Method}

We propose a novel architecture.
"""
    
    paragraphs = segment_latex(latex_source)
    
    assert len(paragraphs) >= 3
    assert any("Deep learning" in p['text'] for p in paragraphs)
    assert all('pid' in p and 'start' in p and 'end' in p for p in paragraphs)
    print(f"✅ Segmented {len(paragraphs)} paragraphs from LaTeX")


def test_extract_plain_text():
    """测试LaTeX纯文本提取"""
    latex_block = r"The model \cite{paper2023} achieves $95\%$ accuracy on \textbf{ImageNet}."
    
    plain = extract_plain_text(latex_block)
    
    assert "cite" not in plain
    assert "textbf" not in plain
    assert "ImageNet" in plain
    print(f"✅ Extracted plain text: {plain}")


def test_align_paragraphs():
    """测试段落对齐"""
    pdf_paras = [
        {
            'pid': 'pdf_p0',
            'page': 1,
            'bbox': [100, 200, 500, 250],
            'text': 'Deep learning has revolutionized computer vision in recent years.'
        },
        {
            'pid': 'pdf_p1',
            'page': 1,
            'bbox': [100, 260, 500, 310],
            'text': 'Transformers and diffusion models are state-of-the-art approaches.'
        }
    ]
    
    tex_paras = [
        {
            'pid': 'tex_p0',
            'start': 0,
            'end': 100,
            'text': 'Deep learning revolutionized computer vision recently.',
            'raw': ''
        },
        {
            'pid': 'tex_p1',
            'start': 101,
            'end': 200,
            'text': 'Transformers and diffusion models represent state of the art.',
            'raw': ''
        }
    ]
    
    anchors = align(pdf_paras, tex_paras, threshold=70.0)
    
    assert len(anchors) >= 1  # 至少匹配一个
    assert all(a['similarity'] >= 70.0 for a in anchors)
    print(f"✅ Aligned {len(anchors)} paragraph pairs")
