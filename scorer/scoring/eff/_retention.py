from model.card import get_trigger_condition, get_trigger_decl, iter_effect_groups_full, meta_value

"""_retention — 由 scoring/eff.py 拆出"""

from database.card_db import TYPE_MONSTER, TYPE_TRAP, TYPE_RITUAL, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK
import re
from typing import Optional


from model.card import Card, TriggerCondition, TimingWord, ROW_MAIN
from database.card_db import TYPE_COUNTER
from utils import clamp, converge_factor_for_threshold
from probability_tables import STAT_EXPECT

def _calculate_tribute_cost(card: Card) -> float:
    """计算通常召唤所需的祭品成本

    判据（现场推导，不依赖Card字段）：
      - 怪兽
      - 非仪式/融合/同调/超量/链接（额外卡组与仪式走自身召唤路径，不通召祭品）
      - Lv5+（需 1~3 只祭品）
      - 无自跳效果（IGNITION_FROM_HAND / SS_SELF_* → 可自身特召出场，不依赖祭品通召）
    """
    if not (card.ctype & TYPE_MONSTER):
        return 0.0
    if card.ctype & (TYPE_RITUAL | TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        return 0.0
    level = card.clevel or 0
    if level < 5:
        return 0.0
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND:
            return 0.0
        for atom in atoms:
            if atom.type and atom.type.startswith("SS_SELF"):
                return 0.0
    if level >= 10:
        cost = 3.0
    elif level >= 7:
        cost = 2.0
    elif level >= 5:
        cost = 1.0
    else:
        cost = 0.0
    if level >= 10:
        cost = 3.0
    elif level >= 7:
        cost = 2.0
    elif level >= 5:
        cost = 1.0
    else:
        cost = 0.0
    # 若有祭品倍化效果 → 成本减半
    for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for atom in atoms:
            if atom.type in ("TRIBUTE_SUBSTITUTE_DOUBLE", "USE_FACILITATION"):
                cost *= 0.5
                break
    return cost


# ============================================================
# P17: trap_retention_cost / monster_hand_retention_cost
# ============================================================


def _calculate_trap_retention_cost(card: Card) -> float:
    """计算陷阱卡手卡留存成本

    spec §7 lines 13326-13350
    """
    if not (card.ctype & TYPE_TRAP):
        return 0.0
    cost = 0.3  # 基础留存成本
    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc == TriggerCondition.ON_DAMAGE_STEP:
            cost += 0.2
        if tc == TriggerCondition.ON_BATTLE_PHASE:
            cost += 0.1
        # OPPONENT_TURN 约束
        if get_trigger_decl(full).trigger_constraint is not None and get_trigger_decl(full).trigger_constraint.constraint_type == "OPPONENT_TURN":
            cost += 0.1
    # 反击陷阱→留存成本低
    if card.ctype & TYPE_COUNTER:
        cost *= 0.3
    # "可以从手卡发动"→不留存期
    has_hand_trap = any(
        (meta_value(full, 'FROM_HAND_ACTIVATION', None) or {}).get('can_activate_from_hand')
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_hand_trap:
        cost = 0.0
    return cost


def _calculate_monster_hand_retention_cost(card: Card) -> float:
    """计算怪兽手卡留存成本（P17修复）

    spec §7 lines 13354-13380
    """
    if not (card.ctype & TYPE_MONSTER):
        return 0.0
    cost = 0.0
    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc in {
            TriggerCondition.ON_RITUAL_SUMMON,
        }:
            cost += 0.50
        elif tc in {
            TriggerCondition.ON_SYNCHRO_SUMMON,
            TriggerCondition.ON_FUSION_SUMMON,
        }:
            cost += 0.35
        elif tc in {
            TriggerCondition.ON_XYZ_SUMMON,
            TriggerCondition.ON_PENDULUM_SUMMON,
        }:
            cost += 0.25
        elif tc == TriggerCondition.ON_LINK_SUMMON:
            cost += 0.15
        elif tc == TriggerCondition.ON_SPECIAL_SUMMON:
            cost += 0.10
        # "时"（WHEN）→可能卡时点→留存期更长
        if meta_value(full, 'TIMING_WORD', TimingWord.IF) == TimingWord.WHEN:
            cost += 0.10
    # IGNITION_FROM_HAND（TriggerCondition）/ SS_SELF_FROM_HAND（AtomType）→ 可主动出场，留存成本归零
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND:
            return 0.0
        for atom in atoms:
            if atom.type == "SS_SELF_FROM_HAND":
                return 0.0
    return cost


# ============================================================
# 主函数：EFF计算
# ============================================================
