"""_isd_nm_rules — 魔法·陷阱 ISD 规则表（spec §4.1.3/§4.1.4）

三个表：
    TRAP_EFFECT_ADJUSTMENTS  陷阱按效果触发条件的情境微调（逐效果累加）
    TRAP_CONSTRAINT_ADJ      TriggerConstraint 类型 → 调整值（未列类型默认 -0.3）
    SPELL_BASE_RULES         魔法卡子类型 → 基础 ISD（含仪式魔法的卡组检索加成）

执行顺序（_isd_non_monster 调度）：
    trap:   base=7.0 → 逐效果情境调整 → 自肃/反击/永续修正 → clamp(3,10)
            （手卡发动路径：base=10 且情境调整清零，跳过 clamp）
    spell:  SPELL_BASE_RULES 查表（仪式魔法含 D 中检索加成，上限 +3.0）
    共通:   隐式区域条件乘法 → 灵摆区相关折扣 → clamp(1,10)
顺序即行为，调整前必须 `python score_regression.py dims` 确认零差异。
"""

from typing import List
from model.card import get_trigger_condition, get_trigger_decl, Card, TriggerCondition, has_declaration, ROW_MAIN, iter_effect_groups, iter_effect_groups_full, meta_value
from database.card_db import TYPE_COUNTER, TYPE_CONTINUOUS, TYPE_RITUAL, TYPE_FIELD, TYPE_QUICKPLAY

_NEGATE_ATOMS = ('NEGATE_SUMMON', 'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_EFFECT_UNTIL_END',
                 'NEGATE_EFFECT', 'NEGATE_ACTIVATION')
_BATTLE_TCS = (TriggerCondition.ON_ATTACK_DECLARED,
               TriggerCondition.ON_BATTLE_DAMAGE,
               TriggerCondition.ON_BATTLE_DESTROYED_OPPONENT_MONSTER)
_DAMAGE_TCS = (TriggerCondition.ON_DAMAGE_STEP, TriggerCondition.ON_DAMAGE_STEP_START,
               TriggerCondition.ON_DAMAGE_STEP_CALC, TriggerCondition.ON_DAMAGE_STEP_AFTER,
               TriggerCondition.ON_DAMAGE_STEP_END)
_COND_IGNITION_TCS = (TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                      TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
                      TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
                      TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
                      TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
                      TriggerCondition.ON_ACTIVATION_CONDITIONAL)

#: (名称, 调整值, 判定 fn(atoms, tc) -> bool)——逐效果累加
TRAP_EFFECT_ADJUSTMENTS = [
    ("broad_negate",      1.5, lambda atoms, tc: any(a.type in _NEGATE_ATOMS for a in atoms)),
    ("on_any",            1.0, lambda atoms, tc: tc == TriggerCondition.ON_ANY),
    ("battle_window",    -0.5, lambda atoms, tc: tc in _BATTLE_TCS),
    ("damage_step",      -1.0, lambda atoms, tc: tc in _DAMAGE_TCS),
    ("compound_trigger", -1.5, lambda atoms, tc: tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER),
    ("extra_field_cond", -1.0, lambda atoms, tc: tc in _COND_IGNITION_TCS),
]

#: TriggerConstraint.constraint_type → 调整值；未列出类型按 -0.3
TRAP_CONSTRAINT_ADJ = {"OPPONENT_TURN": -0.5, "OWN_TURN": -0.3}
_CONSTRAINT_DEFAULT = -0.3


def trap_effect_adjustment(card: Card) -> tuple:
    """逐效果累加情境调整。返回 (trap_adj, hand_activation)。
    hand_activation=True 时 base 已应为 10 且情境调整不参与 clamp。"""
    trap_adj = 0.0
    hand_activation = False
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc = get_trigger_condition(full)
        for _name, delta, pred in TRAP_EFFECT_ADJUSTMENTS:
            if pred(atoms, tc):
                trap_adj += delta
        if get_trigger_decl(full).trigger_constraint is not None:
            ct = get_trigger_decl(full).trigger_constraint.constraint_type
            trap_adj += TRAP_CONSTRAINT_ADJ.get(ct, _CONSTRAINT_DEFAULT)
        if meta_value(full, 'ISD_MODIFIER', '') == "can_activate_from_hand":
            hand_activation = True
            trap_adj = 0.0
    return trap_adj, hand_activation


def trap_class_adjustment(card: Card) -> float:
    """卡类修正：自肃 -1.0（排除 OPPONENT_ONLY）、反击 +1.0、永续 +0.5。"""
    adj = 0.0
    has_self_lock = any(
        lock.scope != 'OPPONENT_ONLY'
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
        for lock in [a.declaration_payload for a in full if a.type == 'SELF_LOCK']
    )
    if has_self_lock:
        adj -= 1.0
    if card.ctype & TYPE_COUNTER:
        adj += 1.0
    if card.ctype & TYPE_CONTINUOUS:
        adj += 0.5
    return adj


def ritual_spell_search_bonus(card: Card, deck: List[Card]) -> float:
    """仪式魔法：D 中能检索仪式魔法/仪式怪兽 → +1.0 each，上限 +3.0。"""
    bonus = 0.0
    for other in deck:
        if other.cname == card.cname:
            continue
        for m, atoms in iter_effect_groups(other, ROW_MAIN):
            for a in atoms:
                if a.type and 'SEARCH' in a.type:
                    for sg in (a.scopes_groups or []):
                        for s in sg:
                            if getattr(s, 'scope_type', '') == 'CARD_TYPE' and \
                               getattr(s, 'value', '') in ('RITUAL', 'RITUAL_SPELL'):
                                bonus += 1.0
                                break
                    else:
                        continue
                    break
    for other in deck:
        if other.cname != card.cname and has_declaration(other, 'RITUAL_SEARCH_SUPPORT'):
            bonus += 1.0
    return min(bonus, 3.0)


def spell_base(card: Card, deck: List[Card]) -> float:
    """§4.1.3 魔法卡子类型基础 ISD。"""
    if card.ctype & TYPE_RITUAL:
        return 6.0 + ritual_spell_search_bonus(card, deck)
    if card.ctype & TYPE_FIELD:
        return 9.5
    if card.ctype & TYPE_QUICKPLAY:
        return 9.0
    return 10.0
