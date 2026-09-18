"""rules_event_a — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule
from ._activation_gate import has_activation_gate

@register_rule("手坑/从手卡发动", 6)
def _rule_handtrap(rule, text, card):
    if re.search(r'(?:从手卡|把这张卡从手卡).{0,10}(?:丢弃|送去墓地).{0,20}才能(?:把[^。，\n]{0,12})?发动', text):
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text) and '之际' in text:
            return TC.ON_ANY
        if '之际' in text and '特殊召唤' in text:
            return TC.ON_SPECIAL_SUMMON_ATTEMPT
        if re.search(r'(?:怪兽效果|魔法|陷阱).{0,5}发动', text):
            return TC.ON_OTHER_CARD_ACTIVATE
        if re.search(r'包含.{0,30}效果.{0,10}发动', text):
            return TC.ON_OTHER_CARD_ACTIVATE
        return TC.ON_ANY
    return None


@register_rule("ON_OTHER_CARD_ACTIVATE子类型", 7)
def _rule_opponent_activate_subtype(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'对方.{0,15}(?:怪兽的效果|怪兽效果|魔法卡|陷阱卡).{0,5}发动', text):
        return TC.ON_OTHER_CARD_ACTIVATE
    return None


@register_rule("SELF_SPECIAL_SUMMONS_EXACT_NAME", 7)  # P23: 必须在召唤事件(8)之前匹配
def _rule_self_ss_exact_name(rule, text, card):
    '自己把「XX」特殊召唤的场合'
    if re.search(r'自己把「([^」]+)」特殊召唤的场合', text):
        return TC.SELF_SPECIAL_SUMMONS_EXACT_NAME
    if re.search(r'自己对「([^」]+)」的特殊召唤成功时', text):
        return TC.SELF_SPECIAL_SUMMONS_EXACT_NAME
    return None


@register_rule("Quick Effect双方回合", 9)  # P56-ARCH-2
def _rule_quick_both_turns(rule, text, card):
    '自己·对方的回合也能发动——Quick Effect标识'
    if re.search(r'自己·对方的(?:回合|主要阶段|战斗阶段|伤害步骤|结束阶段|准备阶段|抽卡阶段)(?:也)?(?:才)?能发动', text):
        return TC.ON_OTHER_CARD_ACTIVATE  # Quick EffectMeta，非具体触发条件
    return None


@register_rule("FIELD_ARCHETYPE_LIMIT", 2)  # P50-ARCH-1
def _rule_field_archetype_limit(rule, text, card):
    '「XX」怪兽在场上只能有N只表侧表示存在'
    # PXX-FIX: 支持"在自己场上"变体（如"「坏兽」怪兽在自己场上只能有1只表侧表示存在"）
    if re.search(r'「([^」]+)」怪兽在(?:自己)?场上只能有(\d+)只表侧表示存在', text):
        # 若文本同时含「才能发动」(主动效果标记)，则该限制为卡级约束，非效果本身
        if has_activation_gate(text):
            return None
        return TC.FIELD_ARCHETYPE_LIMIT
    return None


@register_rule("NAME_ON_FIELD_LIMIT", 2)  # P50-ARCH-1
def _rule_name_on_field_limit(rule, text, card):
    '「XX」在自己场上只能有N张/只表侧表示存在（自名在场限制）'
    # PXX-FIX: 支持"「坏兽」怪兽在自己场上只能有"变体（`」`和`在`之间可能有"怪兽"）
    if re.search(r'「([^」]+)」(?:怪兽)?在(?:自己)?场上只能有(\d+)[张只]表侧表示存在', text):
        # 若文本同时含「才能发动」(主动效果标记)，则该限制为卡级约束，非效果本身
        if has_activation_gate(text):
            return None
        return TC.NAME_ON_FIELD_LIMIT
    return None


@register_rule("召唤事件", 8)
def _rule_summon_events(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    summon = [
        (r'通常召唤成功', TC.ON_NORMAL_SUMMON), (r'反转召唤成功', TC.ON_FLIP_SUMMON),
        (r'仪式召唤成功', TC.ON_RITUAL_SUMMON), (r'融合召唤成功', TC.ON_FUSION_SUMMON),
        (r'同调召唤成功', TC.ON_SYNCHRO_SUMMON), (r'超量召唤成功', TC.ON_XYZ_SUMMON),
        (r'链接召唤成功|连接召唤成功', TC.ON_LINK_SUMMON), (r'灵摆召唤成功', TC.ON_PENDULUM_SUMMON),
        (r'特殊召唤成功', TC.ON_SPECIAL_SUMMON), (r'召唤成功', TC.ON_SUMMON),
        (r'特殊召唤的场合', TC.ON_SPECIAL_SUMMON), (r'召唤的场合', TC.ON_SUMMON),
        # 每次模式 — "每次怪兽通常召唤" 等旧卡措辞（无"成功"）
        (r'每次.{0,20}通常召唤', TC.ON_NORMAL_SUMMON),
        (r'每次.{0,20}特殊召唤', TC.ON_SPECIAL_SUMMON),
        (r'每次.{0,20}反转召唤', TC.ON_FLIP_SUMMON),
    ]
    for pat, tc in summon:
        m = re.search(pat, text)
        if m:
            # P69448290-FIX: 如果"这个效果"在匹配位置紧前出现（8字符内），
            # 则是效果自肃描述（如"这个效果特殊召唤成功的回合"）而非触发条件，
            # 跳过匹配交由后续规则（离场/战斗/交互事件等优先级11）处理。
            # 使用rfind避免因召唤成功/特殊召唤成功偏移丢失。
            _ep = text.rfind('这个效果', 0, m.start())
            if _ep != -1 and m.start() - _ep - 4 <= 8:
                continue
            # P72971064-FIX: 如果"对方[对/把/从]"作为主语在匹配位置紧前出现（20字符内），
            # 则触发源是对方怪兽的召唤/特殊召唤（如"对方对怪兽的特殊召唤成功的场合"）
            # 而非此卡自身事件，跳过匹配交由优先级11的ON_OTHER_CARD_ACTIVATE规则处理，
            # 防止ON_SPECIAL_SUMMON误分类导致TI膨胀（泛用监听者误算为可被任意召唤触发）。
            # 注意：排除"在对方回合/在对方场上"等修饰语（这些是自召唤的时间/位置修饰，不表示对方是动作主）。
            _pre = text[max(0, m.start() - 20):m.start()]
            if re.search(r'对方[对把从]', _pre):
                continue
            return tc
    return None


@register_rule("召唤之际/特殊召唤之际", 9)
def _rule_ss_attempt(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    # 纯"特殊召唤之际"（非"召唤·…·特殊召唤之际"复合）→ ON_SPECIAL_SUMMON_ATTEMPT（框架附录A）
    # 2026-08-15：移除原"才能发动 not in text"守卫——标准反击措辞"之际才能发动"被挡导致落 IGNITION
    if '特殊召唤之际' in text and '召唤·' not in text:
        return TC.ON_SPECIAL_SUMMON_ATTEMPT
    # 泛用召唤之际（召唤·反转召唤·特殊召唤之际 / 召唤之际 / 灵摆召唤之际）→ ON_SUMMON_ATTEMPT（补设计）
    if '之际' in text and re.search(r'(?:召唤|反转召唤|灵摆召唤)', text):
        return TC.ON_SUMMON_ATTEMPT
    return None


@register_rule("AUTO_APPLY_ON_SUMMON", 10)
def _rule_auto_apply(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:召唤|特殊召唤)(?:时|的回合)适用', text):
        return TC.AUTO_APPLY_ON_SUMMON
    return None
