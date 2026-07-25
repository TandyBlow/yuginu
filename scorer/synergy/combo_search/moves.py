"""synergy/combo_search/moves.py — 合法移动生成（公开API + BFS内部）。"""
from typing import Dict, List, Tuple

from model.card import (Card, CardType, MonsterType, Effect, TriggerCondition,
                        FrequencyRestriction)

from .atoms import _scope_matches_card, has_atom_type
from .classify import resolve_search_scope
from .cost import _apply_cost_to_state, can_pay_cost
from .state import GameState, _clone_state


def generate_legal_moves(state: GameState, card_db=None) -> List[Tuple[str, str]]:
    """
    为给定状态生成合法的下一步操作。
    返回 (操作描述, 目标卡号) 的列表。
    （公开API，匹配spec §3.2 签名）
    """
    moves: List[Tuple[str, str]] = []

    for card_name in state.hand:
        # 从card_db获取解析后的卡片
        card = None
        if card_db is not None and hasattr(card_db, 'get_card_by_name'):
            card = card_db.get_card_by_name(card_name)
        if card is None:
            continue

        # 1. 通常召唤（如果未使用通召权）
        if not state.normal_summon_used and card.card_type == CardType.MONSTER:
            if card.monster_type in (MonsterType.NORMAL, MonsterType.EFFECT):
                level = card.level or 0
                if level <= 4:
                    moves.append((f"通常召唤 {card_name}", str(card.id)))
                elif level <= 6 and len(state.field) >= 1:
                    moves.append((f"上级召唤 {card_name}（解放1只）", str(card.id)))
                elif level >= 7 and len(state.field) >= 2:
                    moves.append((f"上级召唤 {card_name}（解放2只）", str(card.id)))

        # 2. 手卡发动效果
        for effect in card.effects:
            # 2a. 从手卡自身特召（SS_SELF_FROM_HAND）
            if has_atom_type(effect, "SS_SELF_FROM_HAND"):
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 从手卡自身特召", str(card.id)))

            # 2b. 手卡检索（SEARCH）
            if has_atom_type(effect, "SEARCH") and effect.trigger_condition in (
                TriggerCondition.IGNITION_FROM_HAND,
                TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                TriggerCondition.ON_ANY,
            ):
                if can_pay_cost(state, effect.costs):
                    target_cards = resolve_search_scope(effect, card_db)
                    # 限制候选项最多5个
                    for i, target in enumerate(target_cards[:5]):
                        target_id = getattr(target, 'id', '0')
                        target_name = getattr(target, 'name', f'target_{i}')
                        moves.append((f"{card_name} 检索 {target_name}", str(target_id)))

        # 3. 启动连锁中的效果（场上怪兽的起动效果）
        for effect in card.effects:
            if effect.trigger_condition == TriggerCondition.IGNITION and card_name in state.field:
                if can_pay_cost(state, effect.costs):
                    moves.append((f"{card_name} 发动起动效果", str(card.id)))

    return moves


def _bfs_generate_moves(state: GameState, card_map: Dict[str, Card]) -> List[Tuple[str, 'GameState']]:
    """生成合法移动（BFS内部用，返回状态转换）"""
    moves = []

    for name in state.hand:
        card = card_map.get(name)
        if not card:
            continue

        # 通常召唤（额外怪兽 FUSION/SYNCHRO/XYZ/LINK 不可通召）
        if not state.normal_summon_used and card.card_type == CardType.MONSTER \
                and card.monster_type in (MonsterType.NORMAL, MonsterType.EFFECT):
            level = card.level or 0
            if level <= 4:
                new_state = _clone_state(state)
                new_state.hand.remove(name)
                new_state.field.append(name)
                new_state.normal_summon_used = True
                moves.append((f"通常召唤 {name}", new_state))

        # 手卡发动效果（自身特召 / 卡组特召）
        for eff_idx, eff in enumerate(card.effects):
            if eff.trigger_condition not in (TriggerCondition.IGNITION_FROM_HAND, TriggerCondition.ON_ANY):
                continue
            eff_key = (name, eff_idx)
            is_opt = eff.frequency_restriction != FrequencyRestriction.NO_RESTRICTION
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, eff.costs):
                continue

            used_ss_self_hand = False
            for atom in eff.atoms:
                # SS_SELF_FROM_HAND：自身从手卡特召
                if atom.type == "SS_SELF_FROM_HAND":
                    ns = _apply_cost_to_state(state, eff.costs)
                    ns.hand.remove(name)
                    ns.field.append(name)
                    if is_opt:
                        ns.effects_used.add(eff_key)
                    moves.append((f"{name} 自身特召", ns))
                    used_ss_self_hand = True

                # SS_FROM_DECK：从卡组特召（scope 过滤目标）
                if atom.type == "SS_FROM_DECK":
                    ns = _apply_cost_to_state(state, eff.costs)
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
        for eff_idx, eff in enumerate(card.effects):
            if eff.trigger_condition != TriggerCondition.IGNITION:
                continue
            eff_key = (name, eff_idx)
            is_opt = eff.frequency_restriction != FrequencyRestriction.NO_RESTRICTION
            if is_opt and eff_key in state.effects_used:
                continue
            if not can_pay_cost(state, eff.costs):
                continue

            for atom in eff.atoms:
                # SS_FROM_GY：从墓地苏生（scope 过滤目标）
                if atom.type == "SS_FROM_GY":
                    for gy_name in list(state.gy):
                        target_card = card_map.get(gy_name)
                        if target_card and _scope_matches_card(atom, target_card):
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.gy.remove(gy_name)
                            ns.field.append(gy_name)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从墓地苏生 {gy_name}", ns))
                            break  # 每效果取一个可苏生目标

                # SS_SELF_FROM_GY：自身从墓地苏生回场
                if atom.type == "SS_SELF_FROM_GY" and name in state.gy:
                    ns = _apply_cost_to_state(state, eff.costs)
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
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.deck.pop(j)
                            ns.field.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 从卡组特召 {dn}", ns))
                            break

                # SS_SELF_FROM_HAND_GY：自身从手卡或墓地特召
                if atom.type == "SS_SELF_FROM_HAND_GY":
                    if name in state.gy:
                        ns = _apply_cost_to_state(state, eff.costs)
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
                            ns = _apply_cost_to_state(state, eff.costs)
                            ns.deck.pop(j)
                            ns.hand.append(dn)
                            if is_opt:
                                ns.effects_used.add(eff_key)
                            moves.append((f"{name} 检索 {dn}", ns))
                            break

    return moves
