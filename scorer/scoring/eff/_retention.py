"""scoring.eff._retention — EFF 分母的留存/祭品类隐性成本。

三个独立成本项,函数签名对外保持稳定(现场调试脚本直接 import):
  _calculate_tribute_cost             通召祭品成本(高星主力怪)
  _calculate_trap_retention_cost      陷阱手卡留存成本(捂在手里等时点)
  _calculate_monster_hand_retention_cost  怪兽手卡留存成本(等召唤要件凑齐)
调参常数在 probability_tables/eff_costs。
"""

from database.card_db import (TYPE_MONSTER, TYPE_TRAP, TYPE_RITUAL,
                              TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_COUNTER)
from model.card import Card, TriggerCondition, TimingWord, ROW_MAIN
from model.card import get_trigger_condition, get_trigger_decl, iter_effect_groups_full, meta_value
from probability_tables import (
    TRIBUTE_COST_LV10_PLUS, TRIBUTE_COST_LV7_9, TRIBUTE_COST_LV5_6, TRIBUTE_SUBSTITUTE_DISCOUNT,
    TRAP_RETENTION_BASE, TRAP_RETENTION_DAMAGE_STEP, TRAP_RETENTION_BATTLE_PHASE,
    TRAP_RETENTION_OPPONENT_TURN, TRAP_RETENTION_COUNTER_MULT,
    MONSTER_RETENTION_RITUAL, MONSTER_RETENTION_SYNCHRO_FUSION, MONSTER_RETENTION_XYZ_PENDULUM,
    MONSTER_RETENTION_LINK, MONSTER_RETENTION_SPECIAL_SUMMON, MONSTER_RETENTION_WHEN_TIMING,
)


def _calculate_tribute_cost(card: Card) -> float:
    """通召祭品成本。

    判据:主力怪兽(非仪式/融合/同调/超量/链接——它们走自身召唤路径,不经通召祭品)、
    Lv5+、且无自跳/手发起手(IGNITION_FROM_HAND / SS_SELF_* → 不依赖祭品通召)。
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
        cost = TRIBUTE_COST_LV10_PLUS
    elif level >= 7:
        cost = TRIBUTE_COST_LV7_9
    else:  # level 5~6(入口已保证 level >= 5)
        cost = TRIBUTE_COST_LV5_6
    # 祭品倍化效果→成本减半(每个携带组各减一次,与历史行为一致)
    for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for atom in atoms:
            if atom.type in ("TRIBUTE_SUBSTITUTE_DOUBLE", "USE_FACILITATION"):
                cost *= TRIBUTE_SUBSTITUTE_DISCOUNT
                break
    return cost


def _calculate_trap_retention_cost(card: Card) -> float:
    """陷阱手卡留存成本:捂在手里等对手回合的时点租金。"""
    if not (card.ctype & TYPE_TRAP):
        return 0.0
    cost = TRAP_RETENTION_BASE
    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc == TriggerCondition.ON_DAMAGE_STEP:
            cost += TRAP_RETENTION_DAMAGE_STEP
        if tc == TriggerCondition.ON_BATTLE_PHASE:
            cost += TRAP_RETENTION_BATTLE_PHASE
        # OPPONENT_TURN 约束
        if get_trigger_decl(full).trigger_constraint is not None and get_trigger_decl(full).trigger_constraint.constraint_type == "OPPONENT_TURN":
            cost += TRAP_RETENTION_OPPONENT_TURN
    # 反击陷阱→留存成本低
    if card.ctype & TYPE_COUNTER:
        cost *= TRAP_RETENTION_COUNTER_MULT
    # "可以从手卡发动"→不留存期
    has_hand_trap = any(
        (meta_value(full, 'FROM_HAND_ACTIVATION', None) or {}).get('can_activate_from_hand')
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN)
    )
    if has_hand_trap:
        cost = 0.0
    return cost


def _calculate_monster_hand_retention_cost(card: Card) -> float:
    """怪兽手卡留存成本(P17):等仪式/同调/超量等召唤要件凑齐期间,手卡位被占的租金。"""
    if not (card.ctype & TYPE_MONSTER):
        return 0.0
    cost = 0.0
    for m, full, _atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        if tc in {
            TriggerCondition.ON_RITUAL_SUMMON,
        }:
            cost += MONSTER_RETENTION_RITUAL
        elif tc in {
            TriggerCondition.ON_SYNCHRO_SUMMON,
            TriggerCondition.ON_FUSION_SUMMON,
        }:
            cost += MONSTER_RETENTION_SYNCHRO_FUSION
        elif tc in {
            TriggerCondition.ON_XYZ_SUMMON,
            TriggerCondition.ON_PENDULUM_SUMMON,
        }:
            cost += MONSTER_RETENTION_XYZ_PENDULUM
        elif tc == TriggerCondition.ON_LINK_SUMMON:
            cost += MONSTER_RETENTION_LINK
        elif tc == TriggerCondition.ON_SPECIAL_SUMMON:
            cost += MONSTER_RETENTION_SPECIAL_SUMMON
        # "时"(WHEN)→可能卡时点→留存期更长(对任意触发条件都追加)
        if meta_value(full, 'TIMING_WORD', TimingWord.IF) == TimingWord.WHEN:
            cost += MONSTER_RETENTION_WHEN_TIMING
    # IGNITION_FROM_HAND(TriggerCondition)/ SS_SELF_FROM_HAND(AtomType)→ 可主动出场,留存成本归零
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.IGNITION_FROM_HAND:
            return 0.0
        for atom in atoms:
            if atom.type == "SS_SELF_FROM_HAND":
                return 0.0
    return cost
