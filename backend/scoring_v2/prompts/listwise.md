# Listwise Ranking Prompt (N≤5)

## USER Template

请在以下 {N} 篇论文内输出从高到低的排序，并保证相邻至少差0.7（0~5制）。

给出每篇1句置顶/置底理由。

## Rubric优先级
{rubric_priority}

## 论文列表

{papers_list}

每篇包含：
- id: 论文标识
- title: 标题
- abstract: 摘要
- evidence: 关键证据片段
- single_scores: 单篇评分结果

---

## 输出要求（严格JSON）

**重要：你的回答必须只包含一个有效的JSON对象，不要有任何额外的文字、解释或markdown标记。**

**排序原则**：
1. 按优先级维度进行层级比较
2. 相邻论文必须有明显区分（分差≥0.7）
3. 如需调整单篇评分以满足分散要求，记录在score_adjustments中
4. 理由必须具体，指向关键证据

必须按照以下格式输出：

```json
{
  "ranking": ["paper_id_1", "paper_id_2", "paper_id_3"],
  "rationales": [
    {
      "id": "paper_id_1",
      "rank": 1,
      "why": "创新性和技术深度突出，方法新颖且实验充分"
    },
    {
      "id": "paper_id_2",
      "rank": 2,
      "why": "实用价值高但创新性一般，实验设计合理"
    },
    {
      "id": "paper_id_3",
      "rank": 3,
      "why": "基础工作，缺乏显著创新但方法正确"
    }
  ],
  "score_adjustments": [
    {
      "id": "paper_id_2",
      "original_wps": 2.5,
      "adjusted_wps": 2.2,
      "reason": "为保证与第3名的分差≥0.7而调低"
    }
  ]
}
```

**必须遵守**：
1. ranking数组必须包含所有论文ID，从高到低排序
2. rationales必须为每篇论文提供理由
3. score_adjustments可以为空数组，但必须存在
4. **不要添加任何JSON之外的文字**
5. **不要使用markdown代码块标记（```json```），直接输出JSON**
