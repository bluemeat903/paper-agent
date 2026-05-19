# Scoring System V2

基于校准的多维度论文评分与排序系统

## 系统架构

本系统实现了一套完整的论文评分流水线，包括：

1. **多模态证据提取**：从PDF中提取文本和图像证据
2. **规则库构建**：从校准数据中归纳评分规则
3. **6维度评分**：
   - Architecture/Primitive（架构与原语）
   - Alignment/Post-train（对齐与后训练）
   - Reasoning/Method（推理范式与方法学）
   - Engineering/Practicality（工程可用性）
   - Evidence/Reproducibility（证据与可复现性）
   - Responsibility/Fairness（责任与公平）
4. **三段式评分**：单篇 → 成对比较 → 小组排序
5. **BTL/PL聚合**：Bradley-Terry-Luce和Plackett-Luce模型
6. **子类内分散**：确保相邻论文有明显区分
7. **跨类对齐**：z-score标准化
8. **参数校准**：基于GT数据优化α和维度权重

## 目录结构

```
scoring_v2/
├── agents/              # 核心组件
│   ├── reader.py        # PDF阅读器
│   ├── rubric_builder.py    # 规则库构建
│   ├── single_scorer.py     # 单篇评分
│   ├── pairwise_referee.py  # 成对比较
│   ├── listwise_referee.py  # 小组排序
│   ├── rank_aggregator.py   # 排序聚合
│   ├── calibrator.py        # 参数校准
│   └── writer.py            # 结果输出
├── prompts/         # Prompt模板
│   ├── rule_induction.md
│   ├── single_score.md
│   ├── pairwise.md
│   └── listwise.md
├── rubrics/         # 规则库（自动生成）
├── output/          # 输出结果
├── main.py          # 主流水线
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
pip install numpy scipy pymupdf tqdm
```

### 2. 准备数据

#### 论文PDF
将论文PDF放在统一目录，命名格式：`{paper_id}.pdf`

#### 论文分类
创建 `paper_categories.json`：
```json
{
  "2510.12345v1": "cs.CV",
  "2510.67890v1": "cs.CL",
  "2510.11111v1": "math.PR"
}
```

#### 校准数据（可选）
创建 `calibration_data.json`：
```json
{
  "cs.CV": [
    "该论文提出了原生VLM架构，引入Native-RoPE和两段式组织，属于架构/原语级创新",
    "该论文提出以真视频作win样本的DPO型后训练方法，属于对齐新范式",
    "该论文系统化实现视觉CoT落地数学推理，有两阶段数据和基准"
  ],
  "cs.CL": [
    "该论文提出测试时标定策略，降低推理成本，属于推理范式创新",
    "该论文引入验证器预算感知机制，实用价值高"
  ]
}
```

#### GT数据（可选，用于校准）
创建 `gt_data.json`：
```json
[
  {"id": "2510.12345v1", "rank": 1, "category": "cs.CV"},
  {"id": "2510.67890v1", "rank": 2, "category": "cs.CV"},
  {"id": "2510.11111v1", "rank": 1, "category": "math.PR"}
]
```

### 3. 运行评分

#### 使用示例脚本
```bash
python run_scoring_v2.py \
  --papers_dir /path/to/papers \
  --categories paper_categories.json \
  --calibration calibration_data.json \
  --gt gt_data.json \
  --use_vision
```

#### 或使用Python API
```python
import asyncio
from main import ScoringPipelineV2

async def main():
    # 加载配置
    with open('paper_categories.json') as f:
        paper_categories = json.load(f)

    with open('calibration_data.json') as f:
        calibration_data = json.load(f)

    with open('gt_data.json') as f:
        gt_data = json.load(f)

    # 创建流水线
    pipeline = ScoringPipelineV2(
        papers_dir="/path/to/papers",
        use_vision=True
    )

    # 运行
    results = await pipeline.run(
        paper_ids=list(paper_categories.keys()),
        paper_categories=paper_categories,
        calibration_data=calibration_data,
        gt_data=gt_data
    )

    print(f"Completed! {len(results)} papers scored.")

asyncio.run(main())
```

## 输出格式

### glm_ranking_v2.json
与 `glm_baseline.json` 完全兼容：

