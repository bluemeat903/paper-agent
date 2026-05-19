"""
Test PDF reading functionality
"""
import pytest
import os
from services.doc_io import read_pdf


def test_read_pdf_text_based():
    """测试可复制文本PDF的解析"""
    # 这里使用一个示例PDF（需要实际文件）
    # 假设有一个测试PDF文件
    sample_pdf = "tests/fixtures/sample.pdf"
    
    if os.path.exists(sample_pdf):
        result = read_pdf(sample_pdf)
        
        assert result['text'] is not None
        assert len(result['text']) > 0
        assert result['pages'] > 0
        assert result['words'] > 0
        assert result['ocr_suggest'] == False  # 文本型PDF不需要OCR


def test_read_pdf_image_based_detection():
    """测试图片型PDF的检测"""
    # 模拟图片型PDF（少量文本）
    sample_image_pdf = "tests/fixtures/image_sample.pdf"
    
    if os.path.exists(sample_image_pdf):
        result = read_pdf(sample_image_pdf)
        
        # 图片型PDF应该返回ocr_suggest=True
        assert result['ocr_suggest'] == True
        print(f"✅ Image-based PDF detected: {result['pages']} pages, avg {result['words']/result['pages']:.1f} words/page")


def test_read_pdf_nonexistent():
    """测试不存在的PDF文件"""
    with pytest.raises(Exception):
        read_pdf("nonexistent.pdf")
