"""_cost_as_effect — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List, Optional

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups_full, meta_value,
)



def apply_cost_as_effect_modifications(card: Card, deck: Optional[List[Card]] = None):
    """P52-ARCH-4: 当C被标记为cost_as_effect时，抬升cost的synergy_rebate。

    应在_detect_cost_as_effect之后调用。

    === 唯一生效项：cost synergy_rebate提升至≥0.80 ===
        理由：cost=主要价值产出→"成本"的经济意义反转，cost实际是"投资"而非"损失"。
        消费方：EFF 的 _calculate_cost_penalty（flag 下 rebate_cap=1.0，
        ≥0.80 的 rebate 完整生效）。
        原"变更2 cost权重 / 变更4 EFF折扣"自引入起无任何消费方，2026-10-02 删除；
        R21 SacrificeOutlet 由 _roles_material 按 cost 类型自判，不经此处。
    """
    if not card.cost_as_effect_flag:
        return

    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.synergy_rebate:
                cost.synergy_rebate = max(0.80, cost.synergy_rebate)


# ===== P56-FIX-4: scope_driven_named_card_requirement =====
