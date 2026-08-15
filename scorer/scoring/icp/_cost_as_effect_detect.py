from model.card import get_trigger_condition

"""_cost_as_effect_detect — 由 _frequency.py 二次拆出"""

from typing import List, Optional, Set

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups, iter_effect_groups_full, meta_value,

)


from ._constants import _COST_EVENT_TO_COMMON_TRIGGERS

def _detect_cost_as_effect(card: Card, deck: Optional[List[Card]] = None):
    """P52-ARCH-4: "成本即价值"型卡片检测
    检测规则：effect产出价值<0.5 且 cost动作可通过TI桥接触发≥1个D中卡
    
    标记后：(1)cost_atom的synergy_rebate=0.8~1.0(cost=主要战略产出)
            (2)TI匹配时cost权重≥effect权重
            (3)角色分类从默认R0(Generic)变更为R21(SacrificeOutlet)
    
    若deck参数提供，使用精确的D中卡匹配；否则使用保守估算（基于常见触发条件频率）
    """
    # 计算effect产出价值（不含cost）
    effect_value = 0.0
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        for atom in atoms:
            if atom.is_multiplier or atom.is_meta:
                continue  # 乘数/元数据原子（FREQUENCY_RESTRICTION/TRIGGER）不构成效果产出价值
            effect_value += abs(atom.base_value) if atom.base_value != 0.0 else 0.5

    if effect_value >= 0.5:
        return

    # 收集cost产生的TI事件及其期望触发的触发条件
    cost_trigger_conditions: Set[str] = set()
    cost_event_types: Set[str] = set()
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            for event in cost.triggers_ti_events:
                cost_event_types.add(event.event_type)
                # 从映射表中获取常见触发条件
                for tc in _COST_EVENT_TO_COMMON_TRIGGERS.get(event.event_type, []):
                    cost_trigger_conditions.add(tc)
    
    detected = False
    if deck is not None:
        # 精确检测：统计D中有多少卡可被cost的TI事件触发
        triggered_cards: Set[int] = set()
        for other in deck:
            if other.cname == card.cname:
                continue
            for _, o_full, _ in iter_effect_groups_full(other, ROW_MAIN):
                tc_name = get_trigger_condition(o_full).name if hasattr(get_trigger_condition(o_full), "name") else ""
                if tc_name in cost_trigger_conditions:
                    # 额外检查scope匹配（cost_event的target_scope）
                    scope_matched = True
                    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
                        for cost in meta_value(full, 'COSTS', []):
                            for event in cost.triggers_ti_events:
                                if event.target_scope:
                                    # 检查被cost的卡是否符合other的scope
                                    for sc in event.target_scope:
                                        if sc.scope_type == "CARD_TYPE":
                                            if sc.value in ("MONSTER",) and other.card_type_name != "MONSTER":
                                                scope_matched = False
                                            if sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                                                if other.card_type_name not in ("SPELL", "TRAP"):
                                                    scope_matched = False
                                        if sc.scope_type == "ARCHETYPE" and sc.value:
                                            if sc.value not in other.carchetypes:
                                                scope_matched = False
                    if scope_matched:
                        triggered_cards.add(other.cid)
        
        if len(triggered_cards) >= 1:
            detected = True
    else:
        # 保守估算（无deck时）：检查是否有≥2种不同cost事件类型
        # 使用cost_event_types（distinct event types）而非cost_trigger_conditions，
        # 因为单一cost类型可在_COST_EVENT_TO_COMMON_TRIGGERS中映射到≥3种触发条件，
        # 导致False Positive。≥2种不同事件类型意味着card确实有复合cost战略。
        if len(cost_event_types) >= 2:
            detected = True
    
    if detected:
        for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            for cost in meta_value(full, 'COSTS', []):
                cost.cost_as_effect_flag = True
        # 设置Card级别标记（应用层变更由apply_cost_as_effect_modifications处理）
        card.cost_as_effect_flag = True
