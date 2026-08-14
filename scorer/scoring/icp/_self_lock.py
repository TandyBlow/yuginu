"""_self_lock — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from model.card import effect_heads
from model.card import (
    Card, ROW_MAIN,
)
from probability_tables import (
    SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS,
)


def calculate_self_lock_penalty(meta) -> float:
    """补充6: 计算单个效果的自肃扣分

    spec §4.3: lock_penalty = SELF_LOCK_PENALTIES[lock.lock_type] × DURATION_PENALTY_MODIFIERS[lock.duration]
    """
    from probability_tables import SELF_LOCK_PENALTIES, DURATION_PENALTY_MODIFIERS
    penalty = 0.0
    for lock in meta.self_lock:
        base = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
        duration_mod = DURATION_PENALTY_MODIFIERS.get(lock.duration, 1.0)
        penalty += base * duration_mod
    return penalty


def _apply_self_lock_penalty(card: Card) -> float:
    """§4.3 自肃扣分: sum(base × duration_mult × timing_mult × scope_mult × conflict_ratio)。

    由原 calculate_icp 内联块逐字搬出(split 引入 _apply_self_lock_penalty 调用点但未建函数),
    零行为变更。OPPONENT_ONLY scope 的 LOCK 是正面封锁, 跳过。
    """
    total = 0.0
    for m in effect_heads(card, ROW_MAIN):
        for lock in m.self_lock:
            # §4.3.0.3: OPPONENT_ONLY scope的LOCK是正面封锁（非自肃），跳过扣分
            if lock.scope == 'OPPONENT_ONLY':
                continue
            # §3.2.1 G1 范围修饰符：双方对称封锁由正面 LOCK 原子 ×0.80 建模
            # （"对称惩罚 0.80"），不再额外按自肃扣分，避免双计
            if lock.scope == 'BOTH_PLAYERS':
                continue
            penalty = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
            # §3.2.1 H2: 自肃效果含 is_negation_immune → 不可被无效规避 → 惩罚 ×1.3
            if m.is_negation_immune:
                penalty *= 1.3
            duration_mod = DURATION_MODIFIERS.get(lock.duration, 1.0)
            timing_mod = TIMING_MODIFIERS.get(lock.timing, 1.0)
            # scope折扣：SELF仅影响卡自身→0.5；BOTH_PLAYERS双方受影响→0.65；DECK_WIDE全局→1.0
            if lock.scope == "DECK_WIDE":
                scope_mod = 1.0
            elif lock.scope == "BOTH_PLAYERS":
                scope_mod = 0.65  # 双方封锁，折扣介于SELF与DECK_WIDE之间
            else:
                scope_mod = 0.5   # SELF（默认）
            # conflict_ratio：与D中卡的实际冲突程度（暂用默认值0.5，由acc.py精细化）
            conflict_ratio = 1.0  # 默认全面冲突，acc.py中进一步细化
            total += penalty * duration_mod * timing_mod * scope_mod * conflict_ratio
    return total
