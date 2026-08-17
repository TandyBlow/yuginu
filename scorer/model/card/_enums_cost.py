"""_enums_cost — 由 card.py 拆出"""

from dataclasses import dataclass, field
from typing import Optional, List
from enum import Enum, auto
class CostType(Enum):
    """§3.2.2: cost类型枚举"""
    COST_TRIBUTE = auto()
    COST_TRIBUTE_SELF = auto()
    COST_TRIBUTE_OPPONENT = auto()
    COST_TRIBUTE_THRESHOLD = auto()
    COST_DISCARD = auto()
    COST_DISCARD_SPECIFIC = auto()
    COST_DISCARD_WITH_RACE = auto()
    COST_DISCARD_WITH_ATTRIBUTE = auto()
    COST_DISCARD_WITH_ARCHETYPE = auto()
    COST_DISCARD_WITH_TYPE = auto()
    COST_SEND_TO_GY = auto()
    COST_SEND_TO_GY_FROM_DECK = auto()
    COST_SEND_SELF_TO_GY = auto()
    COST_SEND_SELF_TO_GY_FROM_HAND = auto()
    COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY = auto()
    COST_BANISH = auto()
    COST_BANISH_FROM_HAND = auto()
    COST_BANISH_SELF = auto()
    COST_BANISH_SELF_FROM_FIELD = auto()
    COST_BANISH_SELF_FROM_GY = auto()
    COST_BANISH_DECK_TOP = auto()
    COST_BANISH_FROM_DECK_NAMED = auto()
    COST_LP = auto()
    COST_SELF_LP_HALF = auto()
    COST_NO_BATTLE_DAMAGE = auto()
    COST_DETACH_XYZ_MATERIAL = auto()
    COST_DETACH_XYZ_MATERIAL_MULTI = auto()
    COST_DESTROY_SELF = auto()
    COST_DESTROY_OWN = auto()
    COST_RETURN = auto()               # P52-ARCH-3: 回到手卡/卡组旧卡合并变体
    COST_RETURN_TO_DECK = auto()
    COST_RETURN_TO_HAND = auto()
    COST_REMOVE_COUNTERS = auto()
    COST_FUSION_MATERIAL_DECK = auto()
    COST_FUSION_MATERIAL_FIELD = auto()
    COST_FUSION_MATERIAL_HAND = auto()
    COST_SYNCHRO_MATERIAL_FIELD = auto()
    COST_SYNCHRO_MATERIAL_HAND = auto()
    COST_XYZ_MATERIAL_FIELD = auto()
    COST_LINK_MATERIAL_FIELD = auto()
    COST_SKIP_DRAW_PHASE = auto()
    COST_SKIP_MAIN_PHASE = auto()
    COST_SKIP_BATTLE_PHASE = auto()
    COST_END_BATTLE_PHASE = auto()
    COST_REVEAL_WITH_ATTRIBUTE = auto()   # 把手的X属性怪兽给对方观看（如征服斗魂 蛟龙②）


# P58: COST_DISCARD 的限定子类型（§3.2.2 L5886-5890）。
# 在 availability 层 / TI 事件桥接 / 目标位置推断中与 COST_DISCARD 同等处理——
# 基础惩罚值（-3.0/-2.8/-2.8/-2.9/-2.7）已编码「可选池收窄」语义，availability 不应再叠加扣减。
DISCARD_SUBTYPE_COST_TYPES: frozenset[str] = frozenset({
    "COST_DISCARD_SPECIFIC",
    "COST_DISCARD_WITH_ATTRIBUTE",
    "COST_DISCARD_WITH_RACE",
    "COST_DISCARD_WITH_ARCHETYPE",
    "COST_DISCARD_WITH_TYPE",
})
