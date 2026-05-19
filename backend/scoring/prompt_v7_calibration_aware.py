#!/usr/bin/env python3
"""
V7 Prompt: Calibration-Aware Multi-Agent Scoring
Learns ranking patterns from calibration data without directly exposing it
"""

def get_category_ranking_guidelines(category: str) -> str:
    """
    Get category-specific ranking guidelines learned from calibration analysis

    These are RULES learned from analyzing high-quality papers, not the actual data
    """

    guidelines = {
        'cs.CV': """
**CV领域高质量论文特征（基于历史分析）：**
- TOP档（95-100分）: 提出全新架构级突破，在多个benchmark达到SOTA，开源完整实现，有实际部署案例
- 优秀档（90-94分）: 创新的方法论，显著性能提升（>5%），充分的消融实验，清晰的可视化
- 良好档（85-89分）: 针对特定问题的有效解决方案，solid实验验证，代码开源
- 及格档（80-84分）: 增量改进，基础实验，写作清晰
- 不及格（<80分）: 缺乏创新、实验不足、理论性为主无实际验证

**关键评分要素：**
1. 架构创新性 > 性能提升 > 实验完备性 > 可复现性
2. 多模态、生成模型、端到端系统 加分
3. 只有理论没有实验 扣分
4. 开源生态完善 加分
""",
        'cs.SE': """
**SE领域高质量论文特征：**
- TOP档（95-100分）: 实际工业部署的工具/系统，解决真实痛点，有用户研究，大规模验证
- 优秀档（90-94分）: 创新的自动化方法，在真实代码库上验证，有bug发现实例
- 良好档（85-89分）: 实用工具/框架，覆盖多个系统，有定量分析
- 及格档（80-84分）: 调研型工作或小规模验证
- 不及格（<80分）: 纯理论、没有实际应用、仅玩具示例

**关键评分要素：**
1. 实际价值 > 自动化程度 > 技术创新 > 理论深度
2. LLM辅助的实用工具 高分
3. 真实bug发现、安全分析、自动修复 高分
4. 仅限于academic benchmark 中等分
5. 有实际部署案例 加分
""",
        'cs.CL': """
**CL领域高质量论文特征：**
- TOP档（95-100分）: 突破性的训练/推理方法，在多个任务显著提升，开源模型
- 优秀档（90-94分）: 创新的预训练/微调方法，solid理论支撑，充分实验
- 良好档（85-89分）: 有效的优化技术，新的benchmark/数据集，清晰的分析
- 及格档（80-84分）: 增量改进，基础分析
- 不及格（<80分）: 简单尝试，缺乏深度，实验不足

**关键评分要素：**
1. 方法创新 > 性能提升 > 理论解释 > 实验覆盖
2. 推理加速、对齐、reasoning 重要方向
3. 仅在特定小任务改进 中等分
4. 预算感知、可扩展性 加分
""",
        'math.PR': """
**数学概率论领域高质量论文特征：**
- TOP档（95-100分）: 重大理论突破，证明长期猜想，新的数学框架
- 优秀档（90-94分）: 严格的数学推导，新模型/定理，技术深度高
- 良好档（85-89分）: solid理论贡献，清晰证明，extends现有理论
- 及格档（80-84分）: 渐进结果，技术性改进
- 不及格（<80分）: 增量结果，证明不严谨

**关键评分要素：**
1. 理论深度 > 数学严谨性 > 创新性 > 应用潜力
2. 随机过程、极限理论、相变 重要方向
3. 纯数学贡献高度认可，应用不强求
4. 证明技巧创新 加分
5. 缺乏实际应用不扣分
""",
        'quant-ph': """
**量子物理领域高质量论文特征：**
- TOP档（95-100分）: 突破性实验验证，新的量子算法，达到理论极限
- 优秀档（90-94分）: 创新的量子控制策略，solid理论+实验，实用价值
- 良好档（85-89分）: 有效的量子计量/控制方法，理论分析深入
- 及格档（80-84分）: 增量改进，理论为主
- 不及格（<80分）: 简单模拟，缺乏实验验证

**关键评分要素：**
1. 实验验证 > 理论创新 > 算法效率 > 实用价值
2. 量子纠缠、自适应测量、量子控制 重要方向
3. 纯理论没有实验路径 扣分
4. 达到海森堡极限、量子增强 高分
5. 结合实际物理系统 加分
"""
    }

    return guidelines.get(category, "")


