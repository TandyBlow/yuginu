"""_search_main — 由 acc.py 拆出"""


from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Set, Tuple
from model.card import Card, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock, ROW_MAIN, ROW_PENDULUM, iter_effect_groups, iter_effect_groups_full
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_PENDULUM
from utils import clamp
import re
from ._search_util import _search_cn_card_type_matches, _search_scope_allows_card_type, _search_scope_matches_card
from ._search_chain import check_search_chain_feasibility
from scoring.isd_extensions import calculate_extra_deck_accessibility
from ._isd_small_a import has_self_ss

def _calculate_searchability(card: Card, deck: List[Card]) -> float:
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
    card_type_name = card.card_type_name  # "MONSTER" / "SPELL" / "TRAP"
    CARD_TYPES = {"MONSTER", "SPELL", "TRAP"}

    def _cn_card_type_matches(scope_value: str) -> bool:
        return _search_cn_card_type_matches(card_type_name, scope_value)

    def _scope_allows_card_type(scopes_groups) -> bool:
        return _search_scope_allows_card_type(card_type_name, scopes_groups)

    def _scope_matches_card(atom_scopes_groups) -> bool:
        return _search_scope_matches_card(card, card_type_name, atom_scopes_groups)

    # ===== 主卡组检索逻辑（raw counts → SEARCH_ACC标准化公式） =====
    searchability = 0
    ss_from_deck_score = 0
    mill_score = 0

    for other in deck:
        if other.cname == card.cname:
            continue
        for m, atoms in iter_effect_groups(other, ROW_MAIN):
            for atom in atoms:
                if atom.type is None:
                    continue
                if not _scope_allows_card_type(atom.scopes_groups):
                    continue
                # 精确检索上手（raw count）
                if atom.type.startswith("SEARCH"):
                    if _scope_matches_card(atom.scopes_groups):
                        searchability += 2.0
                # 从卡组特殊召唤（raw count）
                if atom.type in ("SS_FROM_DECK", "SS_SELF_FROM_DECK"):
                    if _scope_matches_card(atom.scopes_groups):
                        ss_from_deck_score += 3.0
                # 从卡组送去墓地（raw count）
                if atom.type.startswith("MILL") or atom.type == "SEND_TO_GY":
                    if 'DECK' in (atom.source_locations or set()):
                        if _scope_matches_card(atom.scopes_groups):
                            mill_score += 0.5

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

    if is_extra_monster:
        from scoring.isd_extensions import calculate_extra_deck_accessibility
        eda = calculate_extra_deck_accessibility(card, deck)
        deck_size = max(len(deck), 1)
        # EDA标准化公式：min(10, EDA / (deck_size / 40) × 5)
        eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
        # 额外卡组怪兽：SEARCH_ACC = max(主卡组检索结果, EDA)
        result = max(main_deck_search, eda_normalized)
    elif is_pendulum and has_pendulum_scale:
        # Pendulum例外：取怪兽路径与灵摆刻度路径较高值
        from scoring.isd_extensions import calculate_extra_deck_accessibility
        eda = calculate_extra_deck_accessibility(card, deck)
        deck_size = max(len(deck), 1)
        eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
        result = max(main_deck_search, eda_normalized)
    else:
        result = main_deck_search

    # SEARCH 边际价值递减：若C在D中已出现>=3次（通常已下满），检索边际价值降低
    count_in_D = sum(1 for c in deck if c.cname == card.cname)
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

    # P23-G6: SEARCH_ACC增强 —— 间接检索增益
    # 若卡 searcher 能检索 C（当前卡），且 C→B 有 reference_graph 边，则 B 间接获得检索可达性
    for searcher in deck:
        if searcher.cname == card.cname:
            continue
        can_search_C = False
        for m, atoms in iter_effect_groups(searcher, ROW_MAIN):
            for atom in atoms:
                if atom.type and atom.type.startswith("SEARCH"):
                    if atom.scopes_groups:
                        for sg in atom.scopes_groups:
                            for s in sg:
                                st = getattr(s, 'scope_type', '')
                                sv = getattr(s, 'value', '')
                                if st == 'EXACT_NAME' and sv == card.cname:
                                    can_search_C = True
                                    break
        if can_search_C:
            # 遍历 C 的 reference_graph 边
            ref_edges = getattr(card, 'reference_graph_edges', None) or []
            for edge in ref_edges:
                if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                    target_name = edge[0]
                    target_card = next(
                        (X for X in deck if X.cname == target_name),
                        None
                    )
                    if target_card is not None and target_card.cname != card.cname:
                        target_card.indirect_searchability += 0.5  # 间接检索增益

    # 将本卡的 indirect_searchability 加入 SEARCH_ACC
    if getattr(card, 'indirect_searchability', 0.0):
        result = min(10.0, result + card.indirect_searchability)

    return clamp(result, 0, 10)
