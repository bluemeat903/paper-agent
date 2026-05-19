# V2评分系统 - 工具集

本目录包含V2评分系统的实用工具集。

## 工具列表

### 1. check_dependencies.py - 依赖检查

检查运行V2评分系统所需的所有依赖。

**用法**：
```bash
python tools/check_dependencies.py
```

**检查项**：
- Python版本（>=3.8）
- 必需的Python包（numpy, scipy, pymupdf, tqdm）
- GLM API密钥
- 目录结构
- 必需文件

**示例输出**：
```
================================================================================
V2 Scoring System - Dependency Check
================================================================================

Checking Python version...
  ✓ Python 3.11.0

Checking required Python packages...
  ✓ numpy
  ✓ scipy
  ✓ pymupdf
  ✓ tqdm

Checking GLM API key...
  ✓ GLM_API_KEY is set (length: 64)

...

✓ All checks passed! You're ready to run the scoring system.
```

---

### 2. prepare_calibration_data.py - 校准数据准备

从现有评分结果（如glm_baseline.json）中提取GT数据，生成校准配置。

**用法**：
```bash
python tools/prepare_calibration_data.py \
  --baseline /path/to/glm_baseline.json \
  --categories paper_categories.json \
  --output_dir ./calibration_output \
  --n_per_category 3
```

**参数**：
- `--baseline`: 现有评分结果路径（必需）
- `--categories`: 论文分类文件路径（必需）
- `--output_dir`: 输出目录（默认：./calibration_output）
- `--n_per_category`: 每个子类提取的论文数（默认：3）

**输出文件**：
- `calibration_data.json` - 匿名化的校准理由
- `gt_data.json` - GT排名数据

**工作流程**：
1. 加载现有评分结果
2. 按子类分组
3. 提取每个子类的top-N论文
4. 匿名化理由（移除论文名）
5. 生成两个配置文件

**示例**：
```bash
# 从V1结果中提取校准数据
python tools/prepare_calibration_data.py \
  --baseline ../glm_baseline.json \
  --categories example_config/paper_categories.json \
  --output_dir ./my_calibration \
  --n_per_category 5
```

---

### 3. compare_results.py - 结果对比

对比V1和V2的排序结果，计算相关性，生成对比报告。

**用法**：
```bash
python tools/compare_results.py \
  --v1 /path/to/glm_baseline.json \
  --v2 /path/to/glm_ranking_v2.json \
  --output comparison_report.txt \
  --threshold 10
```

**参数**：
- `--v1`: V1结果路径（必需）
- `--v2`: V2结果路径（必需）
- `--output`: 输出报告路径（默认：comparison_report.txt）
- `--threshold`: 排名差异阈值（默认：10）

**报告内容**：
1. 整体相关性（Kendall-τ, Spearman-ρ）
2. 按子类的相关性
3. 主要差异（排名变化≥阈值的论文）
4. 详细对比（包含分数和摘要）

**示例输出**：
```
================================================================================
V1 vs V2 Comparison Report
================================================================================

## Overall Statistics
Total papers compared: 48
Kendall's Tau: 0.7234 (p=1.23e-08)
Spearman's Rho: 0.8456 (p=3.45e-12)

## By Category

cs.CV (12 papers):
  Kendall's Tau: 0.7891
  Spearman's Rho: 0.8923

...

## Major Differences (rank diff >= 10)
Found 5 papers with significant ranking changes

1. 2510.12345v1
   V1: Rank #15 (Score: 72)
   V2: Rank #3 (Score: 84)
   Rank diff: 12
   ...
```

**使用场景**：
- 验证V2改进是否有效
- 找出排名变化较大的论文
- 分析不同评分方法的差异

---

### 4. batch_process.py - 批处理

批量处理多个论文批次，适合大规模评分任务。

**用法**：
```bash
python tools/batch_process.py --config batch_config.json
```