def get_pairwise_comparison_prompt(
    paper_a_data: dict,
    paper_b_data: dict,
    category: str = None
) -> str:
    """
    Generate prompt for pairwise comparison

    Args:
        paper_a_data: Data for paper A (title, abstract, etc.)
        paper_b_data: Data for paper B
        category: Paper category for context

    Returns:
        Prompt string for LLM
    """

    category_guidelines = ""
    if category:
        category_guidelines = f"\n{get_category_ranking_guidelines(category)}\n"

    prompt = f"""你是一个经验丰富的学术论文评审专家。请基于以下两篇论文的信息，判断哪一篇论文质量更高。

{category_guidelines}

# 论文A
**标题**: {paper_a_data.get('title', 'N/A')}
**摘要**: {paper_a_data.get('abstract', 'N/A')[:500]}...

**现有评分**:
- 总分: {paper_a_data.get('detail', {}).get('total_score', 'N/A')}
- 创新性: {paper_a_data.get('detail', {}).get('innovation_score', 'N/A')}
- 技术深度: {paper_a_data.get('detail', {}).get('technical_depth_score', 'N/A')}
- 实用价值: {paper_a_data.get('detail', {}).get('practical_value_score', 'N/A')}
- 实验: {paper_a_data.get('detail', {}).get('experiments_score', 'N/A')}
- 写作: {paper_a_data.get('detail', {}).get('writing_score', 'N/A')}
- 推荐: {paper_a_data.get('detail', {}).get('recommendation', 'N/A')}

**优势**: {', '.join(paper_a_data.get('detail', {}).get('strengths', []))}
**劣势**: {', '.join(paper_a_data.get('detail', {}).get('weaknesses', []))}

---

# 论文B
**标题**: {paper_b_data.get('title', 'N/A')}
**摘要**: {paper_b_data.get('abstract', 'N/A')[:500]}...

**现有评分**:
- 总分: {paper_b_data.get('detail', {}).get('total_score', 'N/A')}
- 创新性: {paper_b_data.get('detail', {}).get('innovation_score', 'N/A')}
- 技术深度: {paper_b_data.get('detail', {}).get('technical_depth_score', 'N/A')}
- 实用价值: {paper_b_data.get('detail', {}).get('practical_value_score', 'N/A')}
- 实验: {paper_b_data.get('detail', {}).get('experiments_score', 'N/A')}
- 写作: {paper_b_data.get('detail', {}).get('writing_score', 'N/A')}
- 推荐: {paper_b_data.get('detail', {}).get('recommendation', 'N/A')}

**优势**: {', '.join(paper_b_data.get('detail', {}).get('strengths', []))}
**劣势**: {', '.join(paper_b_data.get('detail', {}).get('weaknesses', []))}

---

请基于{category if category else '学术'}领域的标准，综合考虑创新性、技术深度、实用价值、实验验证、写作质量等因素，给出你的判断。

**输出要求**（JSON格式）：
{{
    "winner": "A" 或 "B" 或 "TIE",
    "confidence": "high" 或 "medium" 或 "low",
    "margin": 0.0-1.0之间的数值（A获胜为正，B获胜为负，TIE为0），
    "reasoning": "简要说明判断理由（2-3句话）"
}}

注意：
1. 不要被现有的数值分数误导，要基于论文的实际内容和质量判断
2. {category if category else '该'}领域的高质量论文应该符合上述领域特征
3. 考虑论文的长期影响力和实际价值
"""

    return prompt


