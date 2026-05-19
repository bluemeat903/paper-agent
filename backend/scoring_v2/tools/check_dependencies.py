#!/usr/bin/env python3
"""
依赖检查脚本

检查运行V2评分系统所需的所有依赖
"""

import sys
import subprocess
from pathlib import Path


def check_python_version():
    """检查Python版本"""
    print("Checking Python version...")
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print(f"  ✓ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"  ✗ Python {version.major}.{version.minor}.{version.micro} (需要 >= 3.8)")
        return False


def check_package(package_name, import_name=None):
    """检查Python包是否安装"""
    if import_name is None:
        import_name = package_name

    try:
        __import__(import_name)
        print(f"  ✓ {package_name}")
        return True
    except ImportError:
        print(f"  ✗ {package_name} (未安装)")
        return False


def check_glm_api_key():
    """检查GLM API密钥"""
    import os
    print("Checking GLM API key...")
    api_key = os.getenv('GLM_API_KEY')
    if api_key:
        print(f"  ✓ GLM_API_KEY is set (length: {len(api_key)})")
        return True
    else:
        print(f"  ✗ GLM_API_KEY not set")
        print("     Please set it: export GLM_API_KEY='your_key_here'")
        return False


def check_directory_structure():
    """检查目录结构"""
    print("Checking directory structure...")
    base_dir = Path(__file__).parent.parent

    required_dirs = [
        'agents',
        'prompts',
        'rubrics',
        'output',
        'example_config',
        'tools'
    ]

    all_ok = True
    for dir_name in required_dirs:
        dir_path = base_dir / dir_name
        if dir_path.exists():
            print(f"  ✓ {dir_name}/")
        else:
            print(f"  ✗ {dir_name}/ (不存在)")
            all_ok = False

    return all_ok


def check_required_files():
    """检查必需文件"""
    print("Checking required files...")
    base_dir = Path(__file__).parent.parent

    required_files = [
        'main.py',
        'run_scoring_v2.py',
        'agents/reader.py',
        'agents/rubric_builder.py',
        'agents/single_scorer.py',
        'prompts/single_score.md'
    ]

    all_ok = True
    for file_name in required_files:
        file_path = base_dir / file_name
        if file_path.exists():
            print(f"  ✓ {file_name}")
        else:
            print(f"  ✗ {file_name} (不存在)")
            all_ok = False

    return all_ok


def main():
    print("=" * 80)
    print("V2 Scoring System - Dependency Check")
    print("=" * 80)
    print()

    results = []

    # 检查Python版本
    results.append(("Python version", check_python_version()))
    print()

    # 检查必需的Python包
    print("Checking required Python packages...")
    packages = [
        ('numpy', None),
        ('scipy', None),
        ('pymupdf', 'fitz'),
        ('tqdm', None),
    ]

    all_packages_ok = True
    for pkg_name, import_name in packages:
        if not check_package(pkg_name, import_name):
            all_packages_ok = False

    results.append(("Python packages", all_packages_ok))
    print()

    # 检查GLM API密钥
    results.append(("GLM API key", check_glm_api_key()))
    print()

    # 检查目录结构
    results.append(("Directory structure", check_directory_structure()))
    print()

    # 检查必需文件
    results.append(("Required files", check_required_files()))
    print()

    # 总结
    print("=" * 80)
    print("Summary")
    print("=" * 80)

    all_ok = all(ok for _, ok in results)

    for name, ok in results:
        status = "✓ PASS" if ok else "✗ FAIL"
        print(f"{name:30s} {status}")

    print()

    if all_ok:
        print("✓ All checks passed! You're ready to run the scoring system.")
        return 0
    else:
        print("✗ Some checks failed. Please fix the issues above.")
        print()
        print("To install missing packages:")
        print("  pip install numpy scipy pymupdf tqdm")
        print()
        print("To set GLM API key:")
        print("  export GLM_API_KEY='your_key_here'")
        return 1


if __name__ == "__main__":
    sys.exit(main())
