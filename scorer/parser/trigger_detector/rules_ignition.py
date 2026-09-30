"""rules_ignition — 由 trigger_detector.py 拆出"""

from database.card_db import TYPE_SPELL, TYPE_TRAP, TYPE_PENDULUM
import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, EffectMeta, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)
from database.card_db import TYPE_CONTINUOUS, TYPE_FIELD, TYPE_EQUIP

from ._registry import register_rule, TriggerRule
from ._activation_gate import has_activation_gate

@register_rule("表示形式变更触发", 11.3)  # P??-FIX: 杀人小丑(93889755)
def _rule_position_change(rule, text, card):
    """检测表示形式变更触发条件
    「这张卡的表示形式从守备表示变成攻击表示时」→ ON_BATTLE_POSITION_CHANGE
    例：杀人小丑(93889755)「这张卡的表示形式从守备表示变成攻击表示时，对方场上的1只怪兽回到持有者手卡。」
    覆盖模式：
    - 表示形式从X变成Y时/的场合
    - 表示形式变成Y时/的场合
    - 表示形式变更时/的场合
    """
    if re.search(r'表示形式[^，。\n]{0,30}(?:变成|变为)[^，。\n]{0,20}(?:时|的场合)', text):
        return TC.ON_BATTLE_POSITION_CHANGE
    if re.search(r'表示形式变更(?:时|的场合)', text):
        return TC.ON_BATTLE_POSITION_CHANGE
    # 部分旧卡用「守备表示变成攻击表示」等省略「表示形式」的模式
    # 如「守备表示变成攻击表示时」——该子串不会出现在「攻击守备表示怪兽」等非位置变更语境中
    if re.search(r'(?:守备表示变成攻击表示|攻击表示变成守备表示)(?:时|的场合)', text):
        return TC.ON_BATTLE_POSITION_CHANGE
    return None


