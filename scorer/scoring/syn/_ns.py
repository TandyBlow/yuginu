"""_ns — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


def _calc_ns(card, deck):
    """§5.4 负协同（Negative Synergy, NS）
    精确对应spec公式：
      - 通召权冲突：+1.0（两者争夺同一次通召权）
      - 自肃冲突：+2.0（C的自肃封锁了X的核心效果）
      - 资源冲突：+1.5（C和X竞争同一类资源）
    """
    ns = 0.0
    # 检查C是否需要通常召唤
    c_needs_ns = getattr(card, 'requires_normal_summon', True)
    # 收集C的自肃（LOCK原子）
    c_locks = []
    for eff in card.effects:
        for atom in eff.atoms:
            if atom.type and atom.type.startswith("LOCK"):
                c_locks.append(atom.type)

    for other in deck:
        if other.name == card.name:
            continue

        # 通召权冲突
        other_needs_ns = getattr(other, 'requires_normal_summon', True)
        if c_needs_ns and other_needs_ns:
            ns += 1.0  # 两者争夺同一次通召权

        # 自肃冲突：C的LOCK封锁了X的核心效果
        if c_locks:
            for o_eff in other.effects:
                for o_atom in o_eff.atoms:
                    if o_atom.type and o_atom.type.startswith("SS_") and any(
                        lock_type in ("LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA", "LOCK_SS_FROM_GY", "LOCK_NO_SS_AT_ALL", "LOCK_SEARCH_DECK")
                        for lock_type in c_locks
                    ):
                        ns += 2.0  # C的自肃封锁了X的核心效果
                        break
                else:
                    continue
                break

        # 资源冲突：C和X竞争同一类资源
        # （简化检测：双方都需要除外/送墓/丢弃同类资源）
        c_resources = set()
        for eff in card.effects:
            for cost in eff.costs:
                if "BANISH" in cost.type:
                    c_resources.add("BANISH")
                if "SEND_TO_GY" in cost.type or "DISCARD" in cost.type:
                    c_resources.add("GY")
                if "TRIBUTE" in cost.type:
                    c_resources.add("TRIBUTE")
        o_resources = set()
        for eff in other.effects:
            for cost in eff.costs:
                if "BANISH" in cost.type:
                    o_resources.add("BANISH")
                if "SEND_TO_GY" in cost.type or "DISCARD" in cost.type:
                    o_resources.add("GY")
                if "TRIBUTE" in cost.type:
                    o_resources.add("TRIBUTE")
        if c_resources & o_resources:
            ns += 1.5  # 资源竞争

    return ns


# ===== 角色质量评估函数（§5.5 P20修复） =====
# 当角色计数溢出时，仍保留最低质量保底，防止独特能力被完全忽略
# 每个角色的"溢出"分支不再返回 0，而是返回 quality_bonus（最低 0.15 × base_bonus）
