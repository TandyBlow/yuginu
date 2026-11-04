from model.card import get_trigger_condition

"""_cost_ti_score — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, iter_effect_groups_full, meta_value,

)


from ._cost_ti_bridge import trigger_matches_cost_event, violates_cost_event_constraint
from ._ti_matching import get_effect_value, get_trigger_probability

def get_cost_ti_events(card: Card) -> List[CostEvent]:
    """C的cost动作产生的TI事件列表（spec §2.4.2 cost_event_to_trigger_map）

    收集C的所有cost原子中的triggers_ti_events并展平返回。
    spec对齐：cost_ti_events = get_cost_ti_events(C)

    Args:
        card: 目标卡C

    Returns:
        CostEvent列表（各CostAtom预建的triggers_ti_events的展平集合）
    """
    events: List[CostEvent] = []
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.triggers_ti_events:
                events.extend(cost.triggers_ti_events)
    return events


def calculate_cost_ti_score(card: Card, deck: List[Card]) -> float:
    """计算C的cost动作触发的TI价值（spec §2.4.2 cost_event_to_trigger_map）

    cost动作产生事件→匹配D中其他卡的触发条件→累计TI价值。
    与 _calc_cost_synergy_bonus 互补（后者计算协同折扣，此函数计算绝对TI分值）。

    实现对照 spec chunk (lines 11001-11020)：
    - get_cost_ti_events(C) → 获取C的cost动作产生的TI事件列表
    - trigger_matches_cost_event + event_params → 匹配cost事件类型与X的触发条件
    - violates_cost_event_constraint → 检查X的触发约束是否被cost违反
    - get_effect_value → 估算触发效果的ICP价值
    - get_trigger_probability → 估算触发概率（spec对齐）
    - cost_weight: 固定0.35（spec §2.4.2）

    Args:
        card: 目标卡C
        deck: 己方卡组D

    Returns:
        cost_ti_score ∈ [0.0, 3.0]
    """
    cost_ti_score = 0.0
    if not deck:
        return 0.0

    # 1. 使用get_cost_ti_events获取cost事件列表（spec对齐）
    cost_events = get_cost_ti_events(card)
    if not cost_events:
        return 0.0

    # 2. 从cost事件中收集唯一的事件类型（含scope参数）
    #    构建cost_event_type → (event_params, source_cost)映射
    event_type_to_info = {}
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if not cost.triggers_ti_events:
                continue
            for ce in cost.triggers_ti_events:
                et = ce.event_type
                event_params = {
                    'target_scope': ce.target_scope if ce.target_scope else cost.scope_constraints,
                    'source_location': ce.source_location if ce.source_location else cost.source_location,
                    'owner': ce.owner if ce.owner else 'OWN',
                }
                if et not in event_type_to_info:
                    event_type_to_info[et] = {
                        'event_params': event_params,
                        'cost': cost,
                    }

    # 3. 在D中扫描匹配的触发条件（spec伪码的三重循环：cost_event × X × trigger_condition）
    for cost_event_type, info in event_type_to_info.items():
        event_params = info['event_params']
        cost = info['cost']

        for other in deck:
            if other == card:
                continue
            for _, o_full, o_atoms in iter_effect_groups_full(other, ROW_MAIN):
                # 检查X的trigger_condition是否匹配cost_event_type
                if not trigger_matches_cost_event(
                    get_trigger_condition(o_full), cost_event_type, event_params
                ):
                    continue

                # 检查X的触发约束是否被cost违反
                if violates_cost_event_constraint(
                    None, cost  # 原 getattr(m_o, 'trigger_constraint', None) 恒 None（EffectMeta 无公共字段）
                ):
                    continue

                # 估算触发价值（复用get_effect_value）
                triggered_value = get_effect_value(other, o_atoms)

                # trigger_prob: spec对齐—调用get_trigger_probability估算触发概率
                trigger_prob = get_trigger_probability('', o_full)

                # 传导效率公式：chain_efficiency += triggered_value × trigger_prob × 0.35（spec §2.4.2）
                cost_ti_score += triggered_value * trigger_prob * 0.35

                # 每对cost_event-other只计一次
                break

    return min(3.0, cost_ti_score)
