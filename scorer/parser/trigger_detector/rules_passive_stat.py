"""rules_passive_stat — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule
from ._activation_gate import has_activation_gate

@register_rule("PASSIVE_META_GRANT", 2)  # P54-FIX-7
def _rule_passive_meta_grant(rule, text, card):
    """检测赋予他者属性的PASSIVE效果
    "自己场上的[scope]怪兽发动的效果变成[属性]"
    "自己墓地的[scope]怪兽发动的效果变成[属性]"
    """
    if re.search(r'(?:自己场上|自己墓地)的.{0,30}怪兽发动的效果变成', text):
        return TC.PASSIVE_META_GRANT
    # P??-FIX: Card 95937545 — Broader meta-grant detection
    # Match: "怪兽...效果变成...效果/发动" (passive effect property modification)
    # Example: "原本卡名包含「魅惑的女王」的自己怪兽持有的自身把怪兽装备的效果变成对方回合也能发动的效果"
    if re.search(r'怪兽[^。，\n]{0,40}(?:的|发动的|持有的)[^。，\n]{0,40}效果变成[^。，\n]{0,30}(?:效果|发动)', text):
        if not has_activation_gate(text) and '可以发动' not in text:
            return TC.PASSIVE_META_GRANT
    return None


@register_rule("PASSIVE隐式出场条件", 2)  # P53-FIX-2
def _rule_passive_implicit(rule, text, card):
    """「这个方法特殊召唤的这张卡的ATK·DEF变成10000」→PASSIVE"""
    if re.search(r'这个方法特殊召唤的这张卡的(?:攻击力|守备力|攻击力·守备力)变[成位]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    # P??-FIX: 「特殊召唤的这张卡的等级变成N星/原本攻击力变成N」→PASSIVE
    # 如帝王海蛇③：特殊召唤的这张卡的等级变成4星，原本攻击力变成0
    if re.search(r'特殊召唤的这张卡的(?:等级|攻击力|守备力|攻击力·守备力|原本攻击力|原本守备力)[^，。\n]{0,20}变[成位]\d+', text):
        if not re.search(r'(?:发动|才能)', text):
            return TC.PASSIVE
    return None


@register_rule("CONDITIONAL_NORMAL_SUMMON_MODIFICATION", 2)  # P51-ARCH-1
def _rule_conditional_ns_mod(rule, text, card):
    """「自己场上有XX卡N张以上存在的场合，可以不用解放作召唤」"""
    # P??-FIX: 支持「不存在的场合」和「または/或者」连接复合条件模式
    # 卡75892194「古代的机械龙」①: "自己场上的怪兽不存在的场合或者只有机械族·地属性怪兽的场合，这张卡可以不用解放作召唤"
    # 原正则要求「存在的场合」紧接逗号，但复合条件用「或者」连接后逗号在末尾，导致UNKNOWN
    if re.search(r'(?:的场合|时)[^，]*?，(?:这张卡|这个卡)可以不用解放作(?:通常)?召唤', text):
        return TC.CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    return None


@register_rule("PASSIVE追加通召", 2)  # P??-FIX: 三形金字塔的猎人 95923441
def _rule_passive_additional_normal_summon(rule, text, card):
    """检测条件性追加通召效果
    「场地魔法卡表侧表示存在的场合，自己在通常召唤外加上只有1次，自己主要阶段可以把1只岩石族怪兽召唤」
    该效果是持续性的规则修改（追加一次通召权），不进入连锁。
    匹配模式：条件句 + 在通常召唤外 + 可以...召唤
    """
    if re.search(r'在通常召唤外', text) and re.search(r'可以.{0,30}召唤', text):
        return TC.PASSIVE
    return None
