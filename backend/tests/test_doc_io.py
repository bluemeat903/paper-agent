"""
Tests for document import/export functionality
"""
import pytest
import tempfile
from pathlib import Path


def test_export_tex():
    """Test LaTeX export"""
    from services.doc_io import export_tex

    latex_content = r"""
\section{Introduction}
This is a test document.

\begin{equation}
E = mc^2
\end{equation}
"""

    result = export_tex(latex_content)
    assert isinstance(result, bytes)
    assert b"\\documentclass" in result
    assert b"\\section{Introduction}" in result
    assert b"E = mc^2" in result


def test_export_tex_with_template():
    """Test LaTeX export with custom template"""
    from services.doc_io import export_tex

    latex_content = r"\section{Test}"
    result = export_tex(latex_content, template="article")

    assert isinstance(result, bytes)
    assert b"{article}" in result


def test_read_md_txt():
    """Test reading .md and .txt files"""
    from services.doc_io import read_md_txt

    # Create temporary .md file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False, encoding='utf-8') as f:
        f.write("# Test Markdown\n\nThis is a test.")
        temp_path = f.name

    try:
        content = read_md_txt(temp_path)
        assert "# Test Markdown" in content
        assert "This is a test" in content
    finally:
        Path(temp_path).unlink()


def test_detect_file_type():
    """Test file type detection"""
    from services.doc_io import detect_file_type

    assert detect_file_type("test.docx") == "docx"
    assert detect_file_type("test.tex") == "tex"
    assert detect_file_type("test.md") == "md"
    assert detect_file_type("test.txt") == "txt"

    with pytest.raises(ValueError):
        detect_file_type("test.pdf")


def test_export_docx_fallback():
    """Test docx export without Pandoc"""
    from services.doc_io import export_docx

    markdown_content = """
# Test Document

This is a **test** paragraph.

## Section 2

- Item 1
- Item 2

1. First
2. Second
"""

    result = export_docx(markdown_content)
    assert isinstance(result, bytes)
    assert len(result) > 0  # Should produce non-empty docx file
