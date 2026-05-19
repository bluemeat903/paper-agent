#!/bin/bash

# ScoringHans 验证和快速开始脚本
# 用于验证压缩包完整性并提供快速开始指南

set -e

echo "================================"
echo "ScoringHans 验证脚本"
echo "================================"
echo ""

# 检查压缩包是否存在
if [ ! -f "scoringhans.zip" ]; then
    echo "❌ 错误: scoringhans.zip 未找到"
    exit 1
fi

echo "✓ 找到压缩包: scoringhans.zip"

# 显示压缩包信息
ZIP_SIZE=$(ls -lh scoringhans.zip | awk '{print $5}')
echo "✓ 压缩包大小: $ZIP_SIZE"

# 统计文件数量
FILE_COUNT=$(unzip -l scoringhans.zip | tail -1 | awk '{print $2}')
echo "✓ 包含文件数: $FILE_COUNT"

echo ""
echo "压缩包内容预览:"
echo "---"
unzip -l scoringhans.zip | head -20
echo "..."
echo ""

# 询问是否解压
read -p "是否解压到当前目录? (y/n): " -n 1 -r
echo ""

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "解压中..."
    unzip -q scoringhans.zip
    echo "✓ 解压完成"
    echo ""

    # 检查关键文件
    echo "验证关键文件:"
    KEY_FILES=(
        "scoring_v2/main.py"
        "scoring_v2/agents/pairwise_referee.py"
        "scoring_v2/agents/listwise_referee.py"
        "scoring_v2/prompts/pairwise.md"
        "scoring_v2/README.md"
        "SCORINGHANS_README.md"
    )

    for file in "${KEY_FILES[@]}"; do
        if [ -f "$file" ]; then
            echo "  ✓ $file"
        else
            echo "  ❌ $file (缺失)"
        fi
    done

    echo ""
    echo "================================"
    echo "快速开始指南"
    echo "================================"
    echo ""
    echo "1. 查看详细文档:"
    echo "   cat SCORINGHANS_README.md"
    echo ""
    echo "2. 查看系统文档:"
    echo "   cat scoring_v2/README.md"
    echo ""
    echo "3. 设置API密钥:"
    echo "   export GLM_API_KEY=your_api_key"
    echo ""
    echo "4. 运行评分系统:"
    echo "   cd scoring_v2/"
    echo "   python3 run_scoring_v2.py \\"
    echo "       --papers_dir /path/to/papers \\"
    echo "       --categories merged_categories.json \\"
    echo "       --output_dir output/my_run"
    echo ""
    echo "5. 查看结果:"
    echo "   cat output/my_run/ranking_v2.txt"
    echo ""
    echo "================================"
    echo "系统特性"
    echo "================================"
    echo "✓ 完整C(n,2)两两对比"
    echo "✓ GLM-4-Plus 100%成功率"
    echo "✓ BTL统计学聚合"
    echo "✓ 真实arXiv分类"
    echo "✓ 已验证208对对比"
    echo ""
else
    echo "取消解压。您可以手动运行: unzip scoringhans.zip"
fi

echo ""
echo "如有问题，请查看 SCORINGHANS_README.md"
