"""isd_extensions.event_stats — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from utils import clamp
from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full, declaration_atoms_by_type
import re

def poisson_cdf(k: int, lambda_: float) -> float:
    """
    泊松分布CDF：P(X ≤ k)
    spec P51新增·ARCH-4·ISD条件性出场成本因子
    """
    import math
    cdf = 0.0
    for i in range(k + 1):
        cdf += (lambda_ ** i) * math.exp(-lambda_) / math.factorial(i)
    return min(cdf, 1.0)


def _count_event_producers_in_D(card: Card, deck: list[Card], event_tc: TriggerCondition) -> int:
    """统计 D 中能制造指定事件的卡数量（用于动态 P(event_occurs) 修正）。

    根据触发事件类型映射到对应生产行为的原子类型，扫描D中所有卡
    的有效果包含该生产行为。
    """
    # 触发事件 → 生产行为原子类型 映射
    EVENT_TO_PRODUCER_ATOMS = {
        TriggerCondition.ON_SYNCHRO_SUMMON: {"SYNCHRO_SUMMON"},
        TriggerCondition.ON_FUSION_SUMMON: {"FUSION_SUMMON"},
        TriggerCondition.ON_XYZ_SUMMON: {"XYZ_SUMMON"},
        TriggerCondition.ON_LINK_SUMMON: {"LINK_SUMMON"},
        TriggerCondition.ON_RITUAL_SUMMON: {"SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK"},
        TriggerCondition.ON_PENDULUM_SUMMON: set(),  # 灵摆召唤无直接原子类型
        TriggerCondition.ON_NORMAL_SUMMON: set(),   # 无不需原子检测
        TriggerCondition.ON_SPECIAL_SUMMON: {"SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_BANISH", "SS_FROM_HAND",
                                              "SS_FROM_EXTRA_DECK", "SS_UNSPECIFIED", "SS_SELF_FROM_HAND",
                                              "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH",
                                              "SS_SELF_FROM_PENDULUM_ZONE", "SS_TOKEN",
                                              "FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                                              "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK"},
        TriggerCondition.ON_SUMMON: {"FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                                     "SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_HAND", "SS_FROM_EXTRA_DECK",
                                     "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL", "SS_RITUAL_FROM_DECK",
                                     "SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY"},
        TriggerCondition.ON_DESTROYED: {"DESTROY", "DESTROY_MASS", "DESTROY_MULTI"},
        TriggerCondition.ON_SENT_TO_GY: {"SEND_TO_GY", "MILL_DECK_EXACT", "MILL_DECK_RANGE", "MILL_DECK_TOP",
                                          "MILL_HAND", "DESTROY", "DESTROY_MASS", "DESTROY_MULTI",
                                          "COST_TRIBUTE", "COST_TRIBUTE_SELF"},
        TriggerCondition.ON_BATTLE_DAMAGE: {"LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK", "LP_DAMAGE_EFFECT", "DIRECT_ATTACK", "MULTI_ATTACK"},
        TriggerCondition.ON_EFFECT_DAMAGE: {"LP_DAMAGE", "LP_DAMAGE_EFFECT", "LP_DAMAGE_SCALED"},
        TriggerCondition.ON_ATTACK_DECLARED: {"DIRECT_ATTACK", "MULTI_ATTACK", "EXTRA_ATTACK"},
        TriggerCondition.ON_BANISHED: {"BANISH", "BANISH_FACEDOWN", "COST_BANISH"},
        # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索/加入手卡触发事件
        TriggerCondition.ON_ADDED_TO_HAND: {"SEARCH_EXACT_NAME", "SEARCH_ARCHETYPE", "SEARCH_RACE",
                                            "SEARCH_ATTRIBUTE", "SEARCH_LEVEL", "SEARCH_ATK_DEF",
                                            "SEARCH_ANY_MONSTER", "SEARCH_BY_MONSTER_CARD_TYPE",
                                            "SEARCH_ANY_CARD", "SEARCH_MULTI", "SELECT_ADD_TO_HAND"},
    }

    producer_atoms = EVENT_TO_PRODUCER_ATOMS.get(event_tc, set())
    if not producer_atoms:
        # 对于无对应原子类型的触发事件（ON_NORMAL_SUMMON等），
        # 回退：检查D中是否有卡的效果文本包含相关关键词
        event_keywords = {
            TriggerCondition.ON_NORMAL_SUMMON: 'ON_NORMAL_SUMMON',
            TriggerCondition.ON_PENDULUM_SUMMON: 'ON_PENDULUM_SUMMON',
        }
        event = event_keywords.get(event_tc, "")
        if event:
            return sum(1 for other in deck if other.cname != card.cname
                       and any(event in (a.declaration_payload or {}).get('events', [])
                               for a in declaration_atoms_by_type(other, 'EVENT_KEYWORD_PRODUCER')))
        return 0

    count = 0
    for other in deck:
        if other.cname == card.cname:
            continue
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
            for a in atoms:
                if a.type in producer_atoms:
                    count += 1
                    break  # 每张卡只计1次
            else:
                continue
            break
    return count


_P_EVENT_MAP_SPEC: dict[TriggerCondition, float] = {
    # 召唤事件（spec §4.1.1 P(event_occurs) 量化表）
    TriggerCondition.ON_SYNCHRO_SUMMON: 0.40,   # 同调召唤成功
    TriggerCondition.ON_FUSION_SUMMON: 0.35,    # 融合召唤成功
    TriggerCondition.ON_XYZ_SUMMON: 0.45,       # 超量召唤成功
    TriggerCondition.ON_LINK_SUMMON: 0.55,      # 链接召唤成功
    TriggerCondition.ON_RITUAL_SUMMON: 0.25,    # 仪式召唤成功
    TriggerCondition.ON_PENDULUM_SUMMON: 0.30,  # 灵摆召唤成功
    TriggerCondition.ON_NORMAL_SUMMON: 0.90,    # 通常召唤成功
    TriggerCondition.ON_SPECIAL_SUMMON: 0.85,   # 特殊召唤成功（泛用）
    TriggerCondition.ON_SUMMON: 0.90,           # 召唤成功（泛用，取较低值）
    # 游戏事件
    TriggerCondition.ON_DESTROYED: 0.70,        # 怪兽被破坏
    TriggerCondition.ON_SENT_TO_GY: 0.80,       # 卡被送去墓地
    TriggerCondition.ON_BATTLE_DAMAGE: 0.60,    # 战斗伤害
    TriggerCondition.ON_EFFECT_DAMAGE: 0.55,    # 效果伤害
    TriggerCondition.ON_ATTACK_DECLARED: 0.85,  # 攻击宣言
    TriggerCondition.ON_BANISHED: 0.30,         # 卡被除外
    # P60-TI-ALIGN: ON_ADDED_TO_HAND——检索/加入手卡
    TriggerCondition.ON_ADDED_TO_HAND: 0.50,    # 检索行为期望每局约50%概率产生
}
