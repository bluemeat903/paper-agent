"""
Prompt templates for paper evaluation (v2)
"""

SINGLE_SCORE_PROMPT_TEMPLATE = """你是资深研究评审。任务：在同一批次内输出"可区分"的分数。

【核心原则】结构与范式优先：架构/原语级创新 > 对齐/后训练新范式 > 推理范式与方法学 > 工程可用性 > 证据与复现 > 公平/责任

【评分维度与优先级（从高到低）】
1. **Architecture/Primitive**（架构与原语）[W₁最高]
   - 体系结构层面创新（如原生VLM单体骨干 vs 模块化范式）
   - 新原语设计（如Native-RoPE、混合注意力）
   - 训练组织创新（如pre-Buffer/post-LLM分段）

2. **Alignment/Post-train**（对齐与后训练范式）[W₂]
   - 对齐方法创新（如用真数据作偏好上限）
   - 后训练范式（DPO变体、奖励模型回避）
   - 偏好学习机制

3. **Reasoning/Method**（推理范式与方法学）[W₃]
   - 推理方法创新（如视觉CoT、策略化用图）
   - 问题解决范式
   - 方法论系统化

4. **Engineering/Practicality**（工程可用性）[W₄]
   - 训练免方法
   - 训练/推理效率
   - 可部署性
   - 工程化程度

5. **Evidence/Reproducibility**（证据与可复现性）[W₅]
   - 实验完整性
   - 理论证明严密性
   - 开源代码/数据
   - 大规模验证

6. **Responsibility/Fairness**（责任与公平）[W₆]
   - 伦理考量
   - 公平性（方言鲁棒性等）
   - 风险缓解

【子类】{category}

【论文元信息】
标题: {title}
摘要: {abstract}

【高价值证据片段】（从PDF关键位置抽取，≤500字）
{evidence_snippets}

【你应寻找的证据模式（对于{category}）】
{category_focus}

{calibration_ref}

【评分要求】
- 刻度：0~5，步长0.5
- **必须拉开差距**：相同批次内的论文分数应有明显区分度
- 严格按维度优先级排序：架构/原语创新应得到最高权重
- **引用证据**：每个分数必须基于可观测的证据片段

【输出JSON格式（严格遵守）】
{{
  "scores": {{
    "architecture_primitive": <0.0-5.0>,
    "alignment_posttrain": <0.0-5.0>,
    "reasoning_method": <0.0-5.0>,
    "engineering_practicality": <0.0-5.0>,
    "evidence_repro": <0.0-5.0>,
    "responsibility_fairness": <0.0-5.0>
  }},
  "takeaway": "≤30字，抓住该论文的独到点",
  "strengths": ["优势1（基于证据）", "优势2", "优势3"],
  "weaknesses": ["不足1", "不足2"],
  "evidence_used": ["你引用的关键证据片段", "证据2"],
  "uncertainties": "若有不确定的地方请说明"
}}

请严格按照JSON格式返回，不要添加```json```标记或其他文字。
"""

PAIRWISE_COMPARE_PROMPT_TEMPLATE = """请比较A与B两篇论文，按维度优先级判定谁更优，并给出差距档位与证据化理由。

【核心原则】结构与范式优先：架构/原语级 > 对齐/后训练 > 推理方法 > 工程可用性 > 证据复现 > 责任公平

【评分维度优先级（从高到低）】
1. **Architecture/Primitive**（架构与原语）[最高优先级]
   体系结构创新、新原语设计、训练组织创新

2. **Alignment/Post-train**（对齐与后训练范式）
   对齐方法创新、后训练范式、偏好学习

3. **Reasoning/Method**（推理范式与方法学）
   推理方法创新、问题解决范式

4. **Engineering/Practicality**（工程可用性）
   训练免、效率、可部署性

5. **Evidence/Reproducibility**（证据与可复现性）
   实验完整性、理论严密性、开源

6. **Responsibility/Fairness**（责任与公平）
   伦理、公平性、风险缓解

【论文A】
标题: {title_a}
摘要: {abstract_a}
证据片段: {evidence_a}

【论文B】
标题: {title_b}
摘要: {abstract_b}
证据片段: {evidence_b}

【判定要求】
- 按维度优先级：优先看架构/原语创新，其次对齐范式，依次类推
- 差距档位：slight（轻微优势）、clear（明显优势）、strong（压倒性优势）
- 必须给出3条证据化理由，指明具体维度与支撑证据

【输出JSON格式（严格遵守）】
{{
  "winner": "A|B",
  "margin": "slight|clear|strong",
  "reasons": [
    {{"dimension": "architecture_primitive|alignment_posttrain|...", "evidence": "A在...方面有明显创新，而B..."}},
    {{"dimension": "...", "evidence": "..."}},
    {{"dimension": "...", "evidence": "..."}}
  ],
  "caveats": "若有需要说明的权衡或不确定性"
}}

请严格按照JSON格式返回，不要添加```json```标记或其他文字。
"""

def get_single_score_prompt(category: str, title: str, abstract: str, evidence: str) -> str:
    """Generate single paper scoring prompt with category-specific focus and calibration anchors"""
    from agents.config import CATEGORY_EVIDENCE_FOCUS, get_calibration_reference

    # Get category-specific evidence focus
    focus_items = CATEGORY_EVIDENCE_FOCUS.get(category, [
        "创新性",
        "方法学",
        "实证证据",
        "可复现性"
    ])
    category_focus = "\n".join(f"- {item}" for item in focus_items)

    # Get calibration reference (anchor papers with known rankings)
    calibration_ref = get_calibration_reference(category)

    return SINGLE_SCORE_PROMPT_TEMPLATE.format(
        category=category,
        title=title,
        abstract=abstract,
        evidence_snippets=evidence,
        category_focus=category_focus,
        calibration_ref=calibration_ref
    )


def get_pairwise_prompt(meta_a: dict, meta_b: dict) -> str:
    """Generate pairwise comparison prompt"""
    return PAIRWISE_COMPARE_PROMPT_TEMPLATE.format(
        title_a=meta_a["title"],
        abstract_a=meta_a["abstract"],
        evidence_a=meta_a.get("evidence", ""),
        title_b=meta_b["title"],
        abstract_b=meta_b["abstract"],
        evidence_b=meta_b.get("evidence", ""),
    )
