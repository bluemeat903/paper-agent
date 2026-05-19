# Pairwise Comparison Prompt

## USER Template

请比较论文A与论文B，按维度优先级判定谁更优，并给出"差距档位"与3条证据化理由。

## Rubric优先级
{rubric_priority}

## 论文A
**标题**：{title_A}
**摘要**：{abstract_A}
**证据片段**：{evidence_A}
**单篇评分**：{scores_A}

## 论文B
**标题**：{title_B}
**摘要**：{abstract_B}
**证据片段**：{evidence_B}
**单篇评分**：{scores_B}

---

## 输出要求（严格JSON）

**重要：你的回答必须只包含一个有效的JSON对象，不要有任何额外的文字、解释或markdown标记。**

**差距档位定义**：
- `slight`: 小幅领先（分差约0.3-0.7）
- `clear`: 明显领先（分差约0.7-1.5）
- `strong`: 显著领先（分差>1.5）

**判定原则**：
1. 按优先级顺序比较各维度
2. 高优先级维度的显著差异可主导结果
3. 必须基于具体证据，不能空泛陈述

必须按照以下格式输出：

```json
{
  "winner": "A",
  "margin": "clear",
  "reasons": [
    {
      "dimension": "architecture_primitive",
      "evidence": "论文A提出了新的Transformer变体，而论文B使用现有架构"
    },
    {
      "dimension": "evidence_repro",
      "evidence": "论文A开源代码和数据，论文B未提供"
    },
    {
      "dimension": "reasoning_method",
      "evidence": "论文A在理论分析上更深入，提供了收敛性证明"
    }
  ],
  "caveats": "论文B在实际部署方面可能更简单"
}
```

**必须遵守**：
1. winner必须是"A"或"B"
2. margin必须是"slight"、"clear"或"strong"之一
3. reasons必须有至少3条
4. **不要添加任何JSON之外的文字**
5. **不要使用markdown代码块标记（```json```），直接输出JSON**
