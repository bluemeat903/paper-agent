"""
PDF reader and text extraction
"""
import re
import fitz  # PyMuPDF
from typing import Dict, List


def extract_text_from_pdf(pdf_path: str, max_pages: int = 20) -> Dict[str, str]:
    """
    Extract text from PDF with focus on key sections

    Args:
        pdf_path: Path to PDF file
        max_pages: Maximum pages to extract (focus on early pages)

    Returns:
        Dictionary with extracted sections
    """
    doc = fitz.open(pdf_path)

    result = {
        "title": "",
        "abstract": "",
        "introduction": "",
        "method_sections": "",
        "conclusions": "",
        "full_text": "",
    }

    # Extract text from pages
    pages_text = []
    for i, page in enumerate(doc):
        if i >= max_pages:
            break
        pages_text.append(page.get_text())

    full_text = "\n".join(pages_text)
    result["full_text"] = full_text

    # Try to extract title (usually first non-empty line or large font)
    first_page = pages_text[0] if pages_text else ""
    lines = first_page.split('\n')
    for line in lines[:10]:
        line = line.strip()
        if len(line) > 10 and len(line) < 200:
            result["title"] = line
            break

    # Extract abstract
    abstract_match = re.search(
        r'(?:Abstract|ABSTRACT)[:\s]*(.*?)(?:\n\n|\n1\s+Introduction|Introduction)',
        full_text,
        re.DOTALL | re.IGNORECASE
    )
    if abstract_match:
        result["abstract"] = abstract_match.group(1).strip()[:1000]

    # Extract introduction
    intro_match = re.search(
        r'(?:1\s+Introduction|Introduction)[:\s]*(.*?)(?:\n2\s+|\n\n[A-Z])',
        full_text,
        re.DOTALL | re.IGNORECASE
    )
    if intro_match:
        result["introduction"] = intro_match.group(1).strip()[:1500]

    # Extract method sections (sections 2-4 typically)
    method_text = []
    for section_num in [2, 3, 4]:
        section_match = re.search(
            rf'\n{section_num}\s+(.*?)(?:\n{section_num+1}\s+|\Z)',
            full_text,
            re.DOTALL
        )
        if section_match:
            method_text.append(section_match.group(0)[:1000])
    result["method_sections"] = "\n".join(method_text)

    doc.close()
    return result


def extract_evidence_snippets(extracted_text: Dict[str, str], max_length: int = 1000) -> str:
    """
    Create evidence snippets from extracted text (enhanced v2)

    Args:
        extracted_text: Dictionary from extract_text_from_pdf
        max_length: Maximum length of evidence snippet (increased to 1000)

    Returns:
        Combined evidence snippet focusing on key innovation points
    """
    snippets = []
    full_text = extracted_text.get("full_text", "")

    # Abstract (most important, keep full)
    if extracted_text["abstract"]:
        snippets.append(f"ABSTRACT: {extracted_text['abstract'][:400]}")

    # Try to extract contributions/main results
    contrib_match = re.search(
        r'(?:(?:Our |Main )?Contributions?|Main Results?)[:\s]*((?:.*?\n){1,8})',
        full_text,
        re.IGNORECASE
    )
    if contrib_match:
        contrib_text = contrib_match.group(1).strip()[:300]
        snippets.append(f"CONTRIBUTIONS: {contrib_text}")

    # Try to extract figure 1 caption/description
    fig1_match = re.search(
        r'(?:Figure 1[:\.]|Fig\. 1[:\.])(.*?)(?:Figure 2|Fig\. 2|\n\n)',
        full_text,
        re.DOTALL | re.IGNORECASE
    )
    if fig1_match:
        fig1_text = fig1_match.group(1).strip()[:250]
        snippets.append(f"FIGURE 1: {fig1_text}")

    # Introduction (focus on problem statement and approach)
    if extracted_text["introduction"]:
        snippets.append(f"INTRODUCTION: {extracted_text['introduction'][:300]}")

    # Method sections (key technical details)
    if extracted_text["method_sections"]:
        snippets.append(f"METHODS: {extracted_text['method_sections'][:300]}")

    evidence = "\n\n".join(snippets)

    # Truncate to max_length
    if len(evidence) > max_length:
        evidence = evidence[:max_length] + "..."

    return evidence


def get_paper_metadata(pdf_path: str) -> Dict[str, str]:
    """
    Extract metadata from PDF

    Args:
        pdf_path: Path to PDF file

    Returns:
        Dictionary with title, authors, etc.
    """
    extracted = extract_text_from_pdf(pdf_path, max_pages=5)

    return {
        "title": extracted["title"],
        "abstract": extracted["abstract"],
        "paper_id": pdf_path.split('/')[-1].replace('.pdf', ''),
    }
