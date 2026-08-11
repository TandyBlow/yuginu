"""_role_score_r9 — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)


from ._role_counts import _count_cards_with_role, count_synchro_in_D, count_cards_triggered_by_mill
from ._deck_strategy import classify_deck_strategy
from database.card_db import TYPE_PENDULUM

def _score_r9_r12(card, deck, roles, base):
    # === R9~R16 角色匹配：spec §5.5 精确count-based scoring + P20溢出质量保底 ===
    # R9 Buffer（ATK/DEF提升件）
    if "Buffer" in roles:
        # P41-10: Buffer策略权重修饰（spec策略权重表Buffer列）
        buf_strategy = classify_deck_strategy(deck)
        buf_strategy_multipliers = {
            "COMBO": 0.8, "CONTROL": 1.0, "AGGRO": 1.5, "BURN": 1.2, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 2.0 * buf_strategy_multipliers.get(buf_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Buffer", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus   # 填补ATK提升空白
        elif role_count_in_D <= 2:
            base += base_bonus * 0.5
        elif role_count_in_D <= 5:
            base += base_bonus * 0.15
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R10 Utility（功能性件）
    if "Utility" in roles:
        # P41-10: Utility策略权重修饰（spec策略权重表Utility列）
        util_strategy = classify_deck_strategy(deck)
        util_strategy_multipliers = {
            "COMBO": 0.6, "CONTROL": 1.0, "AGGRO": 0.8, "BURN": 1.0, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 1.5 * util_strategy_multipliers.get(util_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Utility", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus   # 提供独特功能性
        elif role_count_in_D <= 3:
            base += base_bonus * 0.53
        elif role_count_in_D <= 6:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R11 Beatstick（打手型终端）
    bs_component = 0.0
    if "Beatstick" in roles:
        # P41-10: Beatstick策略权重修饰（spec策略权重表Beatstick列）
        bs_strategy = classify_deck_strategy(deck)
        bs_strategy_multipliers = {
            "COMBO": 0.5, "CONTROL": 0.9, "AGGRO": 1.5, "BURN": 0.7, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        bs_mult = bs_strategy_multipliers.get(bs_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Beatstick", exclude_name=card.cname)
        if role_count_in_D == 0:
            bs_component = 2.0 * bs_mult  # 场面打手
        elif role_count_in_D <= 2:
            bs_component = 1.0 * bs_mult
        elif role_count_in_D <= 4:
            bs_component = 0.5 * bs_mult
        else:
            bs_component = 0.10 * 2.0 * bs_mult  # P20修复：溢出时最低10%保底
        base += bs_component

    # R12 GrudgeFloater（遗言型资源补充）
    if "GrudgeFloater" in roles:
        # P41-10: GrudgeFloater策略权重修饰（spec策略权重表GrudgeFloater列）
        gf_strategy = classify_deck_strategy(deck)
        gf_strategy_multipliers = {
            "COMBO": 0.7, "CONTROL": 1.2, "AGGRO": 0.8, "BURN": 0.8, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 2.5 * gf_strategy_multipliers.get(gf_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "GrudgeFloater", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus   # 遗言续航填补卡组韧性
        elif role_count_in_D <= 1:
            base += base_bonus * 0.6  # 遗言角色通常每卡组1~2个足够
        elif role_count_in_D <= 3:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底
    return base, bs_component


def _score_r13_r16(card, deck, roles, base):
    # R13 ScaleProvider（刻度提供者）
    if "ScaleProvider" in roles:
        # P41-10: ScaleProvider策略权重修饰（spec策略权重表ScaleProvider列）
        sp_strategy = classify_deck_strategy(deck)
        sp_strategy_multipliers = {
            "COMBO": 1.3, "CONTROL": 0.8, "AGGRO": 0.6, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus_raw = 3.0 if (card.ctype & TYPE_PENDULUM and (card.cplevel <= 1 or card.cplevel >= 8)) else 2.5
        base_bonus = base_bonus_raw * sp_strategy_multipliers.get(sp_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "ScaleProvider", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 2:
            base += base_bonus * 0.6
        elif role_count_in_D <= 4:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R14 TunerProvider（调整提供者）
    if "TunerProvider" in roles:
        # P41-10: TunerProvider策略权重修饰（spec策略权重表TunerProvider列）
        tp_strategy = classify_deck_strategy(deck)
        tp_strategy_multipliers = {
            "COMBO": 1.5, "CONTROL": 0.8, "AGGRO": 0.7, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        synchro_count = count_synchro_in_D(deck)
        base_bonus_raw = 2.0 + (0.5 if synchro_count >= 5 else 0)
        base_bonus = base_bonus_raw * tp_strategy_multipliers.get(tp_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "TunerProvider", exclude_name=card.cname)
        if role_count_in_D <= 2:
            base += base_bonus
        elif role_count_in_D <= 4:
            base += base_bonus * 0.5
        elif role_count_in_D <= 6:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R15 MillTrigger（堆墓触发件）
    if "MillTrigger" in roles:
        # P41-10: MillTrigger策略权重修饰（spec策略权重表MillTrigger列）
        mt_strategy = classify_deck_strategy(deck)
        mt_strategy_multipliers = {
            "COMBO": 2.0, "CONTROL": 0.8, "AGGRO": 0.6, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 2.0,
        }
        triggered_cards_in_D = count_cards_triggered_by_mill(deck, card)
        base_bonus_raw = 2.5 + (1.0 if triggered_cards_in_D >= 3 else 0)  # 多线触发额外加分
        base_bonus = base_bonus_raw * mt_strategy_multipliers.get(mt_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "MillTrigger", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus  # 核心引擎，价值最高
        elif role_count_in_D <= 1:
            base += base_bonus * 0.6
        elif role_count_in_D <= 3:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # Garnet（废件）
    if "Garnet" in roles:
        base -= 3.0  # 废件是负资产

    # R16 BattlePositionChanger（表示形式干扰件）
    if "BattlePositionChanger" in roles:
        # P41-10: BattlePositionChanger策略权重修饰（spec策略权重表BattlePositionChanger列）
        bpc_strategy = classify_deck_strategy(deck)
        bpc_strategy_multipliers = {
            "COMBO": 0.5, "CONTROL": 1.3, "AGGRO": 1.0, "BURN": 1.0, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus_raw = 1.5  # 表示形式变更是辅助性干扰，不如直接去除
        # TO_DEFENSE_OPPONENT_ALL → 群体表示形式变更有战术价值（全体封锁攻击）
        has_to_defense_all = any(
            a.type in ("CHANGE_BATTLE_POSITION", "BATTLE_POSITION_CHANGE")
            and a.sub_type and "TO_DEFENSE_OPPONENT_ALL" in a.sub_type.upper()
            for e in card.ceffects[ROW_MAIN] for a in e.atoms
        )
        if has_to_defense_all:
            base_bonus_raw = 2.5
        base_bonus = base_bonus_raw * bpc_strategy_multipliers.get(bpc_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "BattlePositionChanger", exclude_name=card.cname)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 2:
            base += base_bonus * 0.5
        elif role_count_in_D <= 4:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底
    return base
