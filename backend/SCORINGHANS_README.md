# ScoringHans - 论文评分系统 V2

## 打包信息

- **包名**: scoringhans.zip
- **原始目录**: scoring_v2/
- **打包时间**: 2025-10-27
- **压缩后大小**: 105KB
- **文件数量**: 66个文件

## 核心特性

### 1. 完整的两两对比评分系统
- ✅ **C(n,2)完全配对比较**: 组内所有可能的论文对都进行比较
- ✅ **GLM-4-Plus强制使用**: 100%使用GLM-4进行判定，带重试机制（max_retries=3）
- ✅ **真实arXiv分类**: 通过arXiv API获取真实论文分类
- ✅ **BTL聚合算法**: 使用Bradley-Terry-Luce模型聚合两两对比结果

### 2. 已验证的系统性能
- **总对比数**: 208对两两对比
  - cs.CL: 28对 [C(8,2)]
  - cs.CV: 45对 [C(10,2)]
  - cs.SE: 45对 [C(10,2)]
  - quant-ph: 45对 [C(10,2)]
  - math.PR: 45对 [C(10,2)]
- **成功率**: 100% (208/208)
- **第一次尝试成功率**: 99.5% (207/208)
- **平均速度**: 7.9秒/对

### 3. 关键修复
#### 修复1: GLM-4返回格式问题
- **问题**: GLM-4响应缺少'winner'和'margin'字段
- **解决**: 在prompt中添加明确的JSON schema示例，包含格式要求和字段说明

#### 修复2: NoneType错误处理
- **问题**: abstract/title/evidence字段为None时导致切片错误
- **解决**: 添加`_safe_truncate()`方法统一处理None值
- **位置**: `pairwise_referee.py:153-157`, `listwise_referee.py:126-130`

## 目录结构

```
scoring_v2/
├── agents/                    # 核心评分代理
│   ├── pairwise_referee.py   # 两两对比裁判（已修复）
│   ├── listwise_referee.py   # 小组排序裁判（已修复）
│   ├── single_scorer.py      # 单篇评分器
│   ├── rank_aggregator.py    # BTL排序聚合器
│   ├── rubric_builder.py     # 评分规则构建器
│   ├── reader.py             # PDF阅读器
│   ├── writer.py             # 证据提取器
│   └── calibrator.py         # 分数校准器
├── prompts/                   # Prompt模板
│   ├── pairwise.md           # 两两对比prompt（含JSON schema）
│   ├── listwise.md           # 小组排序prompt
│   ├── single_score.md       # 单篇评分prompt
│   └── rule_induction.md     # 规则归纳prompt
├── rubrics/                   # 评分标准
│   ├── cs.CV.json
│   ├── cs.CL.json
│   └── quant-ph.json
├── tools/                     # 辅助工具
│   ├── batch_process.py
│   ├── check_dependencies.py
│   ├── compare_results.py
│   └── prepare_calibration_data.py
├── data/                      # 校准数据
│   ├── calibration_data.json
│   └── gt_data.json
├── main.py                    # 主Pipeline（完整两两对比版本）
├── run_scoring_v2.py          # 命令行入口
├── merged_categories.json     # 归并后的5类分类
├── arxiv_categories.json      # 原始arXiv分类
├── README.md                  # 详细文档
├── QUICKSTART.md              # 快速开始指南
└── DELIVERY_SUMMARY.md        # 交付总结

已排除（打包时）:
├── output/                    # 输出目录（大量结果文件）
├── *.log                      # 日志文件
├── __pycache__/               # Python缓存
└── .ipynb_checkpoints/        # Jupyter检查点
```

## 核心代码片段

### 完整两两对比实现
```python
# main.py:_pairwise_comparisons()
async def _pairwise_comparisons(self, category: str, paper_ids: List[str], rubric: Dict):
    """成对比较（组内完全两两对比 - 所有可能的配对）"""
    # 生成所有可能的配对 C(n,2)
    n = len(sorted_ids)
    total_pairs = n * (n - 1) // 2

    for i in range(len(sorted_ids)):
        for j in range(i + 1, len(sorted_ids)):
            # 使用带重试的compare方法（max_retries=3）
            result = await referee.compare(paper_A, paper_B, max_retries=3)
```

