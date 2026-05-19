"""
缓存验证与管理模块（v3.0 - 支持100分制）
提供缓存验证、清理和管理功能
"""
from typing import Optional
from datetime import datetime
from pydantic import ValidationError
from schemas import PaperScore


class CacheValidator:
    """缓存验证器 - 验证缓存的评分数据是否有效（支持5分制和100分制）"""

    @staticmethod
    def validate_score(score: PaperScore) -> bool:
        """
        验证评分对象是否符合要求

        检查项：
        1. 所有维度分数在有效范围内（100分制：0-100，5分制：1-5）
        2. 必填字段不为空
        3. 数据结构完整
        """
        try:
            # 检查必填字段
            if not score.arxiv_id:
                return False

            if not isinstance(score.scores, dict):
                return False

            # 检查 schema_version
            schema_version = score.scores.get('schema_version', '1.0')
            is_v2 = schema_version == '2.0'  # 100分制

            # 检查 scores 字典结构
            scores_dict = score.scores.get('scores', {})
            if not scores_dict:
                return False

            # 检查维度分数范围
            required_dimensions = ['novelty', 'technical_depth', 'empirical_rigor', 'clarity', 'relevance']
            for dim_key in required_dimensions:
                dim_data = scores_dict.get(dim_key)
                if not dim_data or not isinstance(dim_data, dict):
                    return False

                dim_score = dim_data.get('score')
                if dim_score is None:
                    return False

                # 根据版本验证分数范围
                if is_v2:
                    # v2.0: 100分制，范围 0-100
                    if dim_score < 0 or dim_score > 100:
                        return False
                else:
                    # v1.0: 5分制，范围 1-5
                    if dim_score < 1 or dim_score > 5:
                        return False

            # 检查列表字段
            highlights = score.scores.get('highlights')
            risks = score.scores.get('risks')
            evidence_spans = score.scores.get('evidence_spans')

            if highlights is None or risks is None or evidence_spans is None:
                return False

            # 检查加权总分范围
            if is_v2:
                # v2.0: 0-100
                if score.weighted_total < 0 or score.weighted_total > 100:
                    return False
            else:
                # v1.0: 1-5
                if score.weighted_total < 1 or score.weighted_total > 5:
                    return False

            return True

        except (AttributeError, TypeError, ValidationError, KeyError):
            return False

    @staticmethod
    def is_cache_expired(created_at: datetime, ttl_seconds: int = 3600) -> bool:
        """检查缓存是否过期（默认1小时）"""
        time_diff = (datetime.utcnow() - created_at).total_seconds()
        return time_diff >= ttl_seconds


class CacheManager:
    """内存缓存管理器"""

    def __init__(self):
        self._cache: dict[str, PaperScore] = {}

    def get(self, arxiv_id: str) -> Optional[PaperScore]:
        """获取缓存的评分"""
        return self._cache.get(arxiv_id)

    def set(self, arxiv_id: str, score: PaperScore):
        """设置缓存（验证后存储）"""
        if CacheValidator.validate_score(score):
            self._cache[arxiv_id] = score

    def delete(self, arxiv_id: str):
        """删除指定缓存"""
        self._cache.pop(arxiv_id, None)

    def clear(self):
        """清空所有缓存"""
        self._cache.clear()

    def size(self) -> int:
        """返回缓存大小"""
        return len(self._cache)


# 全局缓存实例
_global_cache = CacheManager()


def get_cache() -> CacheManager:
    """获取全局缓存实例"""
    return _global_cache
