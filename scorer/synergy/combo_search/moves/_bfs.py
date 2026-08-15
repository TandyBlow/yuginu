from model.card import get_trigger_condition

"""_bfs — 由 moves.py 拆出"""


from database.card_db import TYPE_MONSTER
from typing import Dict, List, Tuple

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL
from ..atoms import _scope_matches_card
from ..cost import _apply_cost_to_state, can_pay_cost
from ..state import GameState, _clone_state

def _bfs_generate_moves(state: GameState, card_map: Dict[str, Card]) -> List[Tuple[str, 'GameState']]:
    """生成合法移动（BFS内部用，返回状态转换）"""
    moves = []

    for name in state.hand:
        card = card_map.get(name)
        if not card:
            continue

        # 通常召唤（额外怪兽 FUSION/SYNCHRO/XYZ/LINK 及仪式不可通召；灵摆效果怪可通召）
        if not state.normal_summon_used and card.ctype & TYPE_MONSTER \
                and card.ctype & (TYPE_NORMAL | TYPE_EFFECT) \
                and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL)):
            level = card.clevel or 0
            if level <= 4:
                new_state = _clone_state(state)
                new_state.hand.remove(name)
                new_state.field.append(name)
                new_state.normal_summon_used = True
                moves.append((f"通常召唤 {name}", new_state))

        # 手卡发动效果（自身特召 / 卡组特召）
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) not in (TriggerCondition.IGNITION_FROM_HAND, TriggerCondition.ON_ANY):
                continue
            eff_key = (name, m.id)
            costs = meta_value(full, 'COSTS', [])
            is_opt = any(a.type == "FREQUENCY_RESTRICTION" for a in atoms)
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, costs):
                continue

            used_ss_self_hand = False
            for atom in atoms:
                # SS_SELF_FROM_HAND：自身从手卡特召
                if atom.type == "SS_SELF_FROM_HAND":
                    ns = _apply_cost_to_state(state, costs)
                    ns.hand.remove(name)
                    ns.field.append(name)
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 自身特召", ns))
                    used_ss_self_hand = True

                # SS_FROM_DECK：从卡组特召（scope 过滤目标）
                if atom.type == "SS_FROM_DECK":
                    ns = _apply_cost_to_state(state, costs)
                    ns.hand.remove(name)
                    ns.field.append(name)
                    # 从 deck 找第一张 scope 匹配的卡特召
                    for j, dn in enumerate(ns.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns.deck.pop(j)
                            ns.field.append(dn)
                            break
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 从卡组特召", ns))

    # === 场上怪兽的 IGNITION 起动效果 ===
    for name in list(state.field):
        card = card_map.get(name)
        if not card:
            continue
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) != TriggerCondition.IGNITION:
                continue
            eff_key = (name, m.id)
            costs = meta_value(full, 'COSTS', [])
            is_opt = any(a.type == "FREQUENCY_RESTRICTION" for a in atoms)
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, costs):
                continue

            for atom in atoms:
                # SS_FROM_GY：从墓地苏生（scope 过滤目标）
                if atom.type == "SS_FROM_GY":
                    for gy_name in list(state.gy):
                        target_card = card_map.get(gy_name)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, costs)
                            ns.gy.remove(gy_name)
                            ns.field.append(gy_name)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从墓地苏生 {gy_name}", ns))
                            break  # 每效果取一个可苏生目标

                # SS_SELF_FROM_GY：自身从墓地苏生回场
                if atom.type == "SS_SELF_FROM_GY" and name in state.gy:
                    ns = _apply_cost_to_state(state, costs)
                    ns.gy.remove(name)
                    ns.field.append(name)
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 从墓地自跳", ns))

                # SS_FROM_DECK：从卡组特召（scope 过滤）
                if atom.type == "SS_FROM_DECK":
                    for j, dn in enumerate(state.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, costs)
                            ns.deck.pop(j)
                            ns.field.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从卡组特召 {dn}", ns))
                            break

                # SS_SELF_FROM_HAND_GY：自身从手卡或墓地特召
                if atom.type == "SS_SELF_FROM_HAND_GY":
                    if name in state.gy:
                        ns = _apply_cost_to_state(state, costs)
                        ns.gy.remove(name)
                        ns.field.append(name)
                        if is_opt:
                            ns.effects_used.add(eff_key)
                        moves.append((f"{name} 从墓地自跳", ns))

                # SEARCH：检索加手卡（scope 过滤目标）
                if atom.type and atom.type.startswith("SEARCH"):
                    for j, dn in enumerate(state.deck):
                        target_card = card_map.get(dn)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, costs)
                            ns.deck.pop(j)
                            ns.hand.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 检索 {dn}", ns))
                            break

    return moves
