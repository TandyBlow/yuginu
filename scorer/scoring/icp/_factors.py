"""_factors — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List




def compute_self_select_discount(N_cards: int, zones: List[str], is_mandatory: bool) -> float:
    """P44-GAP-3A: 对方自选去除折扣计算（按§3.4.1.1 spec公式）

    Args:
        N_cards: 需去除的卡数量（当前未使用，保留供后续精细调节）
        zones: 涉及的区域集合，如 OPPONENT_HAND, OPPONENT_FIELD 等
        is_mandatory: 是否强制（"必须"=True, "可以"=False）

    Returns:
        discount ∈ [0.40, 0.75] — 乘数越低表示对方自选造成的折扣越大
    """
    # 区域数修正：区域越多，对方选择空间越大
    zone_penalty = min(0.15, (len(zones) - 1) * 0.05)
    # 1区域→0, 2区域→-0.05, 3区域→-0.10, 4区域→-0.15
    base_discount = 0.65 - zone_penalty

    # 强制修正："必须"使折扣更轻（对方无法完全规避），"可以"使折扣更重
    if is_mandatory:
        base_discount += 0.05  # 强制→对方必须选够数量，无法完全避免
    else:
        base_discount -= 0.05  # 可选→对方可少选或不选

    base_discount = max(0.40, min(0.75, base_discount))
    return base_discount


# ===== P44-GAP-3B: removal_diminishing_factor — 大规模去除边际递减模型 =====
# 当去除数量N≥4时，线性加和严重高估实际价值。
# 前3张全价，第4-6张逐渐递减，第7+张大幅递减。
# 不同去除类型（BANISH/DESTROY vs BOUNCE vs SEND_TO_GY）有不同的递减曲线。


def diminishing_factor(i: int, removal_type: str = 'BANISH') -> float:
    """
    第i张卡的边际价值保留率。
    i是1-indexed（第1张被去除的卡）。

    Args:
        i: 第i张卡（1-indexed）
        removal_type: 去除类型（BANISH/DESTROY/BOUNCE/SEND_TO_GY等）

    Returns:
        边际保留率 ∈ [0.15, 1.0]
    """
    if removal_type == 'BOUNCE':
        # 弹回手卡：递减更慢——对方可重新使用弹回的卡
        if i <= 4:
            return 1.0
        elif i <= 7:
            return max(0.40, 1.0 - 0.08 * (i - 4))
            # i=5: 0.92, i=6: 0.84, i=7: 0.76
        else:
            return max(0.20, 1.0 - 0.08 * 3 - 0.15 * (i - 7))
            # i=8: 0.61, i=9: 0.46, i=10: 0.31
    else:
        # BANISH/DESTROY（不可逆去除）
        if i <= 3:
            return 1.0  # 全价
        elif i <= 6:
            return max(0.3, 1.0 - 0.15 * (i - 3))
            # i=4: 0.85, i=5: 0.70, i=6: 0.55
        else:
            return max(0.15, 1.0 - 0.15 * 3 - 0.20 * (i - 6))
            # i=7: 0.35, i=8: 0.15


def removal_diminishing_factor(N: int, removal_type: str = 'BANISH') -> float:
    """
    将diminishing_factor应用于N张卡的整体等效乘数。
    返回一个乘数，可直接与 N × base_value 相乘。

    对于N≤3直接返回1.0（无递减）。
    对于N≥4，计算 Σdiminishing_factor(i) / N。

    Args:
        N: 去除数量
        removal_type: 去除原子类型（'BANISH', 'DESTROY', 'BOUNCE', 'SEND_TO_GY'等）

    Returns:
        等效乘数 ∈ [0.15, 1.0]
    """
    if N <= 3:
        return 1.0
    total = sum(diminishing_factor(i, removal_type) for i in range(1, int(N) + 1))
    return total / N


def _marginal_factor_recover(N: int, target_location: str) -> float:
    """RECOVER边际递减因子（§3.2.1 D RECOVER边际递减模型）

    当 RECOVER 回收多张卡（≥2张）时，适用边际递减模型，防止线性累乘导致价值虚高。
    不同目标位置的边际递减曲线不同。
    """
    if target_location in ("RECOVER_TO_HAND", "RECOVER_TO_FIELD"):
        # 回手/回场：每张都可直接利用，边际递减较慢
        if N <= 3:
            return N
        elif N <= 6:
            return 3 + (N - 3) * 0.7
        else:
            return 3 + 3 * 0.7 + (N - 6) * 0.5
    elif target_location == "RECOVER_TO_DECK":
        # 回卡组：需再检索/抽到，边际递减较快
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) * 0.6
        else:
            return 2 + 3 * 0.6 + (N - 5) * 0.35
    elif target_location == "RECOVER_TO_EXTRA":
        # 回额外：介于回卡组和回手之间
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) * 0.65
        else:
            return 2 + 3 * 0.65 + (N - 5) * 0.40
    else:  # RECOVER_BANISH_TO_GY 等中间态
        return N
