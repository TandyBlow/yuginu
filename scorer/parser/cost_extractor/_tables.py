"""_tables — 由 cost_extractor.py 拆出"""


DEFAULT_AVAILABILITY_FACTORS: dict[str, float | str] = {
    "COST_DISCARD": 1.0,                                # 手上有卡就可行
    # P58: COST_DISCARD 限定子类型与 COST_DISCARD 同 availability（基础惩罚已编码收窄池）
    "COST_DISCARD_SPECIFIC": 1.0,
    "COST_DISCARD_WITH_ATTRIBUTE": 1.0,
    "COST_DISCARD_WITH_RACE": 1.0,
    "COST_DISCARD_WITH_ARCHETYPE": 1.0,
    "COST_DISCARD_WITH_TYPE": 1.0,
    "COST_LP": 1.0,                                     # LP总是可支付（除非LP<成本）
    "COST_SELF_LP_HALF": 1.0,                           # LP总是可支付
    "COST_DETACH_XYZ_MATERIAL": 0.90,                   # 超量素材通常在出场时即存在
    "COST_DETACH_XYZ_MATERIAL_MULTI": 0.85,             # 多素材移除
    "COST_TRIBUTE": 'from_scope',                       # 取决于scope（场上需有符合条件的怪兽）
    "COST_TRIBUTE_SELF": 1.0,                           # 自身总是在场上
    "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": 'from_scope',  # P52-FIX-1
    "COST_DESTROY_OWN": 'from_scope',
    "COST_BANISH_SELF_FROM_FIELD": 1.0,                 # 自身总是在场上（出场后）
    "COST_SEND_SELF_TO_GY": 1.0,                        # 自身总是在场上
    "COST_SEND_SELF_TO_GY_FROM_HAND": 1.0,              # 手卡可付
    "COST_BANISH_SELF": 1.0,
    "COST_BANISH_SELF_FROM_GY": 0.65,                   # 需先送墓
    "COST_BANISH": 0.65,                                # 墓地cost
    "COST_BANISH_FROM_HAND": 0.80,
    "COST_SEND_TO_GY": 'from_scope',
    "COST_RETURN_TO_HAND": 0.75,
    "COST_RETURN": 0.75,
    "COST_REMOVE_COUNTERS": 0.70,
    "COST_TRIBUTE_THRESHOLD": 'from_scope',
    "COST_BANISH_FROM_DECK_NAMED": 0.50,                # 需在卡组中
    "COST_REVEAL_WITH_ATTRIBUTE": 'from_scope',          # 取决于卡组/手卡有无该属性怪兽
}


# P52-ARCH-2: cost事件类型映射表
