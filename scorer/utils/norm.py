"""norm — 由 utils.py 拆出"""

import re

def estimate_variable_cost(text: str, cost_type: str) -> float:
    """P45-GAP-VARCOST: 可变费用估算函数"""
    m = re.search(r'(?:最多|至多)(\d+)只', text)
    if m:
        return int(m.group(1)) * 0.6  # '最多N' → 期望0.6N
    m = re.search(r'(\d+)只以上', text)
    if m:
        return int(m.group(1)) + 0.5  # 'N只以上' → 期望N+0.5
    return 2.0  # 默认


def converge_factor_for_threshold(threshold: int) -> float:
    """P53-ARCH-6-SPEC: 收敛难度修正系数
    converge_factor = 1.0 + 0.1 × floor(threshold / 2500)
    threshold=5000 → 1.2, threshold=10000 → 1.4, threshold=15000 → 1.6
    """
    return 1.0 + 0.1 * (threshold // 2500)


def clamp(value: float, lo: float = 0.0, hi: float = 10.0) -> float:
    return max(lo, min(hi, value))


def normalize_to_range(score: float, all_scores: list[float], lo: float = 0.0, hi: float = 3.0) -> float:
    """§5.7 SYN聚合公式: min-max归一化

    将 score 在 all_scores 列表中进行 min-max 归一化到 [lo, hi] 区间。
    方法：在整个 D 卡组的卡之间做排名。

    Args:
        score: 当前卡的目标维度评分（如 TI_score）
        all_scores: D 中所有卡的该维度评分列表
        lo: 归一化目标下限（默认 0）
        hi: 归一化目标上限（默认 3）

    Returns:
        float: 归一化后的值，落在 [lo, hi] 区间内。
        若 all_scores 中所有值相等，返回 (lo+hi)/2（中值）。
    """
    if not all_scores:
        return (lo + hi) / 2.0
    _min = min(all_scores)
    _max = max(all_scores)
    if _max == _min:
        return (lo + hi) / 2.0
    return lo + (score - _min) / (_max - _min) * (hi - lo)


def lookup_norm(table: list[tuple], val: int | None) -> float:
    """在归一化查找表中查找值"""
    if val is None:
        return 0.0
    for lo, hi, v in table:
        if val >= lo and (hi is None or val <= hi):
            return v
    return 0.0


def get_atk_normalized(atk: int | None) -> float:
    """spec §补充5: 根据ATK值返回归一化价值"""
    from probability_tables import ATK_NORM
    return lookup_norm(ATK_NORM, atk)


def get_def_normalized(def_val: int | None) -> float:
    """spec §补充5: 根据DEF值返回归一化价值"""
    from probability_tables import DEF_NORM
    return lookup_norm(DEF_NORM, def_val)


def get_level_normalized(level: int | None) -> float:
    """spec §补充5: 根据等级返回归一化价值"""
    from probability_tables import LEVEL_NORMALIZATION
    if level is None:
        return 0.0
    if level >= 9:
        return 0.2
    return LEVEL_NORMALIZATION.get(level, 0.0)
