"""_deck_cost_earn — 从卡组送墓/除外类cost的±1卡差规则。

用户模型（2026-08-17）：从卡组送墓/除外作为cost时，值多少取决于卡组里
能被作为cost的卡中是否有带"在墓地/除外发动"效果的卡——有则+1，没有则-1。
手卡/场上来源的cost不套此规则（维持现状负值）。
"""

from typing import List, Optional

from model.card import (
    Card, ROW_MAIN, iter_effect_groups_full, get_trigger_condition,
)

# 套±1规则的cost类型（送墓/除外到墓地·除外区，且来源为卡组）
_DECK_EARN_COST_TYPES = frozenset({
    "COST_SEND_TO_GY", "COST_SEND_TO_GY_FROM_DECK",
    "COST_BANISH", "COST_BANISH_FROM_DECK_NAMED",
})

# 触发条件族：卡被送去墓地/除外后能发动的效果（遗言浮游 + 墓地/除外区发动）
_GY_BANISH_TRIGGERS = frozenset({
    "CONDITIONAL_IGNITION_FROM_GY", "CONDITIONAL_IGNITION_FROM_HAND_GY",
    "CONDITIONAL_IGNITION_FROM_BANISH",
    "ON_SENT_TO_GY", "FLOAT_SENT_TO_GY", "ON_SENT_TO_GY_BY_OPPONENT", "ON_SENT_TO_GY_BY_OWN",
    "ON_DESTROYED", "ON_BATTLE_DESTROYED", "ON_EFFECT_DESTROYED",
    "ON_DESTROYED_BY_OPPONENT", "ON_DESTROYED_BY_OPPONENT_EFFECT",
    "ON_DESTROYED_BY_OPPONENT_BATTLE", "ON_DESTROYED_BY_OWN",
    "ON_BANISHED", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_GY",
    "ON_BANISHED_FROM_HAND_GY", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_DECK",
    "ON_TRIBUTED",
})

# 场上状态类scope（卡组来源的卡没有场上状态，匹配时跳过）
_NON_IDENTITY_SCOPES = frozenset({"BATTLE_POSITION", "CONTROL"})


def is_deck_sourced_cost(cost) -> bool:
    """是否从卡组送墓/除外类cost（±1规则适用）。"""
    return cost.type in _DECK_EARN_COST_TYPES and getattr(cost, "source_location", "") == "DECK"


def _card_matches_type(other, sv: str) -> bool:
    t = other.card_type_name
    if sv == "MONSTER":
        return t == "MONSTER"
    if sv in ("CONTINUOUS_SPELL", "CONTINUOUS_ST", "SPELL"):
        return t == "SPELL"
    if sv in ("CONTINUOUS_TRAP", "TRAP"):
        return t == "TRAP"
    return True


def _cost_deck_candidates(cost, card: Card, deck: List[Card]) -> List[Card]:
    """卡组中能作为该cost的候选卡（identity约束AND语义；排除卡自身同名）。"""
    if not deck:
        return []
    cands = []
    for other in deck:
        if other.cname == card.cname:
            continue  # "以外的"自排除：不能把卡自身同名卡作为cost目标
        ok = True
        scopes = []
        if cost.scope is not None:
            scopes.append(cost.scope)
        scopes.extend(cost.scope_constraints)
        for sc in scopes:
            st = getattr(sc, "scope_type", "")
            if st in _NON_IDENTITY_SCOPES:
                continue
            sv = getattr(sc, "value", "")
            if st == "CARD_TYPE" and not _card_matches_type(other, sv):
                ok = False
                break
            elif st == "ARCHETYPE" and sv not in other.carchetypes:
                ok = False
                break
            elif st == "EXACT_NAME" and other.cname != sv:
                ok = False
                break
            elif st == "RACE" and sv not in other.crace:
                ok = False
                break
            elif st == "ATTRIBUTE" and sv not in other.cattr:
                ok = False
                break
            elif st == "LEVEL_EXACT" and sv != str(getattr(other, "clevel", 0) or 0):
                ok = False
                break
        if ok:
            cands.append(other)
    return cands


def card_has_gy_banish_effect(candidate: Card) -> bool:
    """判某卡是否有在墓地/除外发动的效果（触发条件族判据）。"""
    for _, full, _ in iter_effect_groups_full(candidate, ROW_MAIN):
        if get_trigger_condition(full).name in _GY_BANISH_TRIGGERS:
            return True
    return False


def cost_deck_earn_value(cost, card: Card, deck: Optional[List[Card]]) -> Optional[float]:
    """从卡组送墓/除外类cost的±1卡差。

    返回 None：规则不适用（非从卡组送墓/除外，或卡组上下文缺失）→ 走原惩罚逻辑。
    返回 0.0：卡组无候选卡 → 付不起，由 availability 闸门判死卡。
    返回 +1.0/-1.0：任一候选卡有墓地/除外效果 → +1，否则 -1。
    """
    if not is_deck_sourced_cost(cost):
        return None
    if not deck:
        return None
    cands = _cost_deck_candidates(cost, card, deck)
    if not cands:
        return 0.0
    if any(card_has_gy_banish_effect(c) for c in cands):
        return 1.0
    return -1.0
