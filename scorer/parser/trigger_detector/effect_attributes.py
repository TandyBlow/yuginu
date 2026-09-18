"""effect_attributes — 由 trigger_detector.py 拆出"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)
from database.card_db import TYPE_COUNTER, TYPE_QUICKPLAY

from ._registry import QUICK_EFFECT_PATTERNS
from ._activation_gate import has_activation_gate

def spell_speed(eff: EffectMeta, card: Card, text: str) -> int:
    """判定效果的法术速度
    P56-ARCH-2: TriggerSubjectClassifier——"其他卡"主语→SS2
    P57-FIX-1: 灵摆效果spell_speed规则（魔法卡规则→SS2/SS1/SS0）
    P30-GAP-2: ON_DAMAGE_STEP及其子类型(CALC/START/AFTER/END)继承统一spell_speed逻辑
    伤害步骤内可发动的效果受游戏规则限制（仅反击陷阱SS3、ATK/DEF变更即时效果SS2、
    必发诱发效果SS1可发动），但不影响spell_speed的判定——spell_speed由效果本身的
    卡牌类型和文本特征决定，damage_step阶段的额外限制由TIMING_WINDOW表中的
    低窗口值（0.10~0.30）统一体现。
    """
    tc = eff._trigger_condition
    # P30-GAP-2: ON_DAMAGE_STEP子类型从底层触发条件逻辑继承，spell_speed判定路径与普通触发一致
    # 2026-08-13 迁移：删 SUMMON_RULE / USE_RESTRICTION（已为 ceffects[0] 声明原子，
    # 不再生成 row1 效果，无需在此判定 spell_speed）。
    if tc in (TC.PASSIVE, TC.PASSIVE_SUBSTITUTE, TC.RITUAL_CONDITION,
              TC.INHERENT_SUMMON, TC.AUTO_APPLY_ON_SUMMON, TC.USE_FACILITATION,
              TC.PASSIVE_META_GRANT, TC.NAME_TREATED_AS_ARCHETYPE,
              TC.NAME_TREATED_AS_SPECIFIC_CARD, TC.PENDULUM_SCALE_PASSIVE,
              TC.PASSIVE_CONDITIONAL_SELF_DESTROY,
              TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION):
        return 0
    # P57-FIX-1: 灵摆效果spell_speed推演
    is_pendulum_zone = (hasattr(eff.activation_source, 'name') and eff.activation_source.name == "PENDULUM_ZONE")
    if is_pendulum_zone:
        if tc in (TC.ON_EFFECT_TARGETING_ARCHETYPE, TC.ON_EFFECT_TARGETING_EXACT_NAME,
                  TC.ON_EFFECT_TARGETING_CARD_TYPE, TC.ON_ANY_EFFECT_TARGETING,
                  TC.ON_OTHER_CARD_ACTIVATE):
            return 2  # 响应型灵摆效果=魔法卡效果→SS2
        if tc in (TC.IGNITION, TC.IGNITION_FROM_PENDULUM_ZONE):
            return 1  # 灵摆区起动效果→效仿通常魔法
        if tc in (TC.PASSIVE, TC.PASSIVE_META_GRANT, TC.PASSIVE_CONDITIONAL_SELF_DESTROY):
            return 0
    if card.ctype & TYPE_TRAP and (card.ctype & TYPE_COUNTER):
        return 3
    if card.ctype & TYPE_SPELL and (card.ctype & TYPE_QUICKPLAY):
        return 2
    if card.ctype & TYPE_TRAP:
        return 2
    # P57-ARCH-2: ON_EFFECT_TARGETING族→自动SS2
    if tc in (TC.ON_EFFECT_TARGETING_ARCHETYPE, TC.ON_EFFECT_TARGETING_EXACT_NAME,
              TC.ON_EFFECT_TARGETING_CARD_TYPE, TC.ON_ANY_EFFECT_TARGETING):
        return 2
    if card.ctype & TYPE_MONSTER:
        # P32-G1/P1: 回合/阶段/步骤通配扩展：覆盖伤害步骤/结束阶段/准备阶段/抽卡阶段
        for p in QUICK_EFFECT_PATTERNS:
            if re.search(p, text):
                return 2
    if tc in (TC.ON_SPECIAL_SUMMON_ATTEMPT, TC.ON_SUMMON_ATTEMPT):
        return 2
    # P56-ARCH-2: "其他卡"主语→SS2
    if card.ctype & TYPE_MONSTER and re.search(r'(?:其他卡|另外的)', text):
        if re.search(r'(?:其他卡|另外的).{0,15}(?:效果|发动)', text):
            return 2
    if card.ctype & TYPE_MONSTER and '对方' in text:
        # P48-EMP-3: 放宽为30字符以覆盖长状语
        # PXX-SYNC: 扩展动作动词集以覆盖除外/破坏/送去墓地/回到等触发事件（§2.3.1 banished triggers）
        if re.search(r'对方.{0,30}(?:特殊召唤|召唤|把怪兽|把卡|发动|进行|除外|破坏|送去墓地|回到|返回)', text):
            return 2
    # ON_OTHER_CARD_ACTIVATE + 手卡发动 = 天然SS2（灰流丽/屋敷童型）
    if tc == TC.ON_OTHER_CARD_ACTIVATE and re.search(r'(?:从手卡|把这张卡从手卡).{0,10}(?:丢弃|送去墓地)', text):
        return 2
    return 1


def timing_word(text: str) -> TimingWord:
    """判定时机用语"""
    if '之际' in text:
        return TimingWord.AT_THE_MOMENT_OF
    if '场合' in text:
        return TimingWord.IF
    if '时' in text:
        return TimingWord.WHEN
    return TimingWord.IF


def is_mandatory(text: str, trigger_condition=None) -> bool:
    """判定是否强制效果
    P52-FIX-9: 旧卡IGNITION效果default is_mandatory=False
    仅当触发条件为ON_*（被动触发）且无"可以"时默认is_mandatory=True。
    IGNITION（主动发动）效果本质上是玩家选择是否发动的，旧卡文本使用陈述句是措辞惯例而非必发约束。
    """
    has_optional = ('可以' in text.split('。')[0]) or has_activation_gate(text.split('。')[0])  # 补设计2026-08-15：OCG"才能发动"=选发
    if has_optional:
        return False
    # P52-FIX-9: IGNITION/主动发动效果默认可选（非强制）
    if trigger_condition is not None:
        tc_name = trigger_condition.name if hasattr(trigger_condition, 'name') else str(trigger_condition)
        ignition_types = {
            'IGNITION', 'IGNITION_FROM_HAND', 'IGNITION_FROM_PENDULUM_ZONE',
            'CONDITIONAL_IGNITION_FROM_HAND', 'CONDITIONAL_IGNITION_FROM_GY',
            'CONDITIONAL_IGNITION_FROM_HAND_GY', 'CONDITIONAL_IGNITION_FROM_BANISH',
            'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE',
        }
        if tc_name in ignition_types:
            return False
    return True


def is_quick_effect(text: str) -> bool:
    """判定是否Quick EffectMeta"""
    return any(re.search(p, text) for p in
               [r'对方回合也能发动', r'自己·对方', r'双方回合', r'任一方的回合',
                r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动'])


def targeting(text: str) -> TargetType:
    """判定取对象类型
    
    P41-3: "选...回到手卡/回到卡组" → 不取对象（选在效果处理时而非发动前）
    P45: "才能发动。选..." → 不取对象（"选"是效果处理中的选择）
    "以...为对象"优先 → 始终为取对象
    """
    if '选择' in text or '选' in text:
        # "以...为对象"始终取对象（优先级最高）
        if re.search(r'以.{0,15}为对象', text):
            return TargetType.OBJECT
        # P41-3: "选...回到手卡/回到卡组" 在OCG裁定中通常不取对象
        if re.search(r'选.{0,20}(?:回到手卡|回到卡组|回到持有者手卡|回到持有者卡组)', text):
            return TargetType.NON_OBJECT
        # P45: "才能发动。选..." → 效果处理中的选择，不取对象
        if re.search(r'才能发动[。．.]选', text):
            return TargetType.NON_OBJECT
        if '选' in text and '发动' in text:
            return TargetType.OBJECT
    return TargetType.NOT_APPLICABLE


# ===== 触发约束规则注册表 =====
