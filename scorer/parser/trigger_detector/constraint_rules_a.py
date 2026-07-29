"""constraint_rules_a — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_constraint, ConstraintRule

@register_constraint("对方魔法发动限定", 1)
def _crule_spell(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方把魔法卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_SPELL_ACTIVATION")
    return None


@register_constraint("对方陷阱发动限定", 2)
def _crule_trap(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方(?:的|把)陷阱卡发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_TRAP_ACTIVATION")
    return None


@register_constraint("对方怪兽效果限定", 3)
def _crule_monster_eff(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方把怪兽效果发动|对方怪兽的效果发动', text):
        return TriggerConstraint(constraint_type="OPPONENT_MONSTER_EFFECT_ACTIVATION")
    return None


@register_constraint("对方恰好特召1只", 4)
def _crule_ss_exact_one(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'对方只把怪兽1只|只把怪兽1只特殊召唤', text):
        return TriggerConstraint(constraint_type="OPPONENT_SS_EXACTLY_ONE")
    return None


@register_constraint("对方怪兽是特殊召唤的", 4.5)
def _crule_opponent_monster_ss(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'和特殊召唤的怪兽进行战斗', text):
        return TriggerConstraint(constraint_type="OPPONENT_MONSTER_IS_SPECIAL_SUMMONED")
    return None


@register_constraint("召唤方式过滤", 5)
def _crule_summon_type(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'(?:同调召唤成功|融合召唤成功|超量召唤成功|链接召唤成功|仪式召唤成功)', text):
        return TriggerConstraint(constraint_type="SUMMON_TYPE_FILTER")
    return None


@register_constraint("LP条件", 6)
def _crule_lp(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'自己基本分比对方(?:少|多)', text):
        return TriggerConstraint(constraint_type="SELF_LP_LOWER")
    return None


@register_constraint("场上存在特定卡名", 7)
def _crule_specific_card(rule, text):
    """框架指定: 场上有表侧表示的「XX」存在的场合——提取精确卡名到scope"""
    m = re.search(r'场上.{0,5}有表侧表示的「([^」]+)」存在的场合', text)
    if m:
        return TriggerConstraint(constraint_type="FIELD_HAS_SPECIFIC_CARD",
            scope=ScopeCondition(scope_type="EXACT_NAME", value=m.group(1)))
    m = re.search(r'(?:自己|对方)场上有「([^」]+)」存在的场合', text)
    if m:
        return TriggerConstraint(constraint_type="FIELD_HAS_SPECIFIC_CARD",
            scope=ScopeCondition(scope_type="EXACT_NAME", value=m.group(1)))
    return None


@register_constraint("墓地字段+卡片类型", 8)
def _crule_gy_arch(rule, text):
    """框架指定: 自己墓地有「XX」仪式魔法卡存在的场合
    提取字段名+卡片类型到scope"""
    m = re.search(r'自己墓地有「([^」]+)」(.{0,20})存在的场合', text)
    if m:
        field_name = m.group(1)
        card_desc = m.group(2).strip()
        scope = ScopeCondition(scope_type="ARCHETYPE", value=field_name)
        return TriggerConstraint(constraint_type="GY_HAS_ARCHETYPE_CARDTYPE", scope=scope)
    return None
