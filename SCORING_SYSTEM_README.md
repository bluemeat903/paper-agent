# 基于ImprovedGLMScorerV2的论文评分系统

## 系统概述

这是一个基于GLM-4的智能论文评分系统，使用`improved_glm_scorer_v2.py`作为核心评分引擎。

## 核心功能

### ImprovedGLMScorerV2特性

- **多维度评分体系**：6个维度（0-5分，步长0.5）
  1. 体系结构/原语创新 (权重: 0.28)
  2. 对齐/后训练范式 (权重: 0.22)
  3. 推理范式与方法学 (权重: 0.18)
  4. 工程可用性/无训练落地 (权重: 0.14)
  5. 证据力度与可复现性 (权重: 0.10)
  6. 责任/公平与风险缓解 (权重: 0.08)

- **子类特定权重**：支持为不同论文类别（如cs.CV, cs.CL等）配置不同的维度权重
- **成对比较 + BTL聚合**：使用Bradley-Terry-Luce模型进行排名
- **跨类对齐**：使用z-score标准化确保不同类别论文可比较
- **强制分散机制**：避免论文分数过于集中

## 文件说明

### 核心文件

- `improved_glm_scorer_v2.py` - 评分核心引擎（ImprovedGLMScorerV2类）
- `extract_paper_metadata.py` - 从PDF中提取论文元数据（标题、摘要）
- `run_scoring.py` - 完整评分主程序（评分所有论文）
- `run_scoring_test.py` - 测试版本（每个类别只评分前3篇）

### 数据文件

- `papers_metadata.json` - 论文元数据（标题、摘要、类别等）
- `paper_categories.json` - 论文类别映射
- `papers/` - 论文PDF文件目录

### 输出文件

- `scoring_results_v2.json` - 完整评分结果（JSON格式）
- `scoring_report_v2.txt` - 可读的排名报告
- `scoring.log` - 评分过程日志

### 归档文件

- `old_files_archive/` - 旧版本的评分结果和脚本

## 使用方法

### 1. 环境准备

确保已安装所需依赖：

```bash
pip install requests numpy scipy python-dotenv PyPDF2
```

### 2. 配置API密钥

在`.env`文件中设置：

```
ZHIPU_API_KEY=your_api_key_here
```

### 3. 提取论文元数据

如果需要重新提取论文元数据：

```bash
python3 extract_paper_metadata.py
```

这将生成`papers_metadata.json`文件。

### 4. 运行评分

#### 测试版本（推荐先运行）

评分每个类别的前3篇论文，快速验证系统：

```bash
python3 run_scoring_test.py
```

输出文件：
- `scoring_results_test.json`
- `scoring_report_test.txt`
- `scoring_test.log`

#### 完整版本

评分所有48篇论文（需要较长时间）：

```bash
python3 run_scoring.py
```

输出文件：
- `scoring_results_v2.json`
- `scoring_report_v2.txt`
- `scoring.log`

## 评分流程

1. **论文分组**：按类别（category）分组论文
2. **子类内评分**：
   - 单篇评分：使用子类特定权重计算WPS（加权总分）
   - 成对比较：对论文进行两两比较
   - BTL聚合：使用Bradley-Terry-Luce模型聚合排名
3. **子类内强制分散**：确保最小分数间隔（0.7）
4. **跨类对齐**：使用z-score标准化使不同类别可比较
5. **全局排名**：生成最终排名

## 时间估算

- **测试版本**（5篇论文）：约1-2分钟
- **完整版本**（48篇论文）：
  - 单篇评分：48篇 × 1.5秒延迟 ≈ 1.2分钟
  - 成对比较：取决于每个类别的论文数量
  - cs.CV类别（约45篇）：C(45,2) = 990对 × 1.5秒 ≈ 25分钟
  - 总计：**约30-40分钟**

## 评分结果示例

```
#01 | 2510.13697v1
    类别: cs.CV
    对齐分数: 3.340
    最终分数: 4.448
    要点: 扩展OpenCoder上下文窗口，通过小数据集实现高性能代码补全

#02 | 2510.14943v1
    类别: cs.CL
    对齐分数: 3.176
    最终分数: 3.176
    要点: LaSeR通过优化最后标记的自我奖励，提高了LLMs的推理能力
```

## 自定义配置

### 修改成对比较次数

在`run_scoring.py`中修改：

```python
results = scorer.batch_rank_by_category(
    papers_by_category=papers_by_category,
    use_pairwise=True,
    max_pairs_per_category=100,  # 限制每个类别最多100对比较
    delay=1.5
)
```

### 自定义子类权重

在初始化scorer时传入：

```python
category_weights = {
    'cs.CV': {
        'architecture_primitive': 0.35,
        'alignment_posttrain': 0.15,
        # ... 其他维度
    }
}

scorer = ImprovedGLMScorerV2(
    api_key=api_key,
    category_weights=category_weights
)
```

## 故障排除

### API密钥错误

确保`.env`文件中正确设置了`ZHIPU_API_KEY`。

### 超时错误

如果API调用超时，可以增加`delay`参数：

```python
delay=2.0  # 增加到2秒
```

### PDF提取失败

某些PDF可能无法正确提取文本。检查`extract_paper_metadata.py`的日志输出。

## 版本历史

- **V2（当前版本）**：基于ImprovedGLMScorerV2，支持多子类权重、跨类对齐、BTL聚合
- **V1（已归档）**：旧版评分系统，已移至`old_files_archive/`

## 许可证

请遵守GLM-4 API的使用条款和限制。
