"""_estimates — 由 cost_extractor.py 拆出"""


import re
from typing import Optional

def _cost_avail(text: str, cost_type: str) -> float:
    """估算cost的可得性因子 P52-ARCH-1"""
    # 手卡cost → 天然高可得性
    if cost_type in ('discard',):
        return 0.90
    # 场上cost → 需要先上场
    if cost_type in ('field_monster', 'destroy_own', 'send_to_gy'):
        base = 0.70
        if re.search(r'表侧表示', text):
            base -= 0.10  # 限定表侧→窄化
        if re.search(r'(?:永续魔法|永续陷阱|特定)', text):
            base -= 0.10  # 限定类型→窄化
        return max(base, 0.30)
    # 墓地cost
    if cost_type in ('banish',):
        return 0.65
    return 0.80


def _rarity_penalty(text: str, cost_type: str) -> float:
    """计算cost条件稀缺性惩罚 P52-FIX-3"""
    penalty = 0.0
    if re.search(r'表侧表示', text):
        penalty += 0.10
    if re.search(r'永续魔法|永续陷阱', text):
        penalty += 0.12
    if re.search(r'自己场上', text):
        penalty += 0.05  # 场上存在→需要先出
    return min(penalty, 0.50)


# ===== P53-ARCH-6: 阈值解放成本估算 =====

# spec §3.4.5 stat_func 命名↔代码 internal threshold_type 命名映射


def _estimate_tributes_for_threshold(threshold: int, threshold_type: str,
                                     candidates: Optional[list[int]] = None) -> int:
    """P53-ARCH-6: 估算阈值型解放cost所需的期望解放数量
    N_expected = ceil(threshold / avg_stat_in_pool)

    默认D中怪兽ATK+DEF期望≈3000（覆盖下级~2800~3200）
    等级期望≈4（下级为主）
    COUNT_MULTIPLY: 数量×系数≥X → N_expected = ceil(threshold / coefficient)

    当提供candidates时使用贪心算法（从大到小凑阈值）；否则使用默认统计值。
    threshold_type 同时接受 spec §3.4.5 的 stat_func 命名
    （"atk + def" / "atk" / "def" / "level"）和代码内部命名
    （"ATK_DEF_SUM" / "ATK_SUM" / "DEF_SUM" / "LEVEL_SUM"）。
    对应spec §3.4.5 estimate_tributes_for_threshold(threshold_info, D).
    """
    import math
    # 若有候选数据→贪心算法（spec §3.4.5 贪心：从大到小凑阈值）
    if candidates is not None and len(candidates) > 0:
        candidates.sort(reverse=True)
        accumulated = 0
        count = 0
        for val in candidates:
            accumulated += val
            count += 1
            if accumulated >= threshold:
                break
        if accumulated < threshold:
            avg = accumulated / max(1, count)
            count = math.ceil(threshold / max(1, avg))
        return max(1, count)

    # 统一 spec 风格 stat_func 命名与代码内部命名
    normalized = _STAT_FUNC_TO_TYPE.get(threshold_type, threshold_type)

    # 无D信息→使用默认统计值（spec §3.4.5）
    if normalized == "ATK_DEF_SUM":
        avg_stat = 3000  # 默认下级怪兽ATK+DEF≈3000
    elif normalized == "LEVEL_SUM":
        avg_stat = 4  # 默认等级期望
    elif normalized == "DEF_SUM":
        avg_stat = 1200  # spec: 默认守备力期望1200
    elif normalized == "ATK_SUM":
        avg_stat = 1500
    elif normalized == "COUNT_MULTIPLY":
        # threshold存储为系数（如500），期望数为该系数在卡组中的可支付次数
        # 默认假设D中有3张可消耗卡，每张提供1个单位
        coefficient = max(threshold, 1)
        return max(1, min(3, math.ceil(5000 / coefficient)))
    else:
        avg_stat = threshold / 4  # 保守：假设4只能凑满
    return max(1, math.ceil(threshold / max(1, avg_stat)))


# ===== P52-FIX-3: scope_constraints填充 =====


_STAT_FUNC_TO_TYPE = {
    "atk + def": "ATK_DEF_SUM",
    "atk":       "ATK_SUM",
    "def":       "DEF_SUM",
    "level":     "LEVEL_SUM",
}
# 反向映射：type → spec 描述性 stat_func 名称


_TYPE_TO_STAT_FUNC = {v: k for k, v in _STAT_FUNC_TO_TYPE.items()}