```json
{
  "2510.12345v1.pdf": {
    "score": 84,
    "detail": {
      "total_score": 84,
      "architecture_primitive": 90,
      "alignment_posttrain": 80,
      "reasoning_method": 80,
      "engineering_practicality": 70,
      "evidence_repro": 90,
      "responsibility_fairness": 70,
      "summary": "Novel VLM architecture with strong evidence",
      "strengths": ["Innovative architecture", "Thorough experiments"],
      "weaknesses": ["Limited scalability discussion"],
      "rank": 1,
      "category": "cs.CV",
      "rank_notes": "Top-ranked in cs.CV",
      "paper_id": "2510.12345v1",
      "api_model": "glm-4v-plus",
      "token_usage": {}
    }
  }
}
```

### ranking_v2.txt
人类可读的排序结果

## 高级配置

### 调整融合系数
```python
pipeline = ScoringPipelineV2(papers_dir="...")
pipeline.rank_aggregator.alpha = 0.5  # 单篇评分权重（0-1）
```

### 调整分散阈值
```python
pipeline.rank_aggregator.min_gap = 0.8  # 最小相邻差距（0-5制）
```

### 自定义维度权重
编辑 `agents/rubric_builder.py` 中的 `DEFAULT_WEIGHTS`

## 工作流程

1. **PDF阅读**：提取文本cues + 页面图像（图1/2/方法框图优先）
2. **规则库**：
   - 如果有校准数据：调用GLM归纳规则
   - 否则：使用默认规则
3. **单篇评分**：6维度独立打分（并发）
4. **分类内比较**：
   - 成对比较：相邻分数的论文
   - 小组排序：top-5论文
5. **BTL聚合**：从成对比较中学习潜在得分
6. **融合**：`final = α * WPS + (1-α) * BTL`
7. **分散**：确保相邻≥0.7分
8. **跨类对齐**：z-score标准化
9. **校准**：如果有GT，优化α和权重
10. **输出**：生成JSON和TXT

## 性能优化

- **并发评分**：所有单篇评分并发执行
- **采样成对比较**：仅比较相邻分数的论文（不是全对全）
- **图像限制**：每篇最多5张图，优先高价值页面
- **文本截断**：证据片段最多500字

## 注意事项

1. **API配额**：评分48篇论文约需150-200次GLM调用
2. **视觉模型**：glm-4v-plus更贵但更准，可设置 `use_vision=False` 节省成本
3. **校准数据**：至少每个子类3条匿名化理由，效果更好
4. **GT数据**：至少每个子类5篇，才能有效校准

## 故障排除

### PDF读取失败
- 确保PyMuPDF已安装：`pip install pymupdf`
- 检查PDF文件是否损坏

### GLM调用失败
- 检查环境变量 `GLM_API_KEY`
- 检查API配额
- 降低并发数

### 校准失败
- 检查GT数据格式
- 确保GT中的paper_id与实际论文匹配
- 增加GT数据量

## 扩展

### 添加新维度
1. 修改 `agents/rubric_builder.py` 的 `DEFAULT_WEIGHTS`
2. 更新Prompt模板 `prompts/single_score.md`
3. 调整维度数量（当前为6）

### 自定义聚合算法
实现新的聚合方法并在 `main.py` 中替换 `rank_aggregator`

## 参考文献

- Bradley-Terry-Luce Model
- Plackett-Luce Model
- Kendall's Tau Correlation

## 实用工具集

V2系统提供了一套完整的工具集，位于 `tools/` 目录。

### 快速开始

```bash
# 1. 检查依赖
python tools/check_dependencies.py

# 2. 从V1结果准备校准数据
python tools/prepare_calibration_data.py \
  --baseline /path/to/glm_baseline.json \
  --categories paper_categories.json \
  --output_dir ./calibration

# 3. 对比V1和V2结果
python tools/compare_results.py \
  --v1 glm_baseline.json \
  --v2 output/glm_ranking_v2.json
```

### 工具列表

| 工具 | 功能 | 文档 |
|------|------|------|
| `check_dependencies.py` | 检查运行依赖 | [详见](tools/README.md#1-check_dependenciespy---依赖检查) |
| `prepare_calibration_data.py` | 从V1结果提取GT | [详见](tools/README.md#2-prepare_calibration_datapy---校准数据准备) |
| `compare_results.py` | V1 vs V2对比 | [详见](tools/README.md#3-compare_resultspy---结果对比) |
| `batch_process.py` | 批量处理多批次 | [详见](tools/README.md#4-batch_processpy---批处理) |

完整工具文档请查看 [tools/README.md](tools/README.md)

## 许可

MIT License
