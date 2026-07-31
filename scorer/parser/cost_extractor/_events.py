"""_events — 由 cost_extractor.py 拆出"""


from model.card import CostEvent, ScopeCondition, DISCARD_SUBTYPE_COST_TYPES

def _build_cost_events(cost_type: str, text: str, quantity: int = 1,
                       scope_constraints: list[ScopeCondition] | None = None) -> list[CostEvent]:
    """根据cost类型和文本，生成对应的TI事件列表
    P52-ARCH-2: 将scope_constraints复制到CostEvent.target_scope，
    使cost→TI桥接层能在匹配D中卡时使用精确的scope过滤。
    """
    events = []
    target_scope = list(scope_constraints) if scope_constraints else []
    if cost_type == "COST_TRIBUTE":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="MONSTER", target_scope=target_scope))
    elif cost_type == "COST_TRIBUTE_SELF":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_TRIBUTE_THRESHOLD":
        events.append(CostEvent(event_type="TRIBUTE", target_card_type="THRESHOLD", target_scope=target_scope))
    elif cost_type == "COST_DISCARD" or cost_type in DISCARD_SUBTYPE_COST_TYPES:
        # 限定子类型同样产生 DISCARD 事件（P58：桥接层与 COST_DISCARD 同处理）
        events.append(CostEvent(event_type="DISCARD", target_card_type="ANY", target_scope=target_scope))
    elif cost_type == "COST_SEND_TO_GY":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="MONSTER", target_scope=target_scope))
    elif cost_type in ("COST_DESTROY_OWN",):
        events.append(CostEvent(event_type="DESTROY", target_card_type="OWN_FIELD", target_scope=target_scope))
    elif cost_type == "COST_BANISH":
        events.append(CostEvent(event_type="BANISH", target_card_type="GY", target_scope=target_scope))
    elif cost_type in ("COST_BANISH_SELF",):
        events.append(CostEvent(event_type="BANISH", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_BANISH_SELF_FROM_FIELD":
        events.append(CostEvent(event_type="BANISH_FROM_FIELD", target_card_type="SELF_FIELD", target_scope=target_scope))
    elif cost_type == "COST_BANISH_SELF_FROM_GY":
        events.append(CostEvent(event_type="BANISH_FROM_GY", target_card_type="SELF_GY", target_scope=target_scope))
    elif cost_type == "COST_BANISH_FROM_HAND":
        events.append(CostEvent(event_type="BANISH", target_card_type="HAND", target_scope=target_scope))
    elif cost_type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="CONTINUOUS_ST", target_scope=target_scope))
    elif cost_type == "COST_BANISH_FROM_DECK_NAMED":
        events.append(CostEvent(event_type="BANISH", target_card_type="DECK_NAMED", target_scope=target_scope))
    elif cost_type == "COST_RETURN":
        events.append(CostEvent(event_type="RETURN_TO_HAND", target_card_type="SELF", target_scope=target_scope))
        events.append(CostEvent(event_type="RETURN_TO_DECK", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_RETURN_TO_HAND":
        events.append(CostEvent(event_type="RETURN_TO_HAND", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_RETURN_TO_DECK":
        events.append(CostEvent(event_type="RETURN_TO_DECK", target_card_type="SELF", target_scope=target_scope))
    elif cost_type == "COST_DETACH_XYZ_MATERIAL":
        events.append(CostEvent(event_type="DETACH_XYZ_MATERIAL", target_card_type="XYZ", target_scope=target_scope))
    elif cost_type == "COST_DETACH_XYZ_MATERIAL_MULTI":
        events.append(CostEvent(event_type="DETACH_XYZ_MATERIAL", target_card_type="XYZ", target_scope=target_scope))
    elif cost_type == "COST_REMOVE_COUNTERS":
        events.append(CostEvent(event_type="REMOVE_COUNTERS", target_card_type="COUNTER", target_scope=target_scope))
    elif cost_type == "COST_SEND_SELF_TO_GY_FROM_HAND":
        events.append(CostEvent(event_type="SEND_TO_GY", target_card_type="SELF_HAND", target_scope=target_scope))
    return events
