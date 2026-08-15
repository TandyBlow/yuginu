from model.card import get_trigger_condition

"""isd_extensions.event_driven — 由 split_isd_extensions.py 从 isd_extensions.py 逐字切出。"""

from database.card_db import TYPE_MONSTER
from utils import clamp

from model.card import Card, TriggerCondition, AtomEffect, TargetOwner, ROW_MAIN, iter_effect_groups_full
import re

from .event_stats import _count_event_producers_in_D, _P_EVENT_MAP_SPEC

def event_driven_isd(card: Card, deck: list[Card]) -> float:
    """P17修复·事件触发型特殊召唤 ISD 模型（Event-Driven ISD）

    spec §4.1.1: 对于出场方式依赖游戏事件（而非玩家主动发动或静态场上条件）
    的怪兽，使用独立的 event_driven_ISD 公式。

    ISD_event = base_availability × P(event_occurs) × P(card_survives_until_event) × 10

    包含 spec §4.1.1 P(event_occurs) 量化表 及 动态 P(event_occurs) 修正。

    返回值 ∈ [0.0, 10.0]（非事件触发型返回 0.0，由调用方使用标准ISD）。
    """
    # 仅对怪兽卡适用
    if not (card.ctype & TYPE_MONSTER):
        return 0.0

    # ===== 检测事件触发型路径 =====
    # 检测该卡是否有SS_SELF类型原子且为事件触发型（非IGNITION）
    is_event_driven = False
    event_type: TriggerCondition | None = None

    # 所有可触发SS_SELF的事件触发条件集合
    event_trigger_conditions = {
        TriggerCondition.ON_BATTLE_DAMAGE,
        TriggerCondition.ON_EFFECT_DAMAGE,
        TriggerCondition.ON_ATTACK_DECLARED,
        TriggerCondition.ON_DESTROYED,
        TriggerCondition.ON_SENT_TO_GY,
        TriggerCondition.ON_BANISHED,
        TriggerCondition.ON_SUMMON,
        TriggerCondition.ON_SPECIAL_SUMMON,
        TriggerCondition.ON_NORMAL_SUMMON,
        TriggerCondition.ON_SYNCHRO_SUMMON,
        TriggerCondition.ON_FUSION_SUMMON,
        TriggerCondition.ON_XYZ_SUMMON,
        TriggerCondition.ON_LINK_SUMMON,
        TriggerCondition.ON_RITUAL_SUMMON,
        TriggerCondition.ON_PENDULUM_SUMMON,
    }

    for _m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in event_trigger_conditions:
            # 检查是否包含SS_SELF类型的原子
            for a in atoms:
                if a.type in (
                    "SS_SELF_FROM_HAND", "SS_SELF_FROM_GY",
                    "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH",
                ):
                    is_event_driven = True
                    event_type = get_trigger_condition(full)
                    break
            if is_event_driven:
                break

    if not is_event_driven:
        return 0.0

    # ===== base_availability：卡在手卡的天然可用性 =====
    # spec §4.1.1: 基线为 1.0（该卡在卡组中即有天然可用性）
    # 起手5张中至少有1张此卡的概率 ≈ 5/40 = 0.125（参考信息，非直接计算公式）
    base_availability = 1.0
    # 检索加成
    for other in deck:
        if other.cname == card.cname:
            continue
        for _, _, atoms in iter_effect_groups_full(other, ROW_MAIN):
            for a in atoms:
                if a.type and a.type.startswith("SEARCH"):
                    base_availability += 0.3
                    break
            # 字段检索（SEARCH + scope含字段匹配）
            for a in atoms:
                if a.type and a.type.startswith("SEARCH") and a.scopes_groups:
                    for sg in a.scopes_groups:
                        for sc in sg:
                            if sc.scope_type in ("EXACT_ARCHETYPE", "ARCHETYPE"):
                                base_availability += 0.2
                                break
    base_availability = min(base_availability, 2.0)

    # ===== P(event_occurs)：触发事件在一局游戏中发生的概率 =====
    # 使用 spec §4.1.1 P(event_occurs) 量化表
    p_event = _P_EVENT_MAP_SPEC.get(event_type, 0.50)

    # 动态 P(event_occurs) 修正（基于 D 扫描）
    n_event_producers = _count_event_producers_in_D(card, deck, event_type)
    if n_event_producers >= 3:
        p_event = min(1.0, p_event + 0.15)
    elif n_event_producers == 0:
        p_event *= 0.3  # 该事件在此卡组中极不可能发生
    # 若 C 自身能制造该事件
    self_produces_event = any(
        a.type in {"SYNCHRO_SUMMON", "FUSION_SUMMON", "XYZ_SUMMON", "LINK_SUMMON"}
        for _, _, atoms in iter_effect_groups_full(card, ROW_MAIN)
        for a in atoms
    )
    if self_produces_event:
        p_event += 0.1

    # ===== P(card_survives_until_event)：手卡存活到事件发生 =====
    p_survive = 0.85
    # 对手有手牌破坏手段？粗略检查D中是否有相关卡
    has_hand_destruction = any(
        "丢弃" in (getattr(c, 'desc', '') or c.cdesc or '') or "手札" in (getattr(c, 'desc', '') or c.cdesc or '')
        for c in deck if c.cname != card.cname
    )
    if has_hand_destruction:
        p_survive *= 0.7

    # ===== 计算最终 ISD_event =====
    isd_event = base_availability * p_event * p_survive * 10.0
    isd_event = max(1.0, min(10.0, isd_event))

    return isd_event
