"""rules_leave_field — 由 trigger_detector.py 拆出 (模式表在 rules_leave_field_data)。"""

from database.card_db import TYPE_SPELL, TYPE_TRAP
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule
from ._activation_gate import has_activation_gate
from .rules_leave_field_data import (
    _EVENT_TRIGGER_EVENTS, _PHASE_EVENTS, _LEAVE_FIELD_EVENTS, _LEAVE_REPLACEMENT_RE,
)


@register_rule("离场/战斗/交互事件", 11)
def _rule_leave_field_events(rule, text, card):
    # 先摘掉离场置换子句（"从场上离开的场合除外"），其去向词不是触发
    _masked = _LEAVE_REPLACEMENT_RE.sub('', text)
    _had_replacement = _masked != text
    text = _masked
    # P??-FIX: 排除"直到…结束阶段时"等持续时间描述——此时"结束阶段时"是
    # 效果持续时长的限定语（如"直到这个回合的结束阶段时"），并非触发时机。
    # 若"结束阶段/准备阶段/战斗阶段/主要阶段"前有"直到/直至/为止"等
    # 持续时间关键词，则该阶段词不是触发时机，跳过匹配。
    _duration_prefixes = ['直到', '直至', '为止']

    def _is_duration_phrase(text, phase_word, match_start):
        """检查phase_word是否被持续时间前缀修饰"""
        # 检查phase_word前40个字符内是否有持续时间前缀
        prefix_region = text[max(0, match_start - 40):match_start]
        for dp in _duration_prefixes:
            if dp in prefix_region:
                return True
        return False

    # 战破/伤害步骤触发——含"时/场合"触发关键词且后接cost"才能发动"
    # _EVENT_TRIGGER_EVENTS 在 _PHASE_EVENTS 之前检查（具体事件优先级高于阶段触发）
    for pat, tc in _EVENT_TRIGGER_EVENTS:
        if re.search(pat, text):
            return tc

    # 若文本含"才能发动"，阶段描述是发动条件而非被动触发时机
    # 例："自己的主要阶段时...才能发动" → IGNITION（由优先级12的规则处理）
    if not has_activation_gate(text):
        for pat, tc in _PHASE_EVENTS:
            m = re.search(pat, text)
            if m:
                # 检查匹配到的阶段词是否被"直到/直至/为止"等修饰（持续时间描述）
                # 若是，则跳过匹配——这是效果持续时长限定，不是触发时机
                if _is_duration_phrase(text, m.group(), m.start()):
                    continue
                return tc

    # 若文本含"才能发动"，这是主动效果(IGNITION类)，不是被动触发
    # 事件词(除外/破坏/回到手卡等)即使出现在"才能发动"之前也是cost/条件，不是触发
    # 交给CONDITIONAL_IGNITION规则处理
    if has_activation_gate(text):
        return None

    # Spell/Trap卡不能作为融合/同调/超量/链接素材——跳过ON_USED_AS_MATERIAL模式
    # 由CONDITIONAL_IGNITION（优先级12）或魔法·陷阱卡默认触发（优先级14）处理
    if card.ctype & (TYPE_SPELL | TYPE_TRAP) and re.search(r'作为(?:同调|融合|链接|连接|超量)素材', text):
        return None

    for pat, tc in _LEAVE_FIELD_EVENTS:
        # P??-FIX: Spell/Trap卡的「基本分回复」等是效果动作描述，不是触发条件。
        # 此类卡应由_rule_spell_trap_default（优先级14）返回IGNITION。
        if tc in (TC.ON_LP_CHANGE, TC.ON_RETURNED_TO_DECK, TC.ON_RETURNED_TO_HAND) and card.ctype & (TYPE_SPELL | TYPE_TRAP):
            continue
        m = re.search(pat, text)
        if m:
            # 同样检查阶段类匹配是否被"直到/直至/为止"修饰（持续时间描述）
            if tc in (TC.ON_END_PHASE, TC.ON_STANDBY_PHASE, TC.ON_BATTLE_PHASE, TC.ON_MAIN_PHASE):
                if _is_duration_phrase(text, m.group(), m.start()):
                    continue
            return tc
    # 只剩离场置换子句 → 持续置换效果（如"从场上离开的场合除外"），非触发
    # 限定：怪兽卡，且残余文本无其他条件/时点线索（否则交给 12/14 号规则判发动型）
    if _had_replacement and not (card.ctype & (TYPE_SPELL | TYPE_TRAP)):
        if not re.search(r'时|的场合|阶段|发动', text):
            return TC.PASSIVE
    return None
