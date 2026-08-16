"""_deck_named — 从卡组除外指定卡名cost提取（P50-FIX-8）。"""

import re
from model.card import CostAtom, ScopeCondition


def extract_deck_named_cost(text):
    """P50-FIX-8: 从卡组除外指定卡名。

    "从卡组把1张「XX」除外" / "从自己卡组把1张「XX」除外"
    区别于COST_BANISH_DECK_TOP（里侧随机除外→-1.5），指定卡名的表侧除外是确定性永久损失→-3.5。
    返回 (CostAtom|None, has_flag)。
    """
    m = re.search(r'从(?:自己)?卡组把(\d+)张?「([^」]+)」除外', text)
    if not m:
        return None, False
    qty = int(m.group(1))
    card_name = m.group(2)
    cost = CostAtom(
        type="COST_BANISH_FROM_DECK_NAMED", quantity=qty,
        scope=ScopeCondition(scope_type="EXACT_NAME", value=card_name),
        source_location="DECK",  # 从卡组除外
        availability_factor=0.80,
        condition_rarity_penalty=0.40,
        deckbuilding_availability=0.33,
        gameplay_availability=0.80,
    )
    return cost, True