### 安全文本处理
```python
# pairwise_referee.py:153-157
def _safe_truncate(self, text, max_len=500):
    """安全地截取文本，处理None值"""
    if text is None:
        return 'N/A'
    return str(text)[:max_len] if text else 'N/A'
```

### GLM-4 JSON Schema示例
```python
# pairwise_referee.py:199-216
**输出要求**：请严格按照以下JSON格式输出，不要添加任何其他文字：

{
    "winner": "A",
    "margin": "clear",
    "reasons": [
        {"dimension": "innovation", "evidence": "论文A提出了全新的XXX方法"},
        {"dimension": "experiment", "evidence": "论文A的实验结果显示YYY提升"},
        {"dimension": "clarity", "evidence": "论文A的表述更清晰，结构更合理"}
    ],
    "caveats": "论文B在ZZZ方面也有一定优势"
}

注意：
- winner必须是"A"或"B"，不能是其他值
- margin必须是"slight"、"clear"或"strong"之一
- reasons必须包含至少3条理由
- 请确保输出的JSON格式完全正确，可以被直接解析
```

## 使用方法

### 1. 基本运行
```bash
cd scoring_v2/

# 设置API密钥
export GLM_API_KEY=your_api_key

# 运行完整两两对比
python3 run_scoring_v2.py \
    --papers_dir /path/to/papers \
    --categories merged_categories.json \
    --output_dir output/my_run
```

### 2. 自定义分类运行
```bash
# 创建categories.json
{
  "paper1.pdf": "cs.CV",
  "paper2.pdf": "cs.CL",
  ...
}

# 运行
python3 run_scoring_v2.py \
    --papers_dir /path/to/papers \
    --categories categories.json \
    --output_dir output/custom_run
```

### 3. 查看结果
```bash
# JSON格式（包含详细分数和理由）
cat output/my_run/glm_ranking_v2.json

# 文本排名（易读格式）
cat output/my_run/ranking_v2.txt
```

## 输出格式

### ranking_v2.txt
```
Paper Ranking (V2 Scoring System)
Generated: 2025-10-27 12:24:10
================================================================================

1. [math.PR] 2510.13733v1
   Score: 2.97/5.0

2. [cs.CV] 2510.14979v1
   Score: 2.92/5.0
   评分失败，使用默认分数

3. [quant-ph] 2510.14740v1
   Score: 2.86/5.0

...
```

### glm_ranking_v2.json
```json
{
  "2510.13733v1.pdf": {
    "score": 59,
    "detail": {
      "total_score": 59,
      "rank": 1,
      "category": "math.PR",
      "paper_id": "2510.13733v1",
      "api_model": "glm-4-plus"
    }
  },
  ...
}
```

## 已知问题和限制

1. **单篇评分阶段失败**: 部分论文（4/48）单篇评分使用默认分数，但两两对比全部成功
2. **Listwise排序回退**: 4个类别的top-5排序使用回退逻辑（不影响两两对比）
3. **差距档位单一**: 所有208对对比都判定为"clear margin"（可能需要调整档位定义）

## 依赖项

```bash
pip install arxiv zhipuai asyncio python-multipart
```

## API要求

- **GLM-4-Plus**: 用于论文评分和对比
- **arXiv API**: 用于获取真实论文分类（可选，可使用预设分类）

## 验证测试结果

最后一次完整运行（2025-10-27）:
- **总对比数**: 208对 ✅
- **GLM-4成功率**: 100% ✅
- **运行时间**: 27.5分钟
- **输出目录**: `output/full_pairwise_complete/`

## 技术亮点

1. **重试机制**: 3次重试with指数退避
2. **并发处理**: 使用asyncio异步处理多个论文
3. **Z-score归一化**: 跨类别分数对齐
4. **BTL聚合**: 统计学严谨的排序方法
5. **证据追踪**: 每个判定都有具体证据支撑

## 维护者

- 打包者: Hans Zhao
- 原始系统: scoring_v2
- 打包日期: 2025-10-27

## 更新日志

### 2025-10-27
- ✅ 添加完整C(n,2)两两对比
- ✅ 修复GLM-4 JSON格式问题
- ✅ 修复NoneType切片错误
- ✅ 集成arXiv API真实分类
- ✅ 验证208对完整对比

### 2025-10-23
- 初始scoring_v2系统创建
- 实现单篇评分、listwise排序、BTL聚合
