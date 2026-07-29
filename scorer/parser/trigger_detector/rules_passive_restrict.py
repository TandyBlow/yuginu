"""rules_passive_restrict — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

from ._registry import register_rule, TriggerRule

@register_rule("PASSIVE_CONDITIONAL_SELF_RESTRICTION", 2)  # P51-ARCH-2
def _rule_passive_restrict(rule, text, card):
    """「自己场上没有其他的XX卡存在的场合，这张卡不能攻击」"""
    if re.search(r'(?:自己|己方)场上没有其他的?.{0,10}存在的场合[,，]这张卡不能(?:攻击|发动|作为)', text):
        return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式2: 条件性特殊召唤限制——"自己不能把...特殊召唤"（无"才能发动"的被动自肃）
    # 例："这张卡的效果发动的回合，自己不能把光属性以外的怪兽特殊召唤"
    if re.search(r'(?:自己|己方)不能[把将][^，。\n]{0,40}(?:特殊召唤|召唤)', text):
        # P82-FIX: 排除自身也含正面特召动作的卡——如果文本同时有"这张卡...特殊召唤"作为效果动作
        # （非禁止语义，无"不能"在"这张卡"和"特殊召唤"之间），则限制句是效果副产物而非主体触发条件。
        # 典型：陷阱怪兽卡"机械王-B.C.3000(70406920)"——文本含"这张卡发动后...特殊召唤"（正面动作）
        # 和"自己不能把怪兽召唤·特殊召唤"（限制句），后者不应覆盖前者的触发条件判定。
        _has_positive_self_ss = bool(re.search(r'这张卡[^。，\n]{0,80}特殊召唤', text)) \
            and '不能' not in text.split('这张卡')[1].split('特殊召唤')[0] if '这张卡' in text else False
        if not _has_positive_self_ss and not re.search(r'(?:才能发动|可以发动)', text) and '发动。' not in text:
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式3: "自己不是「XX」怪兽不能特殊召唤"（无"才能发动"的被动自肃）
    # 例："这张卡的效果发动的回合，自己不是「急袭猛禽」怪兽不能特殊召唤"
    # P??-FIX: 允许"不能"和"特殊召唤"之间有中间文本（如"不能从额外卡组特殊召唤"）
    if re.search(r'自己不是「[^」]+」怪兽不能[^。，\n]{0,50}?(?:特殊召唤|召唤)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式3b: "自己不是X不能特殊召唤"（无「」引号变体，如"自己不是超量怪兽不能从额外卡组特殊召唤"）
    if re.search(r'自己不是[^，。\n]{1,15}不能[^，。\n]{0,50}?(?:特殊召唤|召唤)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式4: "这张卡在召唤·反转召唤·特殊召唤的回合不能攻击"
    # 如卡通怪兽的召唤回合攻击限制（卡7171149「卡通古代的机械巨人」等）
    if re.search(r'(?:这张卡|此卡)在(?:召唤·反转召唤·特殊召唤|召唤·特殊召唤|召唤|反转召唤)的回合不能(?:攻击|发动|作为素材)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式5: "这张卡可以攻击的场合必须作出攻击"（强制攻击义务）
    # 旧卡永续效果，表示该怪兽在可以攻击时必须攻击（例：机巧蛤蟆 四六二四 75690317 ①）
    if re.search(r'(?:这张卡|此卡)可以攻击的场合必须(?:作出|进行)攻击', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    # 自肃模式6: 「把这张卡[动作]的回合/时，自己不能[动作]」条件性自肃
    # 特殊召唤怪兽的自肃——如后援战士(95637655):
    #   "把这张卡特殊召唤的回合，自己不能同调召唤"
    # 匹配「把这张卡」+ 动作/事件 + 「的回合/时」+ 「自己不能/无法」模式
    # 使用「不能/无法」确保是限制语义而非激活条件的条件句
    if re.search(r'把这张卡[^。，\n]{0,50}(?:的回合|时)[，,]\s*(?:自己|己方)[^。，\n]{0,40}(?:不能|无法)', text):
        if not re.search(r'(?:才能发动|可以发动)', text):
            return TC.PASSIVE_CONDITIONAL_SELF_RESTRICTION
    return None


@register_rule("PASSIVE条件自毁", 2)  # P50-ARCH-1
def _rule_conditional_self_destroy(rule, text, card):
    """「没有场地魔法存在的场合这张卡破坏」或「有XX存在的场合这张卡破坏」"""
    # P??-FIX: 支持「这只怪兽送去墓地」变体——当条件不满足时送墓而非破坏
    # 例：高等宝玉兽 青玉飞马(71620241)①：「场地区域没有「高等暗黑结界」存在的场合这只怪兽送去墓地」
    _self_remove = r'(?:这张卡|这只怪兽)(?:破坏|送去墓地)'
    if re.search(r'(?:没有|不存在).{0,20}(?:场合|时).{0,5}' + _self_remove, text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # 正向条件：有XX存在的场合这张卡破坏（彼岸的恶鬼 鲁比坎泰等）
    if re.search(r'有.{0,30}存在的(?:场合|时).{0,5}' + _self_remove, text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # 存在模式：直接「存在XX的场合，这张卡破坏」（如雷电娘娘70797118）——动词直接为「存在」，无「有」前缀
    if re.search(r'存在.{0,40}的(?:场合|时)[，,]\s*.{0,20}' + _self_remove, text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    # 比较条件：比...大/高/多/小/低的场合这张卡破坏/送去墓地
    # 例：影装骑士 黑杰克(95506252)④：「给这张卡装备的怪兽的等级合计比21星大的场合这张卡破坏」
    if re.search(r'比[^，。\n]{0,40}(?:大|高|多|小|低).{0,10}的场合[，,]?\s*.{0,20}' + _self_remove, text):
        if not re.search(r'才能发动|的场合才能', text):
            return TC.PASSIVE_CONDITIONAL_SELF_DESTROY
    return None


@register_rule("PASSIVE条件型对方/自己行动限制", 2)  # P69931927-FIX
def _rule_passive_conditional_action_restriction(rule, text, card):
    """「在...存在的场合/时，[主体]不能[动作]」→PASSIVE（永续条件型行动限制）
    例：「这张卡在场上表侧守备表示存在的场合，对方不能进行战斗阶段。」
    例：「这张卡在墓地存在的场合，自己不能进行战斗阶段。」
    """
    # 在[场所/状态]存在的场合/时，[主体]不能[动作]
    if re.search(r'(?:这张卡)?在[^，。\n]{0,60}(?:存在的场合|时)[，,]\s*(?:自己|对方|双方)[^，。\n]{0,40}(?:不能|无法)', text):
        if not re.search(r'才能发动|可以发动', text):
            return TC.PASSIVE
    return None
