"""_cost_synergy — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from model.card import get_trigger_condition


from typing import List

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups_full, meta_value,

)
from utils import clamp
from database.card_db import TYPE_PENDULUM


from ._ti_matching import get_effect_raw_value
from ._cost_ti_bridge import cost_matches_trigger
from ._cost_ti_util import calculate_active_utilization_synergy
from ._iter import iter_others, iter_other_groups_full
from ._weights import (
    COST_CONDUCTION_RATE, COST_AS_EFFECT_WEIGHT, COST_ARCHETYPE_BONUS, COST_BONUS_CAP,
    REBATE_DENSITY_CAP, REBATE_DENSITY_SCALE, REBATE_MAX,
    PEND_COVER_RATE, PEND_CROSS_SCALE_BONUS, PEND_EXTREME_BONUS, PEND_BONUS_CAP,
)

def _populate_cost_synergy_rebate(card, deck):
    """P52-ARCH-1: 为每个CostAtom填充synergy_rebate
    
    synergy_rebate ∈ [0, 0.40] 反映"cost动作可触发D中其他卡的TI价值"
    计算逻辑：
      1. 检查cost.triggers_ti_events中每个事件的触发类型
      2. 统计D中有多少卡的ON_*触发条件与此匹配
      3. 综合匹配密度和scope特异性计算synergy_rebate
    """
    if not deck:
        return
    
    # cost→TI触发类型映射
    # P60-TI-ALIGN: 补充ON_SENT_TO_GY_BY_OWN、ON_BANISHED_FROM_FIELD、ON_BANISHED_FROM_GY、ON_DESTROYED_BY_OWN
    cost_event_to_tc = {
        "TRIBUTE": ["ON_TRIBUTED"],
        "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN"],
        "DESTROY": ["ON_DESTROYED", "ON_DESTROYED_BY_OWN"],
        "BANISH": ["ON_BANISHED"],
        "BANISH_FROM_FIELD": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD"],
        "BANISH_FROM_GY": ["ON_BANISHED", "ON_BANISHED_FROM_GY"],
        "DISCARD": ["ON_DISCARD"],
        "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
        "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
        "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
        "REMOVE_COUNTERS": [],  # 指示物移除通常不触发其他卡
    }
    
    D_size = max(len(deck), 1)
    
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            # synergy_rebate已被cost_as_effect设置的高值覆盖时跳过
            if cost.synergy_rebate > 0.0:
                continue

            matched_count = 0
            for event in cost.triggers_ti_events:
                expected_tcs = cost_event_to_tc.get(event.event_type, [])
                if not expected_tcs:
                    continue
                # 注意：break 只跳出内层效果循环——每张其他卡最多计 1 次，多张卡可各计 1 次
                for other in iter_others(card, deck):
                    for _, o_full, _ in iter_effect_groups_full(other, ROW_MAIN):
                        tc_name = get_trigger_condition(o_full).name if hasattr(get_trigger_condition(o_full), "name") else ""
                        if tc_name in expected_tcs:
                            # 检查scope匹配
                            scope_match = True
                            if event.target_scope:
                                scope_match = any(
                                    sc.scope_type == "CARD_TYPE" and sc.value in ("MONSTER", "CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP", "ANY")
                                    for sc in event.target_scope
                                ) or True  # 若scope过于宽泛也计入
                            if scope_match:
                                matched_count += 1
                                break
            
            # 归一化synergy_rebate ∈ [0, REBATE_MAX]（0.40为最大rebate，即成本参与触发其他卡的最大折扣）
            # density: 触发密度
            density = min(matched_count / max(D_size, 1), REBATE_DENSITY_CAP)
            cost.synergy_rebate = min(density * REBATE_MAX * REBATE_DENSITY_SCALE, REBATE_MAX)


# ===== P52-ARCH-2: cost→TI桥接层 =====


def _calc_cost_synergy_bonus(card, deck):
    """补充7: SYN维度——C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分。

    P52-ARCH-1: 同时填充CostAtom.synergy_rebate（成本可触发D中其他卡的TI价值）。
    P52-ARCH-2: cost→TI桥接层。
    P54-FIX-2: 扩展为同时覆盖主动利用。

    spec §补充7 实现对照：
    - cost_matches_trigger → 检查cost原子是否能触发指定效果（含alternative_trigger和scope匹配）
    - get_effect_raw_value → 获取效果的原始ICP价值作为triggered_value
    - 传导率: 固定0.20（20%）
    - 聚合: clamp(bonus, 0.0, 3.0)
    """
    bonus = 0.0
    # P52-ARCH-1: 为每个cost原子计算并填充synergy_rebate
    _populate_cost_synergy_rebate(card, deck)

    # spec §补充7: 核心三重循环
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            # P52-ARCH-4: cost_as_effect_flag——"成本即价值"标记
            # TI匹配时cost权重≥effect权重
            cost_weight_boost = COST_AS_EFFECT_WEIGHT if cost.cost_as_effect_flag else 1.0
            for other, _, o_full, o_atoms in iter_other_groups_full(card, deck):
                # 使用cost_matches_trigger检查cost是否匹配X的触发条件
                if cost_matches_trigger(cost, o_full, o_atoms, other):
                    # X被触发效果的价值 × COST_CONDUCTION_RATE(20%)传导率
                    triggered_value = get_effect_raw_value(other, o_atoms)
                    # 字段协同加成（额外信号，不违反spec核心公式）
                    archetype_bonus = COST_ARCHETYPE_BONUS if card.carchetypes & other.carchetypes else 1.0
                    bonus += triggered_value * COST_CONDUCTION_RATE * cost_weight_boost * archetype_bonus

    # P54-FIX-2: 主动利用路径
    bonus += calculate_active_utilization_synergy(card, deck)

    # 聚合: clamp(bonus, 0.0, COST_BONUS_CAP) per spec §补充7
    return clamp(bonus, 0.0, COST_BONUS_CAP)


# ===== 补充7: cost_synergy_bonus 公开API =====


def calculate_cost_synergy_bonus(C: Card, D: List[Card]) -> float:
    """补充7: SYN维度——C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分

    Args:
        C: 目标卡（发起cost操作）
        D: 己方卡组

    Returns:
        协同加分 ∈ [0.0, 3.0]
    """
    return _calc_cost_synergy_bonus(C, D)


def _calc_pendulum_scale_synergy(card, deck):
    if not (card.ctype & TYPE_PENDULUM): return 0.0
    scale = card.cplevel
    plvls = []; osc = []
    for o in deck:
        if o.ctype & TYPE_PENDULUM:
            if o.clevel: plvls.extend([o.clevel]*3)
            if o.cname != card.cname: osc.append(o.cplevel)
    if not plvls: return 0.0
    mn = min(scale, min(osc, default=scale))
    mx = max(scale, max(osc, default=scale))
    cov = sum(1 for l in plvls if mn < l < mx)
    covr = cov/len(plvls) if plvls else 0
    cb = PEND_CROSS_SCALE_BONUS if any(s==13-scale for s in osc) else 0.0
    eb = PEND_EXTREME_BONUS if scale<=2 or scale>=11 else 0.0
    return min(covr*PEND_COVER_RATE+cb+eb, PEND_BONUS_CAP)


# ===== §5.1 卡组策略类型判定 =====
