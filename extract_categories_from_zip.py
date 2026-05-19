"""
从papers.zip中提取并自动分类论文
"""
import zipfile
import json
import PyPDF2
import io
import re
from collections import defaultdict

def extract_category_from_pdf(pdf_bytes):
    """从PDF中提取arXiv类别"""
    try:
        pdf_file = io.BytesIO(pdf_bytes)
        reader = PyPDF2.PdfReader(pdf_file)

        # 读取第一页
        first_page = reader.pages[0].extract_text()

        # 查找arXiv ID和类别
        # 常见格式：arXiv:2510.14979v1 [cs.CV]
        pattern = r'arXiv:\d+\.\d+v\d+\s+\[([\w\.]+)\]'
        match = re.search(pattern, first_page)

        if match:
            return match.group(1)

        # 备选模式
        patterns = [
            r'\[(cs\.CV|cs\.CL|cs\.SE|math\.PR|quant-ph)\]',
            r'Subject:\s*(cs\.CV|cs\.CL|cs\.SE|math\.PR|quant-ph)',
        ]

        for pattern in patterns:
            match = re.search(pattern, first_page, re.IGNORECASE)
            if match:
                return match.group(1)

        return None

    except Exception as e:
        print(f"提取类别失败: {e}")
        return None


def extract_categories_from_zip(zip_path='papers.zip', output_file='paper_categories_corrected.json'):
    """从zip文件中提取所有PDF的类别"""

    categories = {}
    category_counts = defaultdict(int)

    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        pdf_files = [f for f in zip_ref.namelist() if f.endswith('.pdf')]

        print(f"找到 {len(pdf_files)} 个PDF文件")

        for pdf_file in pdf_files:
            filename = pdf_file.split('/')[-1]

            print(f"处理: {filename}")

            # 读取PDF内容
            pdf_bytes = zip_ref.read(pdf_file)

            # 提取类别
            category = extract_category_from_pdf(pdf_bytes)

            if category:
                categories[filename] = category
                category_counts[category] += 1
                print(f"  -> {category}")
            else:
                print(f"  -> 未找到类别")

    # 保存结果
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(categories, f, indent=2)

    print(f"\n类别统计:")
    for cat, count in sorted(category_counts.items()):
        print(f"  {cat}: {count} 篇")

    print(f"\n结果保存到: {output_file}")

    return categories


if __name__ == "__main__":
    extract_categories_from_zip()
