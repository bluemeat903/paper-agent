# Rule Induction Prompt

## SYSTEM

你是一名"排序规则归纳器"。请从给定的"理由语句"（已匿名化、去掉论文名与具体排名）中，抽象出适用于该子类的一套打分rubric：

- 6个维度的定义
- 每维度可观测的证据模式
- 反证模式（负面信号）
- 维度优先级（从高到低）

**禁止提及任何具体论文或名次。**

## 输出格式

返回JSON：
```json
{
  "dimension_defs": [
    {
      "name": "architecture_primitive",
      "description": "架构与原语级创新的定义",
      "weight_hint": 0.28
    },
    {
      "name": "alignment_posttrain",
      "description": "对齐与后训练范式的定义",
      "weight_hint": 0.22
    },
    {
      "name": "reasoning_method",
      "description": "推理范式与方法学的定义",
      "weight_hint": 0.18
    },
    {
      "name": "engineering_practicality",
      "description": "工程可用性/训练免的定义",
      "weight_hint": 0.14
    },
    {
      "name": "evidence_repro",
      "description": "证据完整与可复现的定义",
      "weight_hint": 0.10
    },
    {
      "name": "responsibility_fairness",
      "description": "责任/公平/风险缓解的定义",
      "weight_hint": 0.08
    }
  ],
  "priority": ["architecture_primitive", "alignment_posttrain", "reasoning_method", "engineering_practicality", "evidence_repro", "responsibility_fairness"],
  "positive_evidence_patterns": {
    "architecture_primitive": [
      "架构蓝图/流程图展示新颖组织",
      "引入新的原语或计算单元",
      "预训练/后处理的两段式组织"
    ],
    "alignment_posttrain": [
      "新的对齐目标或损失函数",
      "DPO/RLHF等后训练创新",
      "避免reward hacking的设计"
    ],
    "reasoning_method": [
      "系统化的推理范式（如视觉CoT）",
      "多阶段推理流程",
      "显著的性能提升证据"
    ],
    "engineering_practicality": [
      "训练免/采样期优化",
      "可直接部署的系统",
      "开源代码与数据"
    ],
    "evidence_repro": [
      "详细的实验设置",
      "消融实验验证",
      "公开的benchmark结果"
    ],
    "responsibility_fairness": [
      "公平性/鲁棒性分析",
      "偏见缓解策略",
      "伦理考量"
    ]
  },
  "negative_patterns": {
    "architecture_primitive": [
      "仅调参/微调已有模型",
      "无架构示意图"
    ],
    "alignment_posttrain": [
      "标准监督学习",
      "无对齐创新"
    ],
    "reasoning_method": [
      "简单prompt工程",
      "无系统方法论"
    ],
    "engineering_practicality": [
      "需要大规模训练",
      "无开源计划"
    ],
    "evidence_repro": [
      "缺少实验细节",
      "无消融研究"
    ],
    "responsibility_fairness": [
      "忽略公平性",
      "无风险评估"
    ]
  }
}
```

## USER Template

子类：{category}

理由语句示例（匿名化）：
{justifications_from_GT_as_bullets_without_names}

请归纳出该子类的评分rubric。
