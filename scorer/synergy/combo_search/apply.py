"""synergy/combo_search/apply.py — 操作描述→状态转换（§3.2 apply_move）。"""
from typing import Optional

from .state import GameState, _clone_state


def _extract_card_name_from_desc(desc: str) -> Optional[str]:
    """从操作描述中提取卡片名称"""
    if desc.startswith("通常召唤 "):
        return desc[len("通常召唤 "):]
    if desc.startswith("上级召唤 "):
        # 格式: "上级召唤 {card_name}（解放1只）"
        rest = desc[len("上级召唤 "):]
        idx = rest.find("（")
        return rest[:idx] if idx != -1 else rest
    # 格式: "{card_name} 从手卡自身特召" or "{card_name} 检索 ..."
    first_space = desc.find(" ")
    if first_space != -1:
        return desc[:first_space]
    return desc


def apply_move(state: GameState, desc: str, card_id: str, card_db=None) -> Optional[GameState]:
    """
    应用一个操作到游戏状态，返回新状态。
    无效操作返回None。
    spec §3.2 签名: apply_move(state, desc, card_id, card_db) -> Optional[GameState]
    """
    card_name = _extract_card_name_from_desc(desc)
    if not card_name:
        return None

    new_state = _clone_state(state)

    if desc.startswith("通常召唤"):
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            new_state.normal_summon_used = True
            return new_state
        return None

    if "自身特召" in desc or "从手卡自身特召" in desc:
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            return new_state
        return None

    if "从卡组特召" in desc:
        if card_name in new_state.hand:
            new_state.hand.remove(card_name)
            new_state.field.append(card_name)
            if new_state.deck:
                summoned = new_state.deck.pop(0)
                new_state.field.append(summoned)
            return new_state
        return None

    if "检索" in desc:
        if card_name not in new_state.hand:
            return None
        new_state.hand.remove(card_name)
        return new_state

    if "发动起动效果" in desc:
        if card_name in new_state.field:
            return new_state
        return None

    return None
