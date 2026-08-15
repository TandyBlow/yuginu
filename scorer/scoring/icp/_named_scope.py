"""_named_scope — 效果 scope 指名卡可用性门 + 指名卡卡位成本（2026-08-14 重做）"""

from typing import List, Set

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups_full, meta_value,
)


def effect_named_card_available(atoms, card: Card, deck: List[Card]) -> float:
    """P56-FIX-4 重做（2026-08-14）：效果 scope 指名卡可用性门。

    效果原子 scope 中 EXACT_NAME 指名的卡，若卡组 0 张 → 该效果价值归 0（动作=0）；
    ≥1 张 → 可用（×1）。空卡组上下文不归零（视为独立评分）。自名引用跳过。

    cost scope 的指名卡不在此门处理——走 EFF 的 _has_unpayable_cost 收益闸门
    （recompute_deckbuilding_availability_from_deck 把缺席卡置 deckbuilding_availability=0），
    避免 cost 半边被 ICP 与 EFF 双重扣分。
    """
    if not deck:
        return 1.0
    for atom in atoms:
        for scopes in atom.scopes_groups:
            for scope in scopes:
                if scope.scope_type == "EXACT_NAME" and scope.value != card.cname:
                    if sum(1 for c in deck if c.cname == scope.value) == 0:
                        return 0.0
    return 1.0


def named_card_slot_cost(card: Card, deck: List[Card]) -> float:
    """P56-FIX-4 保留项：指名卡卡位机会成本（每个指名卡 0.5，封顶 3.0），进 EFF 分母。

    统计效果 scope + cost scope 里 EXACT_NAME 指名的不同卡名数。NAME_REFERENCE 不在此计——
    走 ISD 的 named_card_requirement_isd_penalty。
    """
    if not deck:
        return 0.0
    named: Set[str] = set()
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for atom in atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME" and scope.value != card.cname:
                        named.add(scope.value)
        for cost in meta_value(full, 'COSTS', []):
            if cost.scope and cost.scope.scope_type == "EXACT_NAME" and cost.scope.value != card.cname:
                named.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME" and sc.value != card.cname:
                    named.add(sc.value)
    return min(0.5 * len(named), 3.0)
