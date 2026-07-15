"""
utils.py — 全局工具函数
从 probability_tables.py 迁移而来，避免评分模块直接依赖概率表。
"""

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


def composite_discount(*discounts: float) -> float:
    """
    统一复合折扣计算规则（补充12 AMBIG）。

    规则：
    1. N=0：返回1.0
    2. N=1：直接返回该折扣
    3. N=2：两值之积
    4. N≥3：两值之积 × 0.90^(N-2)（每多一个约束，额外折中系数×0.90）

    理由："第三个0.90"反映多个条件同时满足的额外门槛——
    当场上同时需要"己方怪兽参战"+"排除自身"+"在伤害步骤"三个条件时，
    其组合概率低于两两独立概率的简单乘积。每个额外约束增加约10%的组合门槛。
    """
    if len(discounts) == 0:
        return 1.0
    if len(discounts) == 1:
        return discounts[0]

    result = 1.0
    for d in discounts:
        result *= d

    # N-2个额外的折中系数
    for _ in range(len(discounts) - 2):
        result *= 0.90

    return result


def resolve_mid_dot(text: str) -> str:
    """P23-P2: 统一 '·' 消歧函数——将卡名/效果间的中点统一处理
    
    '·' 在中文/日文YGO文本中有多重含义，需根据上下文消歧：
    - 手卡·墓地 → 分离两项（AND）
    - 魔法·陷阱 → 并列
    - 攻击力·守备力 → 复合属性
    - 卡名中的· → 专有部分，不应拆分
    
    返回: 根据上下文替换后的文本
    """
    # 卡名中的·不处理（已被「」保护）
    # 在其他位置，统一替换为统一分隔符
    import re
    # 先从「」提取卡名，保护卡名中的·
    named_parts = re.findall(r'\u300c[^\u300d]+\u300d', text)
    placeholders = {}
    for i, part in enumerate(named_parts):
        ph = f'__NAMED_{i}__'
        placeholders[ph] = part
        text = text.replace(part, ph)
    # 在非卡名部分替换·为统一分隔符
    text = text.replace('·', ' / ')
    # 恢复卡名
    for ph, part in placeholders.items():
        text = text.replace(ph, part)
    return text


def resolve_unknown_atk(atk: int | None, effect_text: str) -> int:
    """处理 ATK='?' 的卡片，尝试从效果文本推断"""
    if atk is not None:
        return atk
    m = re.search(r'攻击力[变成|变为|是](\d+)', effect_text)
    if m:
        return int(m.group(1))
    m = re.search(r'攻击力[·･]守备力[变成|变为|是].{0,10}(\d+)', effect_text)
    if m:
        return int(m.group(1))
    return 1500  # 全局中位数


def expected_uses_per_turn(freq: str, copies_in_deck: int, recovery_count: int) -> float:
    """计算同名卡每回合期望使用次数"""
    if freq in ('HARD_OPT_CARDNAME', 'HARD_OPT_PER_EFFECT', 'HARD_OPT_PER_EFFECT_SINGLE'):
        return 1.0
    if freq == 'SOFT_OPT':
        return min(copies_in_deck, 1.0 + 0.3 * recovery_count / 10)
    if freq == 'CHOOSE_ONE_PER_TURN':
        return 1.0
    if freq == 'TWICE_PER_TURN':
        return min(copies_in_deck, 1.7)  # P52-FIX-8: ×1.7
    if freq == 'PER_ZONE_ENTRY_ONE_TIME_USE':
        return min(copies_in_deck, 1.25)  # P57-FIX-6: ×1.25
    if freq == 'SHARED_OPT':
        return 1.0  # P54-FIX-5: max聚合
    return min(copies_in_deck, 2.0)


# spec §3.4.5 stat_func 命名→代码 internal threshold_type 命名映射
_STAT_FUNC_TO_TYPE = {
    "atk + def": "ATK_DEF_SUM",
    "atk":       "ATK_SUM",
    "def":       "DEF_SUM",
    "level":     "LEVEL_SUM",
}


def estimate_tributes_for_threshold(threshold: int, threshold_type: str = "ATK_DEF_SUM") -> int:
    """P53-ARCH-6: 估算阈值型解放cost所需的期望解放数量
    N_expected = ceil(threshold / avg_stat_in_pool)

    默认D中怪兽ATK+DEF期望≈3000（覆盖下级~2800~3200）
    COUNT_MULTIPLY: 数量×系数≥X → N_expected = ceil(threshold / coefficient)

    threshold_type 同时接受 spec §3.4.5 的 stat_func 命名
    （"atk + def" / "atk" / "def" / "level"）和代码内部命名
    （"ATK_DEF_SUM" / "ATK_SUM" / "DEF_SUM" / "LEVEL_SUM"）。
    对应spec §3.4.5 estimate_tributes_for_threshold(threshold_info, D).
    """
    import math
    normalized = _STAT_FUNC_TO_TYPE.get(threshold_type, threshold_type)
    if normalized == "ATK_DEF_SUM":
        avg_stat = 3000  # 默认下级怪兽ATK+DEF≈3000
    elif normalized == "LEVEL_SUM":
        avg_stat = 4  # 默认等级期望
    elif normalized == "DEF_SUM":
        avg_stat = 1200  # spec: 默认守备力期望1200
    elif normalized == "ATK_SUM":
        avg_stat = 1500
    elif normalized == "COUNT_MULTIPLY":
        # threshold作为系数（如500），默认3张可消耗卡
        coefficient = max(threshold, 1)
        return max(1, min(3, math.ceil(5000 / coefficient)))
    else:
        avg_stat = threshold / 4  # 保守：假设4只能凑满
    return max(1, math.ceil(threshold / max(1, avg_stat)))
