"""compound_trigger — 由 trigger_detector.py 拆出"""

import re
from typing import Optional, Callable
from dataclasses import dataclass, field
from model.card import (Card, CardType, MonsterType, SpellType, TrapType, Effect, TriggerCondition as TC, FrequencyRestriction, TimingWord, TargetType, TriggerConstraint, CompoundTrigger, AlternativeTrigger, TriggerOption, TriggerRelation, ScopeCondition)

def classify_trigger_subject(text: str):
    """从触发条件文本中提取主语类型
    
    OPPONENT（"对方"）、SELF_OR_OPPONENT（"自己·对方"或"双方"）、
    OTHER（"其他卡"、"另外的"）、SELF_ONLY（"自己"或无标记者）
    """
    from model.card import TriggerSubject
    if re.search(r'(?:其他卡|另外的)', text):
        return TriggerSubject.OTHER
    if re.search(r'自己[··]对方|双方', text):
        return TriggerSubject.SELF_OR_OPPONENT
    if '对方' in text:
        return TriggerSubject.OPPONENT
    if '自己' in text:
        return TriggerSubject.SELF_ONLY
    return TriggerSubject.SELF_ONLY  # 默认自身


# ===== CompoundTrigger / AlternativeTrigger 构建 =====

# P28: USE_RESTRICTION 时效维度检测


_restriction_duration_patterns = [
    (r'只要这张卡在场上存在', 'WHILE_ON_FIELD'),
    (r'在(.+?)的回合', 'THIS_TURN'),
    (r'这个回合', 'THIS_TURN'),
]


def restriction_duration(text: str) -> str:
    """P28: 从 USE_RESTRICTION 文本提取时效维度"""
    # WHILE_ON_FIELD_THIS_TURN: 场上+当回合双重限制
    has_field = bool(re.search(r'只要这张卡在场上存在', text))
    has_turn = bool(re.search(r'(?:在.+?的回合|这个回合)', text))
    if has_field and has_turn:
        return 'WHILE_ON_FIELD_THIS_TURN'
    if has_field:
        return 'WHILE_ON_FIELD'
    if has_turn:
        return 'THIS_TURN'
    return 'PERMANENT'


def build_compound_trigger(text, eff):
    """构建 CompoundTrigger 结构
    P42-1: 新增4条自身事件→阶段复合触发
    §2.4.1: 扩展非被动召唤事件（同调召唤·融合召唤·超量召唤·链接召唤·特殊召唤）的回合复合触发（P17修复）
    以及「下个准备阶段」NEXT_TURN 时序模式
    """
    phase_map = {'结束阶段': 'ON_END_PHASE', '准备阶段': 'ON_STANDBY_PHASE',
                 '战斗阶段': 'ON_BATTLE_PHASE', '主要阶段': 'ON_MAIN_PHASE'}
    
    # 被动事件→阶段复合触发（如 "被送去墓地的回合的结束阶段"）
    m = re.search(r'(被[^的]+)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', text)
    if m:
        return CompoundTrigger(
            primary_trigger=m.group(1),
            secondary_constraint=phase_map.get(m.group(2), 'ON_END_PHASE'),
            temporal_relation="SAME_TURN"
        )
    
    # P17修复: 非被动召唤事件→阶段复合触发（如 "同调召唤的回合的结束阶段"）
    summon_event_patterns = [
        (r'(?:同调召唤|シンクロ召喚)的回合的', 'ON_SYNCHRO_SUMMON'),
        (r'(?:融合召唤|フュージョン召喚)的回合的', 'ON_FUSION_SUMMON'),
        (r'(?:超量召唤|エクシーズ召喚|XYZ召唤)的回合的', 'ON_XYZ_SUMMON'),
        (r'(?:链接召唤|リンク召喚|连接召唤)的回合的', 'ON_LINK_SUMMON'),
        (r'(?:仪式召唤|リチュー召喚)的回合的', 'ON_RITUAL_SUMMON'),
        (r'特殊召唤的回合的', 'ON_SPECIAL_SUMMON'),
    ]
    for pat, primary in summon_event_patterns:
        ms = re.search(pat + r'(结束阶段|准备阶段|战斗阶段|主要阶段)', text)
        if ms:
            return CompoundTrigger(
                primary_trigger=primary,
                secondary_constraint=phase_map.get(ms.group(1), 'ON_END_PHASE'),
                temporal_relation="SAME_TURN"
            )
    
    # 下个准备阶段/下个XXX阶段（NEXT_TURN 时序）
    m_next = re.search(r'(被[^的]+)的下(?:个|一)(准备阶段|结束阶段|战斗阶段|主要阶段)', text)
    if m_next:
        return CompoundTrigger(
            primary_trigger=m_next.group(1),
            secondary_constraint=phase_map.get(m_next.group(2), 'ON_STANDBY_PHASE'),
            temporal_relation="NEXT_TURN"
        )
    
    # P42-1: 自身事件→阶段复合触发（Spirit回手等）
    self_patterns = [
        (r'(?:这张卡|此卡)(?:召唤·反转)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_FLIPPED'),
        (r'(?:这张卡|此卡)(?:召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_SS'),
        (r'(?:这张卡|此卡)(?:召唤·反转召唤·特殊召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS'),
        (r'(?:这张卡|此卡)(?:召唤)的回合的(结束阶段|准备阶段|战斗阶段|主要阶段)', 'ON_SELF_SUMMONED'),
    ]
    for pat, primary in self_patterns:
        m2 = re.search(pat, text)
        if m2:
            return CompoundTrigger(
                primary_trigger=primary,
                secondary_constraint=phase_map.get(m2.group(1), 'ON_END_PHASE'),
                temporal_relation="SAME_TURN"
            )
    return None
