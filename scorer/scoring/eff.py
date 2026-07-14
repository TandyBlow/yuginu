"""
scoring/eff.py — D₅ 性价比 (Efficiency)
衡量卡片收益与成本的比值。

EFF = ICP_raw / (显式cost + 隐性cost)
"""

from model.card import Card, CardType, MonsterType
from utils import clamp, converge_factor_for_threshold


def calculate_efficiency(card: Card, deck: list[Card] | None = None) -> float:
    """计算D₅ EFF (0~10)
    P53-ARCH-6-SPEC: availability_factor作为概率折扣直接乘（spec §3.4.5）
    cost_actual = cost_effective × availability_factor
    P52-ARCH-4: deck参数用于cost_as_effect_flag检测传递
    P56-FIX-4: EFF分母纳入named_card_slot_cost（卡位机会成本）
    """
    
    # P56-FIX-4: 计算指名卡卡位机会成本
    named_card_slot_cost = 0.0
    if deck is not None:
        from scoring.icp import scope_driven_named_card_requirement
        scope_named_req = scope_driven_named_card_requirement(card, deck)
        named_card_slot_cost = scope_named_req.get('slot_cost', 0.0)
    
    # 总的显式cost
    total_cost = 0.0
    
    all_effects = list(card.effects) + list(card.pendulum_effects)
    for eff in all_effects:
        for cost in eff.costs:
            cost_weights = {
                "COST_TRIBUTE": 1.5, "COST_DISCARD": 1.0,
                "COST_SEND_TO_GY": 1.0, "COST_BANISH": 1.5,
                "COST_LP": 0.0005,  # 每1 LP = 0.0005（与icp.py的COST_LP -0.0005绝对值一致）
                "COST_DETACH_XYZ_MATERIAL": 0.8,
                "COST_DETACH_XYZ_MATERIAL_MULTI": 1.2,
                "COST_RETURN_TO_HAND": 1.2,
                "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": 2.0,
                # P52-FIX-5: 完整cost类型覆盖（与icp.py _calculate_cost_penalty保持一致）
                "COST_BANISH_FROM_HAND": 1.8, "COST_TRIBUTE_SELF": 1.0,
                "COST_DESTROY_OWN": 1.2, "COST_REMOVE_COUNTERS": 0.3,
                "COST_BANISH_SELF": 2.0,
                "COST_BANISH_SELF_FROM_FIELD": 3.0,  # 从场上除外（活跃资源损失）
                "COST_BANISH_SELF_FROM_GY": 1.5,     # 从墓地除外（死资源→机会成本低）
                "COST_TRIBUTE_THRESHOLD": 2.0,        # 每单位期望解放
                "COST_BANISH_FROM_DECK_NAMED": 3.5,
                "COST_SELF_LP_HALF": 4.0,             # 基本分变成一半
                "COST_SEND_SELF_TO_GY_FROM_HAND": 2.0,
            }
            raw_cost = cost_weights.get(cost.type, 0.5) * cost.quantity
            # P52-ARCH-1: cost_effective（含condition_rarity和synergy_rebate修正）
            cost_effective = raw_cost * (1.0 + cost.condition_rarity_penalty) * (1.0 - min(cost.synergy_rebate, 0.40))
            # P52-ARCH-4: cost_as_effect_flag——"成本即价值"标记
            if cost.cost_as_effect_flag:
                cost_effective *= card.eff_conditional_cost_discount  # cost=主要战略产出→惩罚大幅降低（默认1.0, 标记后0.50）
            # P56-FIX-1: deckbuilding_availability/gameplay_availability分层
            cost_effective *= max(cost.deckbuilding_availability, 0.1) * max(cost.gameplay_availability, 0.05)
            # P53-ARCH-6: 阈值收敛cost
            if cost.threshold_converge is not None:
                tc = cost.threshold_converge
                cost_effective *= tc.N_expected  # 期望解放数量倍乘
                # P53-ARCH-6-SPEC: converge_factor 收敛难度修正
                cost_effective *= converge_factor_for_threshold(tc.threshold_value)
            # P52-FIX-1: COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY细粒度修正
            if cost.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
                for sc in cost.scope_constraints:
                    if sc.scope_type == "BATTLE_POSITION" and sc.value == "FACEUP":
                        cost_effective *= 1.15
                    if sc.scope_type == "CARD_TYPE" and sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                        cost_effective *= 1.12
            # P50-FIX-8: COST_BANISH_FROM_DECK_NAMED确定性损失
            if cost.type == "COST_BANISH_FROM_DECK_NAMED":
                if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                    cost_effective *= 1.25  # 额外确定性损失惩罚
            # P53-ARCH-6-SPEC: availability_factor作为概率折扣直接乘（spec §3.4.5）
            # cost_actual = cost_effective × availability_factor
            # deckbuilding_av×gameplay_av已在P56-FIX-1中作为乘法应用，此处不再重复
            # 移除P52-FIX-5的惩罚加法模型，对齐spec的概率折扣模型
            total_cost += cost_effective
    
    # 隐性cost：通召权消耗
    # spec §4.1.1 (line 8272): requires_normal_summon=False → 不计通召权占用
    # IGNITION_FROM_HAND 或 SS_SELF_FROM_HAND(手卡自跳) 的卡片不消耗通召权
    if not card.requires_normal_summon:
        implicit_cost = 0.0
    elif card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        implicit_cost = 0.5  # 一次通召权的隐性成本
    elif card.card_type == CardType.MONSTER and card.level and card.level >= 5:
        implicit_cost = 2.0  # 上级召唤隐性成本
    else:
        implicit_cost = 0.0
    
    # P47-SYSFIX-GAP18: 额外卡组出场成本计入EFF分母
    if card.card_type == CardType.MONSTER and card.monster_type in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        # 素材消耗的隐性成本（至少2张素材 → 等价于2张手卡资源的投入）
        extra_deck_cost = 2.5  # 基础：2张素材≈2.5手卡资源
        # 额外卡组卡位机会成本
        extra_deck_cost += 0.3  # 1/15额外卡组位的占用
        implicit_cost += extra_deck_cost
    
    total_cost += implicit_cost
    
    # P56-FIX-4: 指名卡卡位机会成本加入EFF分母
    total_cost += named_card_slot_cost

    # §4.3.0.1 / P54-FIX-1: 自肃构筑机会成本加入EFF分母
    # 反映"带这张卡→不能带某些强力泛用卡→EFF降低"
    if deck is not None and card.effects:
        # 使用延迟导入避免与acc.py的循环依赖（acc.py已导入eff）
        from scoring.acc import _calculate_lock_opportunity_cost
        total_cost += _calculate_lock_opportunity_cost(card, deck)

    # 收益：ICP raw（未缩放到0~10前的值）
    icp_raw = _calculate_icp_raw(card, deck)
    
    if total_cost < 0.5:
        total_cost = 0.5  # 最低成本
    
    efficiency = icp_raw / total_cost
    # 映射到 0~10
    eff = min(efficiency * 2.0, 10)
    
    return round(clamp(eff, 0, 10), 1)


def _calculate_icp_raw(card: Card, deck: list[Card] | None = None) -> float:
    """计算未缩放的ICP raw值
    
    通过ICP_SCALE_FACTOR反推calculate_icp的原始值，
    用于EFF分母中的收益计算，与calculate_icp保持完全一致的组件覆盖。
    """
    from scoring.icp import calculate_icp
    from probability_tables import ICP_SCALE_FACTOR
    icp = calculate_icp(card, deck)
    return max(icp / ICP_SCALE_FACTOR, 0.5)