**配置文件示例** (`batch_config.json`):
```json
{
  "batches": {
    "batch1_cv_papers": {
      "papers_dir": "/path/to/batch1/papers",
      "categories": "configs/batch1_categories.json",
      "calibration": "configs/batch1_calibration.json",
      "gt": "configs/batch1_gt.json",
      "output_dir": "./output/batch1",
      "use_vision": true
    },
    "batch2_cl_papers": {
      "papers_dir": "/path/to/batch2/papers",
      "categories": "configs/batch2_categories.json",
      "output_dir": "./output/batch2",
      "use_vision": false
    }
  }
}
```

**特点**：
- 支持多个批次顺序处理
- 每个批次独立配置
- 自动生成总结报告
- 错误隔离（一个批次失败不影响其他）

**示例输出**：
```
================================================================================
Batch Processing Summary
================================================================================
Total batches: 3
Successful: 2
Failed: 1

Successful batches:
  ✓ batch1_cv_papers: 15 papers, 245.3s, top: 2510.12345v1
  ✓ batch2_cl_papers: 20 papers, 180.7s, top: 2510.67890v1

Failed batches:
  ✗ batch3_mixed: PDF directory not found
================================================================================
```

---

## 典型工作流程

### 工作流程1：首次使用V2系统

```bash
# 1. 检查依赖
python tools/check_dependencies.py

# 2. 准备配置文件
cp example_config/paper_categories.json my_categories.json
# 编辑 my_categories.json

# 3. 运行评分
python run_scoring_v2.py \
  --papers_dir /path/to/papers \
  --categories my_categories.json \
  --use_vision
```

### 工作流程2：使用校准数据

```bash
# 1. 从V1结果中提取校准数据
python tools/prepare_calibration_data.py \
  --baseline ../glm_baseline.json \
  --categories my_categories.json \
  --output_dir ./calibration

# 2. 运行V2评分（带校准）
python run_scoring_v2.py \
  --papers_dir /path/to/papers \
  --categories my_categories.json \
  --calibration ./calibration/calibration_data.json \
  --gt ./calibration/gt_data.json \
  --use_vision

# 3. 对比V1和V2结果
python tools/compare_results.py \
  --v1 ../glm_baseline.json \
  --v2 output/glm_ranking_v2.json \
  --output v1_vs_v2_report.txt
```

### 工作流程3：批量处理多个批次

```bash
# 1. 准备批处理配置
cp example_config/batch_config.json my_batch_config.json
# 编辑 my_batch_config.json

# 2. 运行批处理
python tools/batch_process.py --config my_batch_config.json

# 3. 查看各批次结果
ls -R output/
```

---

## 故障排除

### 问题：check_dependencies.py报告包缺失

**解决方案**：
```bash
pip install numpy scipy pymupdf tqdm
```

### 问题：prepare_calibration_data.py找不到论文

**原因**：baseline.json中的paper_id与categories.json不匹配

**解决方案**：
1. 检查两个文件中的paper_id格式是否一致
2. 确保baseline.json中有`category`字段或categories.json中有对应映射

### 问题：compare_results.py相关性很低（<0.5）

**可能原因**：
1. V2评分系统配置不当
2. 校准数据不足或不准确
3. V1和V2评估标准差异过大

**解决方案**：
1. 增加校准数据量
2. 检查rubric配置
3. 查看报告中的"Major Differences"部分，分析具体差异

### 问题：batch_process.py某个批次失败

**解决方案**：
1. 查看日志找出具体错误
2. 单独运行失败的批次以便调试
3. 检查该批次的配置文件是否正确

---

## 开发工具

### 添加新工具

1. 在`tools/`目录创建新的Python脚本
2. 添加执行权限：`chmod +x tools/your_tool.py`
3. 添加到本README的工具列表
4. 添加使用示例和说明

### 工具模板

```python
#!/usr/bin/env python3
"""
工具名称 - 简短描述

功能：
1. 功能1
2. 功能2
"""

import argparse
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description='工具描述')
    parser.add_argument('--input', required=True, help='输入文件')
    parser.add_argument('--output', default='output.json', help='输出文件')
    args = parser.parse_args()

    # 实现逻辑
    logger.info(f"Processing {args.input}...")
    # ...
    logger.info(f"Output saved to {args.output}")


if __name__ == "__main__":
    main()
```

---

## 许可

MIT License
