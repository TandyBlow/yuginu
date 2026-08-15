from model.card import get_trigger_condition

"""_public — 由 moves.py 拆出"""


from database.card_db import TYPE_MONSTER
from typing import List, Tuple

from model.card import TriggerCondition, ROW_MAIN, iter_effect_groups_full, meta_value
from database.card_db import TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL
from ..atoms import has_atom_type
from ..classify import resolve_search_scope
from ..cost import can_pay_cost
from ..state import GameState

def generate_legal_moves(state: GameState, card_db=None) -> List[Tuple[str, str]]:
    """
    为给定状态生成合法的下一步操作。
    返回 (操作描述, 目标卡号) 的列表。
    （公开API，匹配spec §3.2 签名）
    """
    moves: List[Tuple[str, str]] = []

    for card_name in state.hand:
        # 从card_db获取解析后的卡片
        card = None
        if card_db is not None and hasattr(card_db, 'get_card_by_name'):
            card = card_db.get_card_by_name(card_name)
        if card is None:
            continue

        # 1. 通常召唤（如果未使用通召权）
        if not state.normal_summon_used and card.ctype & TYPE_MONSTER:
            if card.ctype & (TYPE_NORMAL | TYPE_EFFECT) \
                    and not (card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK | TYPE_RITUAL)):
                level = card.clevel or 0
                if level <= 4:
                    moves.append((f"通常召唤 {card_name}", str(card.cid)))
                elif level <= 6 and len(state.field) >= 1:
                    moves.append((f"上级召唤 {card_name}（解放1只）", str(card.cid)))
                elif level >= 7 and len(state.field) >= 2:
                    moves.append((f"上级召唤 {card_name}（解放2只）", str(card.cid)))

        # 2. 手卡发动效果
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            costs = meta_value(full, 'COSTS', [])
            # 2a. 从手卡自身特召（SS_SELF_FROM_HAND）
            if has_atom_type(atoms, "SS_SELF_FROM_HAND"):
                if can_pay_cost(state, costs):
                    moves.append((f"{card_name} 从手卡自身特召", str(card.cid)))

            # 2b. 手卡检索（SEARCH）
            if has_atom_type(atoms, "SEARCH") and get_trigger_condition(full) in (
                TriggerCondition.IGNITION_FROM_HAND,
                TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                TriggerCondition.ON_ANY,
            ):
                if can_pay_cost(state, costs):
                    target_cards = resolve_search_scope(atoms, card_db)
                    # 限制候选项最多5个
                    for i, target in enumerate(target_cards[:5]):
                        target_id = getattr(target, 'id', '0')
                        target_name = getattr(target, 'name', f'target_{i}')
                        moves.append((f"{card_name} 检索 {target_name}", str(target_id)))

        # 3. 启动连锁中的效果（场上怪兽的起动效果）
        for m, full, _ in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.IGNITION and card_name in state.field:
                if can_pay_cost(state, meta_value(full, 'COSTS', [])):
                    moves.append((f"{card_name} 发动起动效果", str(card.cid)))

    return moves
