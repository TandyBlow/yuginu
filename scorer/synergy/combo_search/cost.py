"""synergy/combo_search/cost.py — cost 支付判定与状态应用。"""
from typing import List

from model.card import CostAtom

from .state import GameState, _clone_state


def _apply_cost_to_state(state, costs):
    """发动效果后真的扣掉 cost 资源（TRIBUTE 送墓、DISCARD 丢手卡等）。
    返回修改后的 new_state。调用前已用 can_pay_cost 确认可付。"""
    new_state = _clone_state(state)
    for cost in costs:
        if cost.type in ("TRIBUTE", "TRIBUTE_SELF") and new_state.field:
            # 解放场上第一只怪送墓
            tribute_target = new_state.field.pop(0)
            new_state.gy.append(tribute_target)
        elif cost.type == "DISCARD" and new_state.hand:
            for _ in range(min(cost.quantity, len(new_state.hand))):
                discarded = new_state.hand.pop(0)
                new_state.gy.append(discarded)
        elif cost.type in ("SEND_FROM_FIELD_TO_GY", "COST_SEND_TO_GY") and new_state.field:
            target = new_state.field.pop(0)
            new_state.gy.append(target)
        elif cost.type in ("BANISH_FROM_GY", "BANISH_FROM_HAND"):
            if "GY" in cost.type and new_state.gy:
                new_state.gy.pop(0)
            elif "HAND" in cost.type and new_state.hand:
                new_state.hand.pop(0)
    return new_state


def can_pay_cost(state: GameState, costs: List[CostAtom]) -> bool:
    """检查当前状态是否满足发动cost"""
    for cost in costs:
        if cost.type == "DISCARD":
            if len(state.hand) < cost.quantity:
                return False
        elif cost.type == "TRIBUTE":
            if len(state.field) < cost.quantity:
                return False
        elif cost.type == "PAY_LP":
            # 支付LP总是可行的（假设LP足够）
            pass
        elif cost.type == "BANISH_FROM_GY":
            if len(state.gy) < cost.quantity:
                return False
        elif cost.type == "BANISH_FROM_HAND":
            if len(state.hand) < cost.quantity:
                return False
        elif cost.type == "SEND_FROM_FIELD_TO_GY":
            if len(state.field) + len(state.spell_trap_zone) < cost.quantity:
                return False
    return True
