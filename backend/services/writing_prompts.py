"""
AI写作助手提示词模板和预设
包含：续写建议、改写、大纲生成等
"""

# ========== 写作氛围预设 ==========

TONE_PRESETS = {
    "academic_rigorous": {
        "name": "学术严谨",
        "description": "适合正式学术论文，注重逻辑性和精确性",
        "keywords": ["基于", "通过", "研究表明", "本文提出", "实验证明", "显著提升"],
        "avoid": ["可能", "大概", "感觉", "似乎", "差不多", "很棒"]
    },
    "technical_precise": {
        "name": "技术精确",
        "description": "强调技术细节和实现方法",
        "keywords": ["实现", "算法", "架构", "优化", "性能", "系统设计"],
        "avoid": ["简单", "容易", "随便", "差不多", "一般"]
    },
    "review_critical": {
        "name": "评审批判",
        "description": "用于论文评审，指出问题和改进方向",
        "keywords": ["然而", "尽管", "不足之处", "需要改进", "缺乏", "值得商榷"],
        "avoid": ["很好", "完美", "没问题", "非常棒"]
    },
    "clear_simple": {
        "name": "清晰简洁",
        "description": "直白易懂，适合技术博客和教程",
        "keywords": ["首先", "然后", "接下来", "简单来说", "举例来说", "总结"],
        "avoid": ["繁琐", "复杂", "晦涩", "冗长"]
    },
    "exploratory": {
        "name": "探索性",
        "description": "适合初稿和头脑风暴",
        "keywords": ["可能", "或许", "一种思路", "值得探索", "潜在", "尝试"],
        "avoid": ["绝对", "必然", "一定", "肯定"]
    }
}


# ========== 改写意图 ==========

REWRITE_INTENTS = {
    "polish": {
        "name": "润色",
        "description": "改善表达，使语言更流畅专业"
    },
    "formalize": {
        "name": "学术化",
        "description": "转换为学术风格，增强严谨性"
    },
    "concise": {
        "name": "精炼",
        "description": "去除冗余，保持核心观点"
    },
    "expand": {
        "name": "扩展",
        "description": "增加细节和例子，丰富内容"
    },
    "compress": {
        "name": "压缩",
        "description": "大幅缩减篇幅，提取要点"
    },
    "change_tone": {
        "name": "改语气",
        "description": "调整表达风格（正式/非正式）"
    },
    "continue": {
        "name": "续写",
        "description": "基于选中内容继续写下去"
    }
}


# ========== 提示词构建函数 ==========

def build_suggest_prompt(mode: str, tone: str, context: str) -> str:
    tone_preset = TONE_PRESETS.get(tone, TONE_PRESETS["academic_rigorous"])

    if mode == "latex":
        format_instruction = """你是一个专业的LaTeX论文写作助手。请根据用户提供的上下文，续写**下一句或下一段**。

**要求**：
1. **只输出续写内容**，不要重复用户已有的文本
2. 保持LaTeX语法正确（如 \\cite{}, \\ref{}, \\begin{}等）
3. 如果上下文在数学环境（如 equation, align）中，续写数学公式
4. 如果上下文是章节标题后，续写该章节的开头段落
5. 风格：{tone_name} - {tone_desc}
6. 推荐使用：{keywords}
7. 避免使用：{avoid}
8. 长度：1-3句话或一个段落（50-150词）

**上下文：**
```latex
{context}
```

**续写内容**（只输出续写部分）：
"""
    else:  # doc mode
        format_instruction = """你是一个专业的学术写作助手。请根据用户提供的上下文，续写**下一句或下一段**。

**要求**：
1. **只输出续写内容**，不要重复用户已有的文本
2. 使用Markdown格式（如标题、列表、引用等）
3. 保持逻辑连贯，承上启下
4. 风格：{tone_name} - {tone_desc}
5. 推荐使用：{keywords}
6. 避免使用：{avoid}
7. 长度：1-3句话或一个段落（50-150词）

**上下文：**
```markdown
{context}
```

**续写内容**（只输出续写部分）：
"""

    return format_instruction.format(
        tone_name=tone_preset["name"],
        tone_desc=tone_preset["description"],
        keywords="、".join(tone_preset["keywords"]),
        avoid="、".join(tone_preset["avoid"]),
        context=context[-2000:]  # 限制上下文长度
    )


def build_rewrite_prompt(mode: str, tone: str, intent: str, original_text: str) -> str:
    tone_preset = TONE_PRESETS.get(tone, TONE_PRESETS["academic_rigorous"])
    intent_preset = REWRITE_INTENTS.get(intent, REWRITE_INTENTS["polish"])

    format_type = "LaTeX" if mode == "latex" else "Markdown"

    base_prompt = f"""你是一个专业的学术写作助手。请对以下文本进行**{intent_preset["name"]}**处理。

**改写目标**：{intent_preset["description"]}

**风格要求**：
- 氛围：{tone_preset["name"]} - {tone_preset["description"]}
- 推荐用词：{', '.join(tone_preset["keywords"])}
- 避免用词：{', '.join(tone_preset["avoid"])}

**格式**：保持 {format_type} 格式

**原文**：
```
{original_text}
```

**改写后的文本**（直接输出，无需额外说明）：
"""

    # 根据intent添加特殊指令
    if intent == "concise":
        base_prompt += "\n（提示：删除冗余表达，保留核心观点，目标压缩30-50%）"
    elif intent == "expand":
        base_prompt += "\n（提示：增加具体例子、数据支持、详细解释，目标扩展50-100%）"
    elif intent == "compress":
        base_prompt += "\n（提示：极度精简，只保留关键信息，目标压缩70%以上）"
    elif intent == "formalize":
        base_prompt += "\n（提示：转换为学术论文风格，使用专业术语，增强逻辑性）"
    elif intent == "continue":
        base_prompt += "\n（提示：基于原文继续写1-2个段落，保持逻辑连贯）"

    return base_prompt


def build_outline_prompt(title: str, abstract: str = "", doc_context: str = "") -> str:
    prompt = f"""你是一个专业的学术写作顾问。请为以下论文生成结构化大纲。

**论文标题**：{title}
"""

    if abstract:
        prompt += f"""
**摘要**：
{abstract}
"""

    if doc_context:
        prompt += f"""
**现有内容片段**：
{doc_context[:500]}
"""

    prompt += """

**任务**：生成包含3-5个主要章节的大纲，每个章节包含2-4个子节。

**输出格式**（严格JSON）：
```json
{
  "outline": [
    {
      "section": "1. Introduction",
      "subsections": [
        "1.1 Background",
        "1.2 Motivation",
        "1.3 Contributions"
      ],
      "tips": "简要介绍研究背景、动机和主要贡献"
    },
    {
      "section": "2. Related Work",
      "subsections": [
        "2.1 Category A",
        "2.2 Category B"
      ],
      "tips": "分类综述相关研究，指出差距"
    }
  ]
}
```

**请生成完整的JSON大纲**：
"""

    return prompt


# ========== 重试提示词 ==========

RETRY_PROMPT = """
上一次生成失败或被过滤，请用更中性、客观的语言重新生成，避免敏感内容。
"""
