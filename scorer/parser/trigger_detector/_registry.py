"""_registry — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

QUICK_EFFECT_PATTERNS = [
    r'对方回合也能发动',
    r'自己·对方回合',
    r'双方回合',
    r'任一方的回合',
    r'在自己或对方回合',
    r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动',
]


# ===== 规则注册表 =====


@dataclass
class TriggerRule:
    """触发条件检测规则"""
    name: str
    priority: int
    match: Callable[['TriggerRule', str, Card], Optional[TC]]


_TRIGGER_RULES: list[TriggerRule] = []


def register_rule(name: str, priority: int) -> Callable:
    """装饰器：注册触发条件检测规则"""
    def decorator(fn):
        _TRIGGER_RULES.append(TriggerRule(name=name, priority=priority, match=fn))
        return fn
    return decorator


def _sorted_rules() -> list[TriggerRule]:
    """按优先级排序的规则列表"""
    _TRIGGER_RULES.sort(key=lambda r: r.priority)
    return _TRIGGER_RULES


# ===== 规则实现 =====


@dataclass
class ConstraintRule:
    """触发约束检测规则"""
    name: str
    priority: int
    constraint_type: str
    match: Callable[['ConstraintRule', str], Optional[TriggerConstraint]]


_CONSTRAINT_RULES: list[ConstraintRule] = []


def register_constraint(name: str, priority: int) -> Callable:
    """装饰器：注册触发约束检测规则"""
    def decorator(fn):
        _CONSTRAINT_RULES.append(ConstraintRule(name=name, priority=priority, constraint_type="", match=fn))
        return fn
    return decorator


def detect_trigger(text: str, card: Card) -> TC:
    """使用规则注册表检测触发条件"""
    for rule in _sorted_rules():
        result = rule.match(rule, text, card)
        if result is not None:
            return result
    return TC.UNKNOWN


# ===== 规则声明检测（独立于规则表） =====


def detect_rule_declaration(text: str, card: Card) -> Optional[Effect]:
    """检测卡片级的规则声明（卡名替代等）
    §2.4.1.9: NAME_TREATED_AS_ARCHETYPE → 追加到 Card.archetypes 标注来源 RULE_OVERRIDE
    NAME_TREATED_AS_SPECIFIC_CARD → 不生成 Effect 对象（非效果，信息已通过 Card.treated_as_name 在数据库层捕获）
    """
    if re.search(r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作\u300c([^\u300d]+)\u300d使用', text):
        # §2.4.1.9: 不生成 Effect 对象（非效果，不属于效果文本分段）
        # 卡名变更信息已在 Card.treated_as_name 字段中捕获，无需创建 Effect 占位
        return None
    m = re.search(r'(?:在)?规则上也当作(?:\u300c[^\u300d]+\u300d卡?[、，]?)+使用', text)
    if m:
        for arch_name in re.findall(r'\u300c([^\u300d]+)\u300d', text):
            if arch_name not in card.archetypes:
                card.archetypes.add(arch_name)
        # §2.4.1.9: 不生成 Effect 对象（非效果，不属于效果文本分段）
        return None
    return None


# ===== 效果属性判定 =====


def trigger_constraint(text: str) -> Optional[TriggerConstraint]:
    """提取触发约束 — 使用规则注册表"""
    _CONSTRAINT_RULES.sort(key=lambda r: r.priority)
    for rule in _CONSTRAINT_RULES:
        result = rule.match(rule, text)
        if result is not None:
            return result
    return None


# ===== P56-ARCH-2: TriggerSubjectClassifier =====


T = TC  # shorthand


# ===== Quick Effect检测模式集（P42-CR-2） =====
