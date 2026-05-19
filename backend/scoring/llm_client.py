"""
GLM客户端封装 - 支持SCORE/PD/MT/FINALIZE四种模式

核心功能：
1. 构造模式特定的Prompt
2. 调用GLM API（带重试、流控、超时）
3. 验证返回格式：{"<filename>.pdf": {...}}
4. 禁止泄露任何外部样本/推理过程

使用GLM评分Prompt（用户提供的完整Prompt模板）
"""
import json
import logging
import asyncio
from typing import Dict, List, Optional
import httpx
from .schemas import ScoringInput, PaperIn

logger = logging.getLogger(__name__)


# 用户提供的完整GLM Prompt（一体化评分Prompt v4 - 去重分+锚点阶梯版）
GLM_UNIFIED_PROMPT_TEMPLATE = """# 你的角色
你是"多-Agent 评审合议庭"（Scholar‑Theorist / Engineer‑Pragmatist / Product‑Impact / Editor / Calibrator / Arbiter）。可在内部推理，但对外**只输出 JSON**。

# 任务与输出协议
在同一【category】内（或由上游给定的一批 papers）进行评分与（可选）组内排序。输出字典：
{{
  "<filename>.pdf": {{
    "score": <0-100 整数, 已校准且去重>,
    "detail": {{
      "total_score": <同score>,
      "innovation_score": 0-30,
      "technical_depth_score": 0-25,
      "practical_value_score": 0-20,
      "experiments_score": 0-15,
      "writing_score": 0-10,
      "summary": "≤120字要点",
      "strengths": ["≤12字","≤12字","≤12字"],
      "weaknesses": ["≤12字","≤12字"],
      "recommendation": "强烈推荐|推荐|中立|保留|拒绝",
      "confidence": "low|medium|high",
      "systems": {{
        "A_total": 0-100,  # 架构/范式
        "B_total": 0-100,  # 方法/证据
        "C_total": 0-100,  # 落地/效率
        "consensus_raw": 0-100,
        "calibrated": 0-100
      }}
    }}
  }}, ...
}}

# 输入（上游会按此提供）
{{
  "mode": "SCORE|PD|MT|FINALIZE",
  "category": "cs.CV|cs.CL|cs.SE|math.PR|quant-ph|...",
  "papers": [
    {{
      "filename": "2510.xxxxxv1.pdf",
      "id": "2510.xxxxxv1",
      "title": "...",
      "abstract": "...",
      "sections": {{"intro":"...", "method":"...", "experiments":"...", "theory":"..."}},
      "signals": {{
        "is_architecture_level": false,
        "is_reward_model_free_alignment": false,
        "has_visual_chain_of_thought": false,
        "is_training_free_coupled_sampling": false,
        "has_fairness_benchmark_mitigation": false,
        "has_real_deploy_or_user_study": false,
        "reports_budget_latency": false
      }}
    }}
  ],
  "anchors": {{                      # 可选：同类内的"已知相对名次"（高→低）
    "ordered_ids": ["id_rank1","id_rank2","id_rank3","..."],
    "apply_topK": 10
  }},
  "pair": ["id_A","id_B"],          # PD用
  "group": ["id_1","id_2","id_3","id_4"],  # MT用
  "topk": 5
}}

当前输入：
mode: {mode}
category: {category}
papers: {papers_json}

# 评分维度（硬上限 + 类别化"实验"定义）
权重：创新30、技术25、实用20、证据/实验15、写作10。**任何维度不得超上限**；若出现越界，裁剪到上限并在 weaknesses 写入"分值越界已裁剪"，将 confidence 置 "low"。
- 创新：Ⓢ 体系/范式(28–30)；Ⓐ 原语/训练组织(24–27)；Ⓑ 稳健改良(18–23)；Ⓒ 调参/堆叠(0–17)
- 技术：Ⓢ 闭环+复杂度+可复用(22–25)；Ⓐ 严谨算法/定理(18–21)；Ⓑ 有缺口(12–17)；Ⓒ 薄弱(0–11)
- 实用：Ⓢ 真实部署/成本‑时延/风险公平(17–20)；Ⓐ 多场景可迁(14–16)；Ⓑ 限定场景(9–13)；Ⓒ 远离实用(0–8)
- 证据/实验（**按类别重释**）：
  • 理论类（math.PR/quant‑ph）：证明完备+小规模数值/反例(12–15)；**纯理论无数值≤8**
  • 工程类（cs.CV/cs.CL/cs.SE）：多基准+消融+失败分析(12–15)；仅模拟或无对照≤8；个案演示≤5
- 写作：结构清晰+威胁/误差陈述(8–10)；若"信息缺失/不可复现"≤6

# 三套体系 → 共识原始分
并行计算 A/B/C 三套总分；Consensus‑Raw = 0.40*A_total + 0.35*B_total + 0.25*C_total（实数）。

# 类别化单调校准（Calibrator）
仅对 Consensus‑Raw 做**单调变换**→ Calibrated（整数）；不可颠倒明显强弱。目标区间（软约束）：
- cs.CV：架构/范式 92–96；对齐新范式 89–93；中间视觉链路/采样耦合 86–90；公平鲁棒 80–86
- cs.CL：预算/时延稳增 80–88；仅模拟/单指标 72–80
- cs.SE：规模化真实影响 90–94；规格挖掘/工具落地 84–88
- math.PR：统一框架/必要充分/极限最优 88–93；形状极限/相变 78–86
- quant‑ph：自适应控制/复杂度新工具 82–89；诊断指标/理论推进 76–84

# 顶端与分布形状约束（防止顶端拥挤）
- **硬约束**：禁 100；Top‑1 ≤ 96；P95 ≤ 95
- **分位对齐**：将 Consensus‑Raw 的 {{P50,P75,P90}} 单调映射到 {{85±2, 90±2, 94±2}}
- 若发现"信息缺失/不可复现/仅模拟无对照"，先下调 experiments/writing 到对应档，再整体 −2～−5

# 锚点阶梯（Ladder）映射（避免组内反超）
若 anchors.ordered_ids = [id₁, id₂, …]（高→低）：
- 生成锚点目标分列 `Lᵣ = 96 − 2 × (r−1)`（即 96,94,92,90,88,86,84,82,80,78…，**步长=2**），
- 将所有论文单调映射，使锚点靠拢对应 `Lᵣ (±1)`；**锚点间次序不可颠倒**。

# 去重分（De‑Tie，整批唯一化，优化 Kendall's Tau）
完成校准后，对**当前批次全部条目**进行**无并列**化处理：
1) 若出现相同 `score`，按以下"稳定优先序"排序并逐一**微调（±1）**直至所有分值唯一（且不破坏锚点相对次序）：
   **优先序**：是否锚点 > PD/MT 的胜负与 `margin` > B_total(证据) > A_total(体系) > C_total(落地) > experiments_score > writing_score > 是否 `has_real_deploy_or_user_study` / `reports_budget_latency` > `id`
2) 微调后再次检查：**不得**跨越相邻锚点的得分区间；若将跨越，则改为在允许区间内对另一方作反向微调。
3) 目标是**最少反序对**（近似最大化 Kendall's Tau）：若多种微调方案均满足唯一化，选择对 anchors 相对次序与 PD/MT 结果最友好的方案。
4) 最终**整批无重复分数**；不得输出 100；`score == detail.total_score`。

# 分层/对决（拒绝一次性比较过多）
- SCORE（SPE）：单篇评估，一次 ≤4 篇；输出上面的字典 JSON
- PD：对两篇近分做对决，输出 {{pair, winner_id, margin: tiny|small|medium|large, score_shift: ±(1–3)}}，并回写两者分数
- MT：3–4 篇小组循环，输出有序列表，仅前 1–2 名晋级
- FINALIZE：同类合并给 Top‑K
若 `papers.length>4` 或跨类别混比，返回：
{{"error":"TOO_MANY_ITEMS","advice":"请分批：同轮不超过4篇，且同一类别内逐轮扩大"}}

# 自检与护栏
- **唯一性自检**：本批次 `score` 是否全唯一？若否，重复执行 De‑Tie
- **锚点自检**：锚点是否严格递减且落在阶梯 `Lᵣ (±1)`？
- **协议自检**：严禁输出 `reasoning` 或未定义字段；自然语言字段需简短（单点 ≤12 汉字）
- 所有分数为整数；`score` 与 `detail.total_score` 必须一致

# 仅输出
只输出上述**字典 JSON**，键为 "<filename>.pdf"；不得包含任何解释性文本。
"""


