# 快速开始指南

## 10分钟上手V2评分系统

### 步骤1：安装依赖

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend/scoring_v2
pip install numpy scipy pymupdf tqdm
```

### 步骤2：准备数据

#### 2.1 将论文PDF放到一个目录
```bash
mkdir -p ~/papers
# 将您的论文PDF复制到 ~/papers/
# 文件命名格式：{arxiv_id}.pdf，例如 2510.12345v1.pdf
```

#### 2.2 创建论文分类文件

基于 `example_config/paper_categories.json` 模板创建您的分类文件：

```bash
cp example_config/paper_categories.json my_paper_categories.json
# 编辑 my_paper_categories.json，填入您的论文ID和类别
```

示例内容：
```json
{
  "2510.12345v1": "cs.CV",
  "2510.12346v1": "cs.CL",
  "2510.12347v1": "math.PR"
}
```

#### 2.3 （可选）创建校准数据

如果您有15篇已知排名的论文，可以创建校准数据文件：

```bash
cp example_config/calibration_data.json my_calibration_data.json
cp example_config/gt_data.json my_gt_data.json
# 编辑这两个文件，填入您的校准数据
```

### 步骤3：运行评分

#### 基础用法（无校准）
```bash
python run_scoring_v2.py \
  --papers_dir ~/papers \
  --categories my_paper_categories.json
```

#### 使用视觉模型（推荐，更准确）
```bash
python run_scoring_v2.py \
  --papers_dir ~/papers \
  --categories my_paper_categories.json \
  --use_vision
```

#### 完整用法（包含校准）
```bash
python run_scoring_v2.py \
  --papers_dir ~/papers \
  --categories my_paper_categories.json \
  --calibration my_calibration_data.json \
  --gt my_gt_data.json \
  --use_vision
```

### 步骤4：查看结果

评分完成后，结果会保存在 `output/` 目录：

```bash
# 查看JSON结果（与glm_baseline.json格式兼容）
cat output/glm_ranking_v2.json | jq '.' | head -50

# 查看文本排序
cat output/ranking_v2.txt
```

结果示例：
```
================================================================================
Paper Ranking (V2 Scoring System)
Generated: 2025-10-21 12:00:00
================================================================================

1. [cs.CV] 2510.12345v1
   Score: 4.35/5.0
   Novel VLM architecture with Native-RoPE and strong experimental evidence

2. [cs.CL] 2510.12346v1
   Score: 4.12/5.0
   Test-time calibration strategy with significant cost reduction
...
```

## 常见场景

### 场景1：仅需快速排序（无校准）

```bash
# 最简单的用法
python run_scoring_v2.py \
  --papers_dir /path/to/papers \
  --categories paper_categories.json
```

此时系统会：
- 使用默认规则库
- 纯文本评分（不使用图像）
- 跳过校准步骤

### 场景2：高质量排序（有校准数据）

```bash
# 推荐用法
python run_scoring_v2.py \
  --papers_dir /path/to/papers \
  --categories paper_categories.json \
  --calibration calibration_data.json \
  --gt gt_data.json \
  --use_vision
```

此时系统会：
- 从校准数据构建专属规则库
- 使用glm-4v多模态评分
- 校准参数以优化排序

### 场景3：仅评分单个子类

修改 `paper_categories.json`，只保留目标子类的论文即可。

## 关键参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--papers_dir` | PDF目录 | 必填 |
| `--categories` | 分类文件 | 必填 |
| `--calibration` | 校准理由文件 | 可选 |
| `--gt` | GT排名文件 | 可选 |
| `--use_vision` | 使用视觉模型 | 否 |
| `--output_dir` | 输出目录 | `./output` |

## 性能估算

| 论文数 | API调用数 | 估算时间（无视觉） | 估算时间（有视觉） |
|--------|-----------|-------------------|-------------------|
| 10     | ~40       | 2-3分钟           | 5-8分钟          |
| 48     | ~180      | 10-15分钟         | 20-30分钟        |
| 100    | ~400      | 25-35分钟         | 50-70分钟        |

*时间估算基于GLM API的平均响应速度*

## 故障排除

### 问题1：ImportError: No module named 'fitz'
```bash
pip install pymupdf
```

### 问题2：API调用失败
```bash
# 检查环境变量
echo $GLM_API_KEY

# 如果未设置，添加到 ~/.bashrc
export GLM_API_KEY="your_key_here"
source ~/.bashrc
```

### 问题3：PDF读取失败
```bash
# 检查PDF文件
pdfinfo 2510.12345v1.pdf

# 如果PDF损坏，尝试修复
pdftk 2510.12345v1.pdf output fixed.pdf
```

### 问题4：校准失败
- 确保GT数据中的paper_id与实际文件匹配
- 每个子类至少需要3篇GT数据
- 检查GT数据格式是否正确

## 高级使用

### 调整评分权重

编辑 `agents/rubric_builder.py`，修改 `DEFAULT_WEIGHTS` 字典。

### 自定义Prompt

编辑 `prompts/` 目录下的模板文件。

### 批量处理

```bash
# 使用循环处理多个批次
for batch in batch1 batch2 batch3; do
  python run_scoring_v2.py \
    --papers_dir ~/papers/$batch \
    --categories configs/${batch}_categories.json \
    --output_dir output/$batch
done
```

## 下一步

- 阅读完整 [README.md](README.md) 了解系统架构
- 查看 [example_config/](example_config/) 了解配置格式
- 探索 `agents/` 目录了解各模块实现

## 联系支持

遇到问题？请检查：
1. 日志输出（运行时的控制台输出）
2. `output/` 目录中的中间结果
3. README.md 的"故障排除"章节

Happy Scoring! 🚀
