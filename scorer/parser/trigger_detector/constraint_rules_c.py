"""constraint_rules_c — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_constraint, ConstraintRule

@register_constraint("自身位置约束", 12)
def _crule_self_pos(rule, text):
    if re.search(r'这张卡在墓地存在的', text):
        return TriggerConstraint(constraint_type="SELF_IN_GY")
    if re.search(r'这张卡在除外(?:状态|中)', text):
        return TriggerConstraint(constraint_type="SELF_IN_BANISH")
    if re.search(r'(?:这张卡|此卡)在怪兽区域存在', text):
        return TriggerConstraint(constraint_type="SELF_IN_MONSTER_ZONE")
    # P57-FIX-1: 灵摆区位置约束
    if re.search(r'在灵摆(?:卡)?区域存在', text):
        return TriggerConstraint(constraint_type="SELF_IN_PENDULUM_ZONE")
    return None


@register_constraint("战斗相关", 13)
def _crule_battle(rule, text):
    """框架指定: BATTLE_OPPONENT_ATK_RANGE——提取min_atk/max_atk; SELF_MONSTER_IN_BATTLE; EXCLUDES_SELF"""
    # §2.4.2 提取规则8 + §4.3 双惩罚说明: 提取min_atk(攻击力X以上)和max_atk(攻击力X以下)
    # 主模式: "攻击力X以上Y以下" (双端) 或 "攻击力X以上" (仅下限)
    m = re.search(r'攻击力(\d+)以上(?:(\d+)以下)?.{0,10}(?:怪兽|进行战斗)', text)
    if m:
        min_val = int(m.group(1))
        max_val = int(m.group(2)) if m.group(2) else None
        return TriggerConstraint(constraint_type="BATTLE_OPPONENT_ATK_RANGE",
                                  min_value=min_val, max_value=max_val)
    # 单独的攻击力X以下模式（仅上限，无以上限定）
    m2 = re.search(r'攻击力(\d+)以下.{0,10}(?:怪兽|进行战斗)', text)
    if m2:
        return TriggerConstraint(constraint_type="BATTLE_OPPONENT_ATK_RANGE",
                                  min_value=0, max_value=int(m2.group(1)))
    # §2.4.2 提取规则10: "这张卡以外的自己怪兽进行战斗" → 复合约束
    if re.search(r'这张卡以外的自己怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="SELF_MONSTER_AND_EXCLUDES_SELF")
    if re.search(r'自己怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="SELF_MONSTER_IN_BATTLE")
    if re.search(r'这张卡以外的(?:自己)?怪兽', text):
        return TriggerConstraint(constraint_type="EXCLUDES_SELF_AS_PARTICIPANT")
    return None


@register_constraint("通用场上条件", 14)
def _crule_field_cond(rule, text):
    if re.search(r'(?:自己|对方)场上有.{0,20}(?:存在的场合|时|存在[，,。；;]|存在$)', text):
        constraint = TriggerConstraint(constraint_type="FIELD_CONDITION")
        type_count = re.search(r'(融合|同调|超量|链接|仪式)怪兽(\d+)只以上', text)
        if type_count:
            constraint.constraint_type = "FIELD_CONDITION_CARDTYPE_COUNT"
            constraint.min_value = int(type_count.group(2))
            type_map = {'融合': 'FUSION', '同调': 'SYNCHRO', '超量': 'XYZ', '链接': 'LINK', '仪式': 'RITUAL'}
            constraint.scope = ScopeCondition(scope_type="MONSTER_CARD_TYPE_SINGLE",
                                              value=type_map.get(type_count.group(1), ''))
        return constraint
    return None


@register_constraint("场上统计比较条件", 15)  # P57-ARCH-3
def _crule_field_stat_comp(rule, text):
    """检测场上跨卡比较型条件
    例: "场上的攻击力最高的怪兽在对方场上存在的场合"
    """
    from model.card import FieldStatComparison
    patterns = [
        (r'(?:场上|自己场上|对方场上).{0,10}(?:攻击力|ATK).{0,5}(?:最高|最低|最大|最小)', 'ATK'),
        (r'(?:场上|自己场上|对方场上).{0,10}(?:守备力|DEF).{0,5}(?:最高|最低|最大|最小)', 'DEF'),
        (r'(?:场上|自己场上|对方场上).{0,10}(?:等级|阶级).{0,5}(?:最高|最低|最大|最小)', 'LEVEL'),
    ]
    for pat, metric in patterns:
        m = re.search(pat, text)
        if m:
            mode = "HIGHEST" if re.search(r'最高|最大', m.group(0)) else "LOWEST"
            comp_scope = "ALL_MONSTERS"
            if '自己场上' in m.group(0):
                comp_scope = "SELF_MONSTERS"
            elif '对方场上' in m.group(0):
                comp_scope = "OPPONENT_MONSTERS"
            
            target = "ON_OPPONENT_FIELD"
            if '自己场上' in text[text.find(m.group(0)):]:
                target = "ON_SELF_FIELD"
            
            fsc = FieldStatComparison(
                comparison_metric=metric,
                comparison_mode=mode,
                comparison_scope=comp_scope,
                target_condition=target,
                P_condition_met=0.55,
            )
            return TriggerConstraint(
                constraint_type="FIELD_STAT_COMPARISON",
                field_stat_comparison=fsc,
            )
    return None


@register_constraint("手卡0张条件", 15.1)
def _crule_hand_empty(rule, text):
    """手卡条件: 自己手卡是0张的场合才能发动
    P58: (新增) HAND_EMPTY"""
    if re.search(r'自己手卡[是]?0张的场合才能发动', text):
        return TriggerConstraint(constraint_type="HAND_EMPTY")
    return None


@register_constraint("除外数量条件", 15.2)
def _crule_banish_count(rule, text):
    """除外条件: 自己的除外状态的卡有3张以上的场合才能发动
    P58: (新增) BANISH_COUNT"""
    m = re.search(r'自己的除外状态(?:的卡|的卡)?有(\d+)张(?:以上|以下)的场合才能发动', text)
    if m:
        return TriggerConstraint(constraint_type="BANISH_COUNT", min_value=int(m.group(1)))
    return None


@register_constraint("卡组数量条件", 15.3)
def _crule_deck_count(rule, text):
    """卡组条件: 自己卡组的卡在5张以下的场合才能发动
    P58: (新增) DECK_COUNT"""
    m = re.search(r'自己卡组的卡[在]?(\d+)张(?:以下|以上)的场合才能发动', text)
    if m:
        return TriggerConstraint(constraint_type="DECK_COUNT", min_value=int(m.group(1)))
    return None
