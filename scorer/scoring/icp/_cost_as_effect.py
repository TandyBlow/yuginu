"""_cost_as_effect — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List, Optional

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups_full, meta_value,
)



def apply_cost_as_effect_modifications(card: Card, deck: Optional[List[Card]] = None):
    """P52-ARCH-4: 当C被标记为cost_as_effect_type时，对评分管线的多处修改。

    应在_detect_cost_as_effect之后调用。

    === 变更1：cost synergy_rebate提升至0.8~1.0 ===
        理由：cost=主要价值产出→"成本"的经济意义反转，
        cost实际是"投资"而非"损失"
    === 变更2：TI匹配时cost权重 ≥ effect权重 ===
        TI_score = effect_TI × 0.3 + cost_TI × 0.7（反转权重）
    === 变更3：角色分类优先→R21 SacrificeOutlet ===
        自动跳过R1~R20角色匹配，直接分配到R21
    === 变更4：EFF中的conditional_cost_penalty降低 ===
        理由：cost即是目的→条件性惩罚中的"无法支付=价值损失"逻辑
        变为"支付成本=兑现价值"→条件可实现性已反映在cost_TI中
    """
    if not card.cost_as_effect_flag:
        return

    # 变更1：cost synergy_rebate提升至0.8~1.0
    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.synergy_rebate:
                cost.synergy_rebate = max(0.80, cost.synergy_rebate)

    # 变更2：TI匹配时cost权重 ≥ effect权重
    card.cost_ti_weight = 0.70
    card.effect_ti_weight = 0.30

    # 变更4：EFF中的conditional_cost_penalty降低
    card.eff_conditional_cost_discount = 0.50


# ===== P56-FIX-4: scope_driven_named_card_requirement =====