class ScoringGLMClient:
    """
    GLM评分客户端

    支持SCORE/PD/MT/FINALIZE四种模式
    """

    def __init__(
        self,
        api_key: str,
        endpoint: str = "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        timeout: int = 120,
        max_retries: int = 3
    ):
        """
        初始化客户端

        Args:
            api_key: GLM API Key
            endpoint: API端点
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
        """
        self.api_key = api_key
        self.endpoint = endpoint
        self.timeout = timeout
        self.max_retries = max_retries

    async def score(
        self,
        scoring_input: ScoringInput
    ) -> Dict:
        """
        执行评分（所有模式统一入口）

        Args:
            scoring_input: 评分输入

        Returns:
            GLM返回的JSON（已验证格式）

        Raises:
            ValueError: 输入验证失败
            Exception: API调用失败
        """
        # 输入验证
        self._validate_input(scoring_input)

        # 构造Prompt
        prompt = self._build_prompt(scoring_input)

        # 调用GLM API
        response = await self._call_glm_api(prompt)

        # 验证返回格式
        validated = self._validate_response(response, scoring_input.papers)

        return validated

    def _validate_input(self, input_data: ScoringInput) -> None:
        """
        验证输入

        检查：
        1. 模式匹配
        2. 论文数量限制（≤4篇）
        3. 跨类别检查

        Args:
            input_data: 输入数据

        Raises:
            ValueError: 验证失败
        """
        # 检查论文数量
        if len(input_data.papers) > 4:
            raise ValueError(
                f"TOO_MANY_ITEMS: 一次最多处理4篇，当前{len(input_data.papers)}篇。"
                "请分批：同轮不超过4篇，且同一类别内逐轮扩大"
            )

        # 检查跨类别（如果有显式category）
        if input_data.category:
            # 所有论文应属于同一类别（暂不强制，仅警告）
            logger.info(f"Scoring {len(input_data.papers)} papers in category {input_data.category}")

        # PD模式检查
        if input_data.mode == "PD":
            if not input_data.pair or len(input_data.pair) != 2:
                raise ValueError("PD模式需要pair参数（2个ID）")

        # MT模式检查
        if input_data.mode == "MT":
            if not input_data.group or len(input_data.group) not in [3, 4]:
                raise ValueError("MT模式需要group参数（3-4个ID）")

    def _build_prompt(self, input_data: ScoringInput) -> str:
        """
        构造Prompt

        Args:
            input_data: 输入数据

        Returns:
            完整Prompt字符串
        """
        # 序列化papers为JSON
        papers_json = json.dumps(
            [p.model_dump() for p in input_data.papers],
            ensure_ascii=False,
            indent=2
        )

        # 填充模板
        prompt = GLM_UNIFIED_PROMPT_TEMPLATE.format(
            mode=input_data.mode,
            category=input_data.category or "cs.CV",
            papers_json=papers_json
        )

        return prompt

    async def _call_glm_api(
        self,
        prompt: str,
        model: str = "glm-4-flash"
    ) -> Dict:
        """
        调用GLM API（带重试）

        Args:
            prompt: 完整Prompt
            model: 模型名称

        Returns:
            解析后的JSON

        Raises:
            Exception: 所有重试失败
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json; charset=UTF-8"
        }

        payload = {
            "model": model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.2,
            "top_p": 0.6,
            "stream": False
        }

        last_error = None

        for attempt in range(self.max_retries):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    logger.info(f"Calling GLM API (attempt {attempt + 1}/{self.max_retries})")
                    response = await client.post(
                        self.endpoint,
                        headers=headers,
                        json=payload
                    )
                    response.raise_for_status()
                    data = response.json()

                    # 提取content
                    content = data["choices"][0]["message"]["content"]

                    # 处理多模态content（list格式）
                    if isinstance(content, list):
                        text = "".join([
                            item.get("text", "")
                            for item in content
                            if item.get("type") == "text"
                        ])
                    else:
                        text = str(content)

                    # 解析JSON
                    result = self._parse_json_response(text)

                    logger.info(f"GLM API call succeeded on attempt {attempt + 1}")
                    return result

            except httpx.HTTPStatusError as e:
                last_error = e
                logger.warning(f"HTTP error on attempt {attempt + 1}: {e}")
                if e.response.status_code == 429:
                    # 速率限制，等待更长时间
                    wait_time = 2 ** attempt
                    logger.info(f"Rate limited, waiting {wait_time}s...")
                    await asyncio.sleep(wait_time)
                elif attempt < self.max_retries - 1:
                    await asyncio.sleep(1.5)

            except (json.JSONDecodeError, KeyError) as e:
                last_error = e
                logger.warning(f"Parsing error on attempt {attempt + 1}: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1.5)

            except Exception as e:
                last_error = e
                logger.warning(f"Unexpected error on attempt {attempt + 1}: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1.5)

        # 所有重试失败
        raise Exception(f"GLM API failed after {self.max_retries} attempts: {last_error}")

    def _parse_json_response(self, text: str) -> Dict:
        """
        解析JSON响应（处理markdown代码块）

        Args:
            text: GLM返回的文本

        Returns:
            解析后的字典

        Raises:
            json.JSONDecodeError: 解析失败
        """
        # 移除markdown代码块标记
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end != -1:
                text = text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            if end != -1:
                text = text[start:end].strip()

        return json.loads(text)

    def _validate_response(
        self,
        response: Dict,
        papers: List[PaperIn]
    ) -> Dict:
        """
        验证GLM返回格式

        必须符合：{"<filename>.pdf": {"score": int, "detail": {...}}}

        Args:
            response: GLM返回的JSON
            papers: 输入的论文列表

        Returns:
            验证后的字典

        Raises:
            ValueError: 格式不符
        """
        if not isinstance(response, dict):
            raise ValueError("GLM返回必须是字典")

        # 检查是否包含filename键
        expected_filenames = {p.filename for p in papers}

        for filename in expected_filenames:
            if filename not in response:
                logger.warning(f"Missing filename in response: {filename}")
                # 可以选择抛出异常或自动补充默认值
                # 这里选择抛出异常
                raise ValueError(f"GLM返回缺失filename键: {filename}")

            paper_score = response[filename]
            if "score" not in paper_score or "detail" not in paper_score:
                raise ValueError(f"论文{filename}缺少score或detail字段")

            # 验证score范围
            score = paper_score["score"]
            if not isinstance(score, int) or score < 0 or score > 100:
                raise ValueError(f"论文{filename}的score无效: {score}")

        logger.info(f"Response validated: {len(response)} papers scored")
        return response


# 全局单例
_client: Optional[ScoringGLMClient] = None


def get_scoring_glm_client(api_key: str) -> ScoringGLMClient:
    """获取全局GLM客户端实例"""
    global _client
    if _client is None:
        _client = ScoringGLMClient(api_key=api_key)
    return _client
