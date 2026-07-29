"""constraint_rules_b — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_constraint, ConstraintRule

@register_constraint("被本家效果破坏", 9)
def _crule_arch_destroy(rule, text):
    """框架指定: 被名字带有「XX」的卡的效果破坏——提取字段名"""
    m = re.search(r'被名字带有「([^」]+)」的卡的效果破坏', text)
    if m:
        return TriggerConstraint(constraint_type="DESTROYED_BY_ARCHETYPE_EFFECT",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))
    m = re.search(r'被「([^」]+)」卡的效果破坏', text)
    if m:
        return TriggerConstraint(constraint_type="DESTROYED_BY_ARCHETYPE_EFFECT",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=m.group(1)))
    return None

# 已知种族名称列表（按长度降序排列，较长种族优先匹配）


_KNOWN_RACES_BY_LEN = sorted([
    '魔法师族', '兽战士族', '爬虫类族', '念动力族', '幻神兽族',
    '创造神族', '幻想魔族', '电子界族', '海龙族', '鸟兽族',
    '恐龙族', '岩石族', '战士族', '机械族', '天使族', '恶魔族',
    '不死族', '昆虫族', '植物族', '龙族', '水族', '炎族', '雷族',
    '兽族', '鱼族', '幻龙族',
], key=len, reverse=True)


@register_constraint("触发源scope过滤", 10)
def _crule_source_scope(rule, text):
    """框架指定: TRIGGER_SOURCE_SCOPE——提取触发源怪兽的能力/种族/属性到scope"""
    # ABILITY类型
    ability_map = {'灵魂': 'SPIRIT', '调整': 'TUNER', '二重': 'GEMINI', '反转': 'FLIP', '卡通': 'TOON', '同盟': 'UNION'}
    for kw, ab in ability_map.items():
        if re.search(rf'{kw}.{{0,8}}怪兽.{{0,10}}(?:召唤|特殊召唤|被破坏|被送去墓地|被除外|战斗破坏)', text):
            return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
                scope=ScopeCondition(scope_type="ABILITY", value=ab))
    # RACE类型
    race_match = re.search(r'([一-鿿]+族).{0,8}怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if race_match:
        # Extract only the race name from the captured group —
        # the greedy [一-鿿]+ may capture verb prefixes like "自己把".
        # Use known race list to find the actual race.
        _raw = race_match.group(1)
        _race_val = ''
        for _r in _KNOWN_RACES_BY_LEN:
            if _r in _raw:
                _race_val = _r
                break
        if not _race_val:
            _race_val = _raw
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="RACE", value=_race_val))
    # ATTRIBUTE类型
    attr_match = re.search(r'([光暗地水炎风神])属性.{0,8}怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if attr_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="ATTRIBUTE", value=attr_match.group(1)))
    # P69522668-FIX: 宽ATTRIBUTE匹配——动态属性限定（如"相同属性的怪兽由对方召唤·特殊召唤"）
    # 当属性不是单一属性字时使用空值作为动态标记，下游SYN会将其视为通配
    attr_broad = re.search(r'(.{1,8})属性的?.{0,8}怪兽.{0,20}(?:由对方)?(?:召唤·特殊召唤|召唤|特殊召唤|通常召唤)', text)
    if attr_broad:
        attr_raw = attr_broad.group(1).strip()
        # 去除量词/修饰词前缀（如"只任意种相同"→提取末尾有效部分）
        attr_clean = re.sub(r'^[只张枚个匹器株团群块片类种]*', '', attr_raw)[-2:]
        if attr_clean in ('光','暗','地','水','炎','风','神'):
            return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
                scope=ScopeCondition(scope_type="ATTRIBUTE", value=attr_clean))
        else:
            # 动态属性限定（如"相同属性"）→ 空值=通配，ICP用QUALITY["ATTRIBUTE"]=×0.80，SYN通配
            return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
                scope=ScopeCondition(scope_type="ATTRIBUTE", value=""))
    # ARCHETYPE类型
    arch_match = re.search(r'「([^」]+)」.{0,8}怪兽.{0,10}(?:召唤|特殊召唤|被破坏|被送去墓地)', text)
    if arch_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="ARCHETYPE", value=arch_match.group(1)))
    # P87955518-FIX: EXACT_NAME类型——「XX」的(特殊)召唤（无怪兽间隔），触发源是特定卡名
    exactname_match = re.search(r'「([^」]+)」的.{0,8}(?:召唤|特殊召唤)', text)
    if exactname_match:
        return TriggerConstraint(constraint_type="TRIGGER_SOURCE_SCOPE",
            scope=ScopeCondition(scope_type="EXACT_NAME", value=exactname_match.group(1)))
    return None


@register_constraint("非自身效果特殊召唤", 10.5)
def _crule_not_self_activated(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    if re.search(r'自己不是因自身效果特殊召唤的场合', text):
        return TriggerConstraint(constraint_type="NOT_SELF_ACTIVATED")
    return None


@register_constraint("回合限定", 11)
def _crule_turn(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    # 优先匹配前缀模式：^对方回合的 / ^自己回合的（剥离后继续匹配）
    if re.match(r'^对方回合的', text):
        return TriggerConstraint(constraint_type="OPPONENT_TURN")
    if re.match(r'^自己回合的', text):
        return TriggerConstraint(constraint_type="OWN_TURN")
    # 非剥离模式：^对方回合 / ^自己主要阶段(?!才能发动)
    if re.search(r'^对方回合', text):
        return TriggerConstraint(constraint_type="OPPONENT_TURN")
    if re.search(r'^自己主要阶段(?!才能发动)', text):
        return TriggerConstraint(constraint_type="OWN_TURN")
    return None


@register_constraint("连锁位置限定", 11.5)
def _crule_chain_link(rule: ConstraintRule, text: str) -> Optional[TriggerConstraint]:
    """AFTER_CHAIN_LINK——需要指定连锁位置"""
    m = re.search(r'连锁(\d+)以上', text)
    if m:
        return TriggerConstraint(constraint_type="AFTER_CHAIN_LINK", min_value=int(m.group(1)))
    return None