def get_multi_agent_scoring_prompt_v7(category: str) -> str:
    """
    V7 Multi-Agent scoring prompt with calibration awareness

    Incorporates learned ranking rules from calibration analysis
    """

    category_guidelines = get_category_ranking_guidelines(category)

    prompt = f"""你是一个由多个专业评审agent组成的论文评分系统。每个agent从不同角度评估论文质量。

# 评审团队组成

## Agent 1: 创新性评审 (Innovation Critic)
专注于评估论文的创新程度：
- 是否提出全新的架构/算法/理论框架？
- 是否解决了之前未解决的问题？
- 方法的新颖性和突破性如何？

## Agent 2: 技术深度评审 (Technical Depth Critic)
专注于评估技术实现和理论深度：
- 理论推导是否严谨？
- 技术实现的复杂度和深度如何？
- 是否有深入的技术分析？

## Agent 3: 实用价值评审 (Practical Impact Critic)
专注于评估论文的实际应用价值：
- 是否解决实际问题？
- 有无真实部署案例？
- 对工业界/学术界的价值如何？

## Agent 4: 实验验证评审 (Experimental Rigor Critic)
专注于评估实验设计和验证：
- 实验设计是否合理完备？
- 是否有充分的消融实验？
- 结果是否可信可复现？

## Agent 5: 领域专家 (Domain Expert)
基于{category}领域的特定标准评估：
{category_guidelines}

## Agent 6: 元评审 (Meta-Reviewer)
综合所有agent的意见，给出最终判断：
- 综合考虑各维度评分
- 基于领域特征调整权重
- 给出最终排名建议

# 评分流程

1. 每个agent独立给出评分和理由
2. Meta-Reviewer综合所有意见
3. 输出最终评分和排名建议

# 输出格式

{{
    "agents_scores": {{
        "innovation": {{"score": 0-30, "reasoning": "..."}},
        "technical_depth": {{"score": 0-30, "reasoning": "..."}},
        "practical_value": {{"score": 0-20, "reasoning": "..."}},
        "experiments": {{"score": 0-15, "reasoning": "..."}},
        "domain_specific": {{"score": 0-5, "reasoning": "..."}}
    }},
    "meta_review": {{
        "total_score": 0-100,
        "tier": "TOP" | "EXCELLENT" | "GOOD" | "ACCEPTABLE" | "POOR",
        "ranking_recommendation": "简要说明该论文在同类论文中的相对位置",
        "key_strengths": ["强项1", "强项2", "强项3"],
        "key_weaknesses": ["弱项1", "弱项2"],
        "final_recommendation": "强烈推荐" | "推荐" | "中立" | "不推荐"
    }}
}}

# 重要提示

1. **基于相对质量而非绝对分数**: 评分时要考虑论文在同类工作中的相对位置
2. **领域特异性**: 不同领域的评分标准不同，严格遵循上述领域特征
3. **避免分数通胀**: 不是所有论文都应该得高分，要有区分度
4. **实验验证很重要**: 特别是CV、SE、quant-ph领域，缺乏实验验证应该大幅扣分
5. **理论严谨性**: math.PR领域特别看重数学推导的严谨性
6. **实际价值**: cs.SE领域特别看重解决实际问题的能力

现在请根据以上指导，开始评估论文。
"""

    return prompt


def get_ranking_calibration_prompt(
    papers_ranked: list,
    category: str
) -> str:
    """
    Generate prompt for calibrating rankings within a category

    Args:
        papers_ranked: List of dicts with paper info and preliminary ranks
        category: Category name

    Returns:
        Calibration prompt
    """

    papers_info = "\n\n".join([
        f"**#{i+1}. {p['name']}** (当前分数: {p['score']})\n"
        f"- 创新: {p.get('innovation', 'N/A')}, "
        f"技术: {p.get('technical', 'N/A')}, "
        f"实用: {p.get('practical', 'N/A')}, "
        f"实验: {p.get('experiments', 'N/A')}\n"
        f"- 推荐: {p.get('recommendation', 'N/A')}\n"
        f"- 摘要: {p.get('summary', 'N/A')[:100]}..."
        for i, p in enumerate(papers_ranked[:15])  # Top 15
    ])

    category_guidelines = get_category_ranking_guidelines(category)

    prompt = f"""你是{category}领域的资深评审专家。请审查以下论文的初步排名，并提出调整建议。

{category_guidelines}

# 当前排名 (按分数排序)

{papers_info}

# 任务

请基于{category}领域的特定标准，审查上述排名是否合理。特别关注：

1. **排名是否反映质量差异？** 分数接近的论文质量是否真的相近？
2. **领域特征是否体现？** 排名是否符合该领域的价值观？
3. **是否有明显错误？** 某些论文排名明显过高或过低？

# 输出格式

{{
    "ranking_issues": [
        {{
            "paper": "论文名称",
            "current_rank": 3,
            "suggested_rank": 5,
            "reason": "该论文缺乏实验验证，在{category}领域应该扣分"
        }}
    ],
    "overall_assessment": "总体排名质量评价",
    "adjustment_recommendations": "调整建议"
}}
"""

    return prompt
