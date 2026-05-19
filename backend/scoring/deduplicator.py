"""
去重模块 - 消除同分现象

核心功能：
1. 识别同分论文组
2. 使用多级判据进行排序
3. 应用微调确保分数唯一性
4. 保持原始评分的相对顺序和合理性

判据优先级：
1. B_total（方法/证据导向）- 主要判据
2. A_total（架构/范式导向）- 次要判据
3. C_total（产品/落地导向）- 第三判据
4. experiments_score（实验分数）
5. innovation_score（创新分数）
6. 文件名字典序（确保确定性）
"""
import logging
from typing import Dict, List, Tuple
from collections import defaultdict

logger = logging.getLogger(__name__)


class ScoreDeduplicator:
    """
    分数去重器 - 消除同分现象
    """

    def __init__(self, adjustment_step: int = 1, max_adjustment: int = 5):
        """
        初始化去重器

        Args:
            adjustment_step: 微调步长（默认1分）
            max_adjustment: 最大微调幅度（默认±5分）
        """
        self.adjustment_step = adjustment_step
        self.max_adjustment = max_adjustment

    def deduplicate(self, scores_dict: Dict) -> Dict:
        """
        对评分结果进行去重

        改进策略：
        1. 按分数分组
        2. 对每组内的论文排序
        3. 在组内分配唯一分数（尽量接近原分数）
        4. 全局检查并修正剩余冲突

        Args:
            scores_dict: 评分字典 {filename: {score: int, detail: {...}}}

        Returns:
            去重后的评分字典（分数唯一）
        """
        # 1. 按分数分组
        score_groups = self._group_by_score(scores_dict)

        # 2. 对每个同分组进行处理
        adjustments = {}
        used_scores = set()

        # 按分数从高到低处理
        for score in sorted(score_groups.keys(), reverse=True):
            filenames = score_groups[score]

            if len(filenames) == 1:
                # 无同分，直接使用原分数
                if score not in used_scores:
                    adjustments[filenames[0]] = score
                    used_scores.add(score)
                else:
                    # 分数被占用，找新分数
                    paper_info = self._get_paper_info(filenames[0], scores_dict)
                    new_score = self._find_available_score(score, used_scores, paper_info)
                    adjustments[filenames[0]] = new_score
                    used_scores.add(new_score)
                    logger.info(f"{filenames[0]}: {score} -> {new_score} (conflict resolution)")
            else:
                # 有同分，需要在组内分配
                logger.info(f"Resolving {len(filenames)} papers with score {score}")
                group_adjustments = self._resolve_group_ties(
                    score, filenames, scores_dict, used_scores
                )
                adjustments.update(group_adjustments)
                used_scores.update(group_adjustments.values())

        # 3. 应用调整后的分数
        result = {}
        for filename, paper_data in scores_dict.items():
            new_score = adjustments[filename]
            result[filename] = {
                "score": new_score,
                "detail": {
                    **paper_data["detail"],
                    "original_score": paper_data["score"],
                    "adjusted": new_score != paper_data["score"]
                }
            }

        # 4. 验证唯一性
        self._verify_uniqueness(result)

        adjusted_count = len([r for r in result.values() if r['detail']['adjusted']])
        logger.info(f"Deduplication complete: {adjusted_count}/{len(result)} scores adjusted")

        return result

    def _group_by_score(self, scores_dict: Dict) -> Dict[int, List[str]]:
        """
        按分数分组

        Args:
            scores_dict: 评分字典

        Returns:
            {score: [filenames]}
        """
        groups = defaultdict(list)
        for filename, paper_data in scores_dict.items():
            score = paper_data["score"]
            groups[score].append(filename)
        return groups

    def _get_paper_info(self, filename: str, scores_dict: Dict) -> Dict:
        """
        提取论文信息

        Args:
            filename: 文件名
            scores_dict: 评分字典

        Returns:
            论文信息字典
        """
        paper_data = scores_dict[filename]
        detail = paper_data["detail"]
        systems = detail.get("systems", {})

        return {
            "filename": filename,
            "original_score": paper_data["score"],
            "B_total": systems.get("B_total", 0),
            "A_total": systems.get("A_total", 0),
            "C_total": systems.get("C_total", 0),
            "experiments_score": detail.get("experiments_score", 0),
            "innovation_score": detail.get("innovation_score", 0),
            "recommendation": detail.get("recommendation", ""),
            "confidence": detail.get("confidence", "medium")
        }

    def _resolve_group_ties(
        self,
        base_score: int,
        filenames: List[str],
        scores_dict: Dict,
        used_scores: set
    ) -> Dict[str, int]:
        """
        解决一组同分论文的冲突

        策略：
        1. 对组内论文排序（按质量从高到低）
        2. 最佳论文保留原分数（如果可用）或向上调整
        3. 其他论文依次向下分配
        4. 确保调整幅度合理（不超过±10分）

        Args:
            base_score: 基准分数
            filenames: 同分的文件名列表
            scores_dict: 完整评分字典
            used_scores: 已使用的分数集合

        Returns:
            {filename: adjusted_score}
        """
        # 1. 提取并排序论文
        papers = [self._get_paper_info(f, scores_dict) for f in filenames]
        sorted_papers = sorted(
            papers,
            key=lambda p: (
                self._recommendation_priority(p["recommendation"]),
                self._confidence_priority(p["confidence"]),
                p["B_total"],
                p["A_total"],
                p["C_total"],
                p["experiments_score"],
                p["innovation_score"],
                -ord(p["filename"][0])
            ),
            reverse=True
        )

        # 2. 分配分数
        adjustments = {}
        n = len(sorted_papers)

        for i, paper in enumerate(sorted_papers):
            if i == 0 and base_score not in used_scores:
                # 最佳论文，保留原分数
                adjustments[paper["filename"]] = base_score
                logger.debug(f"  {paper['filename']}: {base_score} (best in group, unchanged)")
            else:
                # 其他论文，找附近可用分数
                # 排名越靠前，优先向上；排名靠后，优先向下
                is_top_half = i < n // 2
                new_score = self._find_available_score_bounded(
                    base_score, used_scores, paper, prefer_up=is_top_half,
                    max_distance=min(10, n)  # 限制调整幅度
                )
                adjustments[paper["filename"]] = new_score
                logger.debug(
                    f"  {paper['filename']}: {base_score} -> {new_score} "
                    f"(rank {i+1}/{n}, B={paper['B_total']}, A={paper['A_total']})"
                )
                used_scores.add(new_score)

        return adjustments

    def _rank_all_papers(self, scores_dict: Dict) -> List[Dict]:
        """
        全局排序所有论文

        Args:
            scores_dict: 评分字典

        Returns:
            排序后的论文列表
        """
        papers = []
        for filename, paper_data in scores_dict.items():
            detail = paper_data["detail"]
            systems = detail.get("systems", {})

            papers.append({
                "filename": filename,
                "original_score": paper_data["score"],
                "B_total": systems.get("B_total", 0),
                "A_total": systems.get("A_total", 0),
                "C_total": systems.get("C_total", 0),
                "experiments_score": detail.get("experiments_score", 0),
                "innovation_score": detail.get("innovation_score", 0),
                "recommendation": detail.get("recommendation", ""),
                "confidence": detail.get("confidence", "medium")
            })

        # 多级排序
        sorted_papers = sorted(
            papers,
            key=lambda p: (
                # 优先级1: 原始分数（高分优先）
                p["original_score"],
                # 优先级2: 推荐等级
                self._recommendation_priority(p["recommendation"]),
                # 优先级3: 置信度
                self._confidence_priority(p["confidence"]),
                # 优先级4: B_total
                p["B_total"],
                # 优先级5: A_total
                p["A_total"],
                # 优先级6: C_total
                p["C_total"],
                # 优先级7: experiments_score
                p["experiments_score"],
                # 优先级8: innovation_score
                p["innovation_score"],
                # 优先级9: 文件名
                -ord(p["filename"][0])
            ),
            reverse=True
        )

        return sorted_papers

    def _find_available_score_bounded(
        self,
        target_score: int,
        used_scores: set,
        paper_info: Dict,
        prefer_up: bool = True,
        max_distance: int = 10
    ) -> int:
        """
        找到可用的分数（有界搜索）

        Args:
            target_score: 目标分数
            used_scores: 已使用的分数集合
            paper_info: 论文信息
            prefer_up: 是否优先向上搜索
            max_distance: 最大搜索距离

        Returns:
            可用的分数
        """
        if prefer_up:
            # 优先向上搜索
            for offset in range(1, max_distance + 1):
                score_up = target_score + offset
                if 0 <= score_up <= 100 and score_up not in used_scores:
                    return score_up
                score_down = target_score - offset
                if 0 <= score_down <= 100 and score_down not in used_scores:
                    return score_down
        else:
            # 优先向下搜索
            for offset in range(1, max_distance + 1):
                score_down = target_score - offset
                if 0 <= score_down <= 100 and score_down not in used_scores:
                    return score_down
                score_up = target_score + offset
                if 0 <= score_up <= 100 and score_up not in used_scores:
                    return score_up

        # 扩大搜索范围
        return self._find_available_score(target_score, used_scores, paper_info)

    def _find_available_score(
        self,
        target_score: int,
        used_scores: set,
        paper_info: Dict
    ) -> int:
        """
        找到可用的分数（避免冲突）

        策略：
        - 从target_score开始，交替向上/向下搜索
        - 优先选择最接近target_score的可用分数
        - 考虑论文质量，高质量论文优先向上调整

        Args:
            target_score: 目标分数
            used_scores: 已使用的分数集合
            paper_info: 论文信息（用于决定调整方向）

        Returns:
            可用的分数
        """
        # 根据论文质量决定搜索偏好
        # 高质量论文（B_total/A_total较高）优先向上
        quality_score = (
            paper_info["B_total"] * 0.4 +
            paper_info["A_total"] * 0.35 +
            paper_info["C_total"] * 0.25
        )
        prefer_up = quality_score >= 85  # 高于85分的论文优先向上

        max_offset = 20  # 最大搜索范围

        if prefer_up:
            # 高质量论文：优先向上搜索
            for offset in range(1, max_offset + 1):
                # 先试向上
                score_up = target_score + offset
                if 0 <= score_up <= 100 and score_up not in used_scores:
                    logger.debug(f"  {paper_info['filename']}: {target_score} -> {score_up} (up, quality={quality_score:.1f})")
                    return score_up
                # 再试向下
                score_down = target_score - offset
                if 0 <= score_down <= 100 and score_down not in used_scores:
                    logger.debug(f"  {paper_info['filename']}: {target_score} -> {score_down} (down, quality={quality_score:.1f})")
                    return score_down
        else:
            # 低质量论文：优先向下搜索
            for offset in range(1, max_offset + 1):
                # 先试向下
                score_down = target_score - offset
                if 0 <= score_down <= 100 and score_down not in used_scores:
                    logger.debug(f"  {paper_info['filename']}: {target_score} -> {score_down} (down, quality={quality_score:.1f})")
                    return score_down
                # 再试向上
                score_up = target_score + offset
                if 0 <= score_up <= 100 and score_up not in used_scores:
                    logger.debug(f"  {paper_info['filename']}: {target_score} -> {score_up} (up, quality={quality_score:.1f})")
                    return score_up

        # 如果没找到，扩大搜索范围到整个0-100
        logger.warning(f"  {paper_info['filename']}: Expanding search range for {target_score}")
        for score in range(0, 101):
            if score not in used_scores:
                return score

        # 真的没找到（不应该发生）
        logger.error(f"  {paper_info['filename']}: Could not find any available score!")
        return target_score

    def _force_unique_score(self, target_score: int, used_scores: set) -> int:
        """
        强制找到唯一分数（用于错误恢复）

        Args:
            target_score: 目标分数
            used_scores: 已使用的分数集合

        Returns:
            唯一的分数
        """
        # 从target_score开始向上搜索
        for offset in range(1, 101):
            score = target_score + offset
            if 0 <= score <= 100 and score not in used_scores:
                return score

        # 向下搜索
        for offset in range(1, 101):
            score = target_score - offset
            if 0 <= score <= 100 and score not in used_scores:
                return score

        # 真的没有可用分数（不应该发生）
        return target_score

    def _resolve_ties(
        self,
        base_score: int,
        filenames: List[str],
        scores_dict: Dict
    ) -> Dict[str, int]:
        """
        解决同分冲突

        策略：
        1. 使用多级判据排序
        2. 从最佳到最差依次分配分数
        3. 使用交替上下调整（保持平均分接近原始分）

        Args:
            base_score: 基准分数
            filenames: 同分的文件名列表
            scores_dict: 完整评分字典

        Returns:
            {filename: adjusted_score}
        """
        # 1. 提取论文数据并排序
        papers = []
        for filename in filenames:
            paper_data = scores_dict[filename]
            detail = paper_data["detail"]
            systems = detail.get("systems", {})

            papers.append({
                "filename": filename,
                "B_total": systems.get("B_total", 0),
                "A_total": systems.get("A_total", 0),
                "C_total": systems.get("C_total", 0),
                "experiments_score": detail.get("experiments_score", 0),
                "innovation_score": detail.get("innovation_score", 0),
                "recommendation": detail.get("recommendation", ""),
                "confidence": detail.get("confidence", "medium")
            })

        # 2. 多级排序（按优先级）
        sorted_papers = sorted(
            papers,
            key=lambda p: (
                # 优先级1: 推荐等级（强烈推荐 > 推荐 > 中立）
                self._recommendation_priority(p["recommendation"]),
                # 优先级2: 置信度（high > medium > low）
                self._confidence_priority(p["confidence"]),
                # 优先级3: B_total（方法/证据）
                p["B_total"],
                # 优先级4: A_total（架构/范式）
                p["A_total"],
                # 优先级5: C_total（产品/落地）
                p["C_total"],
                # 优先级6: experiments_score
                p["experiments_score"],
                # 优先级7: innovation_score
                p["innovation_score"],
                # 优先级8: 文件名（确保确定性）
                -ord(p["filename"][0])  # 负数使得字母序靠前的排在后面
            ),
            reverse=True  # 从高到低排序
        )

        # 3. 分配调整后的分数（交替上下调整）
        adjustments = {}
        n = len(sorted_papers)

        for i, paper in enumerate(sorted_papers):
            if n == 1:
                # 只有一篇，不调整
                adjustments[paper["filename"]] = base_score
            else:
                # 交替上下调整
                # 排名最高的向上调，次高的向下调（小幅度），以此类推
                offset = self._calculate_offset(i, n, base_score)
                adjusted_score = base_score + offset
                adjustments[paper["filename"]] = adjusted_score

                logger.debug(
                    f"  {paper['filename']}: rank {i+1}/{n}, "
                    f"B={paper['B_total']}, A={paper['A_total']}, C={paper['C_total']}, "
                    f"offset={offset:+d} -> {adjusted_score}"
                )

        return adjustments

    def _calculate_offset(self, rank: int, total: int, base_score: int) -> int:
        """
        计算分数偏移量（交替上下调整）

        策略：
        - rank 0（最佳）: 向上调整最多
        - rank 1: 保持原分或微调
        - rank 2: 向下调整
        - 以此类推，交替进行

        Args:
            rank: 当前排名（0-based，0是最佳）
            total: 总数
            base_score: 基准分数

        Returns:
            偏移量（可正可负）
        """
        if total <= 1:
            return 0

        # 计算最大可调整的范围（避免超出0-100边界）
        max_up = min(self.max_adjustment, 100 - base_score)
        max_down = min(self.max_adjustment, base_score)

        # 分配策略：从中心向两侧展开
        # 排名越好，分数越高
        half = total // 2

        if rank < half:
            # 上半部分：向上调整
            # rank 0 -> +max_up
            # rank 1 -> +max_up//2
            # ...
            step = rank + 1
            offset = max(1, (half - rank) * self.adjustment_step)
            return min(offset, max_up)
        else:
            # 下半部分：向下调整
            # rank total-1 -> -max_down
            # rank total-2 -> -max_down//2
            # ...
            step = rank - half + 1
            offset = -max(1, step * self.adjustment_step)
            return max(offset, -max_down)

    def _recommendation_priority(self, recommendation: str) -> int:
        """
        推荐等级优先级

        Args:
            recommendation: 推荐等级

        Returns:
            优先级分数（越高越好）
        """
        priority_map = {
            "强烈推荐": 3,
            "推荐": 2,
            "中立": 1,
            "": 0
        }
        return priority_map.get(recommendation, 0)

    def _confidence_priority(self, confidence: str) -> int:
        """
        置信度优先级

        Args:
            confidence: 置信度等级

        Returns:
            优先级分数（越高越好）
        """
        priority_map = {
            "high": 3,
            "medium": 2,
            "low": 1,
            "": 0
        }
        return priority_map.get(confidence, 0)

    def _verify_uniqueness(self, result: Dict) -> None:
        """
        验证分数唯一性

        Args:
            result: 去重后的结果

        Raises:
            ValueError: 如果仍有重复分数
        """
        scores = [paper_data["score"] for paper_data in result.values()]
        unique_scores = set(scores)

        if len(scores) != len(unique_scores):
            # 统计重复分数
            from collections import Counter
            counter = Counter(scores)
            duplicates = {score: count for score, count in counter.items() if count > 1}
            raise ValueError(
                f"Deduplication failed: {len(duplicates)} scores still have duplicates: {duplicates}"
            )

        logger.info(f"Uniqueness verified: {len(scores)} papers, {len(unique_scores)} unique scores")


# 全局单例
_deduplicator = None


def get_deduplicator() -> ScoreDeduplicator:
    """获取全局去重器实例"""
    global _deduplicator
    if _deduplicator is None:
        _deduplicator = ScoreDeduplicator()
    return _deduplicator
