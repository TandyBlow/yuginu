"""_search_main — 由 acc.py 拆出"""


from typing import List, Optional
from model.card import Card, ROW_PENDULUM, iter_effect_groups_full
from database.card_db import TYPE_MONSTER, TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_PENDULUM
from utils import clamp
from scoring.isd_extensions import calculate_extra_deck_accessibility
from ._search_chain import check_search_chain_feasibility
from ._deck_ctx import DeckContext

def _calculate_searchability(card: Card, deck: List[Card], ctx: Optional[DeckContext] = None) -> float:
    """检索可达性 — 主卡组怪兽检索逻辑 + 额外卡组怪兽EDA集成

    主卡组怪兽检索逻辑（spec §4.2 lines 9115-9126）：
    - 精确检索上手（SEARCH原子，scope匹配C）→ raw +2.0
    - 直接从卡组特殊召唤（SS_FROM_DECK原子，scope匹配C）→ raw +3.0
    - 堆墓（MILL原子，scope匹配C）→ raw +0.5（需后续苏生，价值打折）
    - SEARCH_ACC标准化：min(10, raw_searchability / (deck_size / 40) × 5)（spec §4.2）
    
    额外卡组怪兽（§4.2 EDA集成）：
    - 若C是额外卡组怪兽 → SEARCH_ACC = max(主卡组检索结果, EDA标准化值)
    - 例外：PENDULUM且可同时作为怪兽和灵摆刻度 → 取两者较高值
    
    P45-GAP-5: SEARCH_ACC卡片类型scope精确匹配（spec line 9047-9058）
    当某卡的检索scope限定为特定卡片类型时，SEARCH_ACC在匹配时
    需检查目标卡片C的card_type是否在scope允许的范围内。
    """
    # ===== 主卡组检索逻辑（raw counts → SEARCH_ACC标准化公式） =====
    # 性能：检索原子扫描由 DeckContext 一次性前置（O(N²)→O(N)），累加顺序不变
    if ctx is None:
        ctx = DeckContext(deck)
    searchability, ss_from_deck_score, mill_score = ctx.search_raw(card)
    count_in_D = ctx.count_by_name.get(card.cname, 0)

    raw_searchability = searchability + ss_from_deck_score + mill_score
    deck_size = max(len(deck), 1)
    # SEARCH_ACC标准化公式：min(10, searchability / (deck_size / 40) × 5)（spec §4.2）
    main_deck_search = min(10.0, raw_searchability / (deck_size / 40.0) * 5.0)

    # ===== 额外卡组怪兽EDA集成 =====
    is_extra_monster = (
        card.ctype & TYPE_MONSTER
        and card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)
    )
    is_pendulum = card.ctype & TYPE_PENDULUM
    has_pendulum_scale = (
        is_pendulum
        and any(True for _ in iter_effect_groups_full(card, ROW_PENDULUM))
    )

    if is_extra_monster or (is_pendulum and has_pendulum_scale):
        # 额外卡组怪兽：SEARCH_ACC = max(主卡组检索结果, EDA)
        # Pendulum例外：取怪兽路径与灵摆刻度路径较高值
        # EDA标准化公式：min(10, EDA / (deck_size / 40) × 5)
        eda = calculate_extra_deck_accessibility(card, deck)
        eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
        result = max(main_deck_search, eda_normalized)
    else:
        result = main_deck_search

    # SEARCH 边际价值递减：若C在D中已出现>=3次（通常已下满），检索边际价值降低
    if count_in_D >= 3:
        result *= 0.7  # 已经下满，检索的边际价值降低

    # 检索链路可行性检查（P17修复）
    chain_valid, chain_reasons = check_search_chain_feasibility(card, deck)
    if not chain_valid:
        # 循环死锁 → SEARCH_ACC 归零
        result = 0.0
    elif any('ISD' in r for r in chain_reasons):
        # 检索器自身难出 → 检索价值减半
        result *= 0.5

    return clamp(result, 0, 10)