@register_rule("CONDITIONAL_IGNITION / IGNITION", 12)
def _rule_conditional_ignition(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    has_activation = (
        has_activation_gate(text) or
        '可以发动' in text or
        bool(re.search(r'可以.{0,60}(?:特殊召唤|加入手卡|破坏|除外|送去墓地|回到|上升|下降|使用)', text)) or
        '1回合1次' in text or
        re.search(r'1回合.{0,6}1次', text) or
        '自己的主要阶段' in text or
        bool(re.search(r'发动[。]', text))
    )
    if has_activation:
        if re.search(r'(?:这张卡|此卡)在手卡.{0,10}墓地', text):
            return TC.CONDITIONAL_IGNITION_FROM_HAND_GY
        if re.search(r'(?:这张卡|此卡)在手卡', text):
            return TC.CONDITIONAL_IGNITION_FROM_HAND
        if re.search(r'(?:这张卡|此卡)在墓地', text):
            return TC.CONDITIONAL_IGNITION_FROM_GY
        # P??-FIX: Match "墓地存在的这张卡" adjectival modifier structure
        # (e.g. "把自己墓地存在的这张卡从游戏中除外") — the standard
        # "这张卡在墓地" pattern doesn't match this word order.
        if re.search(r'墓地[^。，\n]{0,15}?(?:存在)?(?:の|的)?(?:这张卡|此卡)', text):
            return TC.CONDITIONAL_IGNITION_FROM_GY
        if re.search(r'(?:这张卡|此卡)在除外', text):
            return TC.CONDITIONAL_IGNITION_FROM_BANISH
        if re.search(r'这张卡在灵摆区域存在', text):
            return TC.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE
        # IGNITION_FROM_PENDULUM_ZONE: 灵摆区无条件起动效果（自身从灵摆区特召）
        # 灵摆效果文本含"这张卡特殊召唤"，无"时/场合"触发词和场上条件
        if (re.search(r'(?:这张卡|此卡).{0,10}(?:特殊召唤|从灵摆区)', text)
            and not re.search(r'(?:场合|时)', text)
            and card.ctype & TYPE_PENDULUM):
            return TC.IGNITION_FROM_PENDULUM_ZONE
        if re.search(r'(?:自己|对方)场上.{0,15}的场合才能发动', text):
            return TC.ON_ACTIVATION_CONDITIONAL
        # §2.4.1.7: IGNITION_FROM_HAND 优先于 IGNITION——「从手卡特殊召唤」无触发词
        if re.search(r'(?:这张卡|此卡).{0,40}从手卡特殊召唤', text) and not re.search(r'(?:场合|时|召唤成功)', text):
            return TC.IGNITION_FROM_HAND
        return TC.IGNITION
    return None


@register_rule("当...时场域条件起动(旧卡)", 12.4)
def _rule_dang_field_condition(rule, text, card):
    """匹配「当...存在...时」场域条件型起动效果
    例：「当自己场上存在3只表侧表示的「三峰驼」时，祭掉其中2只，就可以抽3张卡。」
    旧卡无「才能发动」关键词，使用「当...时」引导条件状语；
    其中的「时」是条件状语的组成部分而非事件触发时机。
    """
    if re.search(r'当[^。，\n]{0,80}(?:存在|有)[^。，\n]{0,30}(?:时|的场合)', text):
        # 确认有效果动作（cost/行动动词），不是被动状态描述
        if re.search(r'(?:祭|解放|丢|送|除|支付|抽|特殊召唤|加入|破坏|给与|从)', text):
            return TC.IGNITION
        return TC.IGNITION  # 即使无明确动作动词，视为起动效果
    return None


@register_rule("IGNITION_FALLBACK (旧卡无关键词起动效果)", 12.5)
def _rule_ignition_fallback(rule, text, card):
    """旧卡无关键词起动效果——文本无「时/场合/才能发动/可以发动」但有动作动词
    适用于旧卡用陈述句表述起动效果的模式
    例：「树叶妖精」(6979239)——装备在这张卡上的1张装备卡送去墓地。对方玩家受到500分的伤害。
    "回合/阶段仅排除触发语境（"对方回合""准备阶段时"），
    不排除持续时间描述（"这个回合""战斗阶段中"）。
    """
    if has_activation_gate(text) or '可以发动' in text:
        return None
    # 时/的场合/攻击宣言/伤害计算 → 明确时机关键词，出现即排除
    # P??-FIX: 只检查第一个句子（主效果句），避免限制从句中的
    # 「使用这个效果的场合不能使用…」等「的场合」误排除旧卡起动效果。
    _first_sentence = text.split('。')[0] if '。' in text else text
    if re.search(r'(?:时|的场合|攻击宣言|伤害计算)', _first_sentence):
        return None
    # 回合/阶段在触发语境中才排除（"这个回合的战斗阶段中"是范围/持续时间描述，非触发条件）
    if re.search(r'(?:自己的?回合|对方(?:的)?回合|每回合|回合结束|回合的开始|回合的结束|回合时|当回合)', text):
        return None
    if re.search(r'(?:主要|结束|准备|战斗)阶段(?:时|开始|结束|的场合|才能)', text):
        return None
    if re.search(r'(?:只要|若|不受|不会成为|不能被|不能作为|代替|视为)', text):
        return None
    if re.search(r'(?:送去墓地|丢弃去墓地|弃到墓地|丢到墓地|弹回[^。，\n]{0,30}(?:手卡|卡组|场上|墓地|额外卡组|除外)|给与[^。，\n]{0,30}伤害|受到[^。，\n]{0,30}伤害|做祭品|解放[^。，\n]{0,10}(?:才能发动)?|破坏[^。，\n]{0,10}(?:才能发动)?|除外[^。，\n]{0,10}(?:才能发动)?)', text):
        return TC.IGNITION
    return None


@register_rule("IGNITION_FROM_HAND (自身特召)", 13)
def _rule_ignition_from_hand(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if re.search(r'(?:这张卡|此卡).{0,40}从手卡特殊召唤', text) and not re.search(r'(?:场合|时|召唤成功)', text):
        return TC.IGNITION_FROM_HAND
    return None


@register_rule("ON_ADDED_TO_HAND (检索/加入手卡触发)", 9.5)
def _rule_added_to_hand(rule, text, card):
    """检测检索/加入手卡触发条件
    匹配模式："这张卡加入手卡的场合"、"卡加入手卡时"等被动触发句式。
    排除：主动"从XX加入手卡"（那是CAST效果本身，不是触发条件）。
    """
    # 被动触发：被加入手卡时/的场合
    if re.search(r'(?:被)?加入手卡(?:时|的场合)', text):
        return TC.ON_ADDED_TO_HAND
    # 友方效果使卡加入手卡后触发
    if re.search(r'卡加入手卡(?:时|的场合)', text) and not has_activation_gate(text):
        return TC.ON_ADDED_TO_HAND
    # 检索句式："从卡组把...加入手卡"是主动效果描述（检索行为本身不是触发条件），
    # 但"从卡组被加入手卡时"是触发条件。
    if re.search(r'从(?:卡组|墓地|除外).{0,20}被?加入手卡(?:时|的场合)', text):
        return TC.ON_ADDED_TO_HAND
    return None


@register_rule("魔法·陷阱卡默认触发", 14)
def _rule_spell_trap_default(rule: TriggerRule, text: str, card: Card) -> Optional[TC]:
    if card.ctype & (TYPE_SPELL | TYPE_TRAP):
        if re.search(r'(?:场上|自己|对方).{0,15}(?:存在|的场合|时).{0,10}才能(?:把[^。，\n]{0,12})?发动', text):
            return TC.ON_ACTIVATION_CONDITIONAL
        if re.search(r'(?:只要|若).{0,40}(?:存在|限)', text) and not has_activation_gate(text) and '可以发动' not in text:
            # §2.4.1.11: Only treat as PASSIVE for continuous-type spell/trap cards.
            # Normal Spell, Quick-Play Spell, Normal Trap, Counter Trap are
            # one-shot activated effects — "只要...存在" clauses in their texts
            # are restrictions/conditions on the IGNITION effect, not passive effects.
            if card.ctype & TYPE_SPELL:
                if card.ctype & (TYPE_CONTINUOUS | TYPE_FIELD | TYPE_EQUIP):
                    return TC.PASSIVE
                return TC.IGNITION
            elif card.ctype & TYPE_TRAP:
                if card.ctype & TYPE_CONTINUOUS:
                    return TC.PASSIVE
                return TC.IGNITION
            return TC.PASSIVE  # fallback
        return TC.IGNITION
    return None
