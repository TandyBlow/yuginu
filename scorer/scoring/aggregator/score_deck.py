"""score_deck — 由 aggregator.py 拆出"""

from model.card import Card, TriggerCondition
from typing import Dict, List, Optional
from probability_tables import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT, ICP_SCALE_FACTOR
from utils import clamp
from scoring.icp import calculate_icp
from scoring.acc import calculate_acc
from scoring.syn import calculate_syn, classify_roles_full
from scoring.mat import calculate_mat
from scoring.eff import calculate_efficiency
from synergy.combo_search import search_combos, combo_bonus_for_card, ComboSearchResult
from database.card_db import CardDatabase, determine_monster_type
from .score_card import score_card

def score_deck(deck: List[Card],
               opponent_decks: Optional[List[List[Card]]] = None,
               enable_combo_search: bool = True) -> dict:
    """对整副卡组评分（含Combo发现）"""

    # 合并对手卡组
    combined_opp = None
    if opponent_decks:
        combined_opp = []
        for od in opponent_decks:
            combined_opp.extend(od)

    # Combo发现
    combo_search_result = None
    combo_summary = None
    if enable_combo_search and len(deck) >= 10:
        result = search_combos(deck, max_depth=8, max_states=8000, starter_ratio=0.6)
        combo_search_result = result if result else None
        if combo_search_result and combo_search_result.paths:
            depths = [len(p.actions) for p in combo_search_result.paths]
            boards = [p.end_board_score for p in combo_search_result.paths]
            combo_summary = {
                "paths_found": len(combo_search_result.paths),
                "avg_depth": sum(depths) / max(len(depths), 1),
                "max_depth": max(depths) if depths else 0,
                "best_endboard": max(boards) if boards else 0,
                "avg_consistency": sum(p.consistency for p in combo_search_result.paths) / max(len(combo_search_result.paths), 1),
                "top_actions": _extract_top_actions(combo_search_result.paths),
                "states_explored": result.states_explored if result else 0,
                "timeout_reached": result.timeout_reached if result else False,
                "max_depth_reached": result.max_depth_reached if result else 0,
            }

    # 逐卡评分
    cards_results = []
    for card in deck:
        result = score_card(card, deck, combined_opp, combo_search_result)
        cards_results.append(result)

    # 统计
    n = max(len(cards_results), 1)
    deck_total = sum(r["total"] for r in cards_results) / n
    avg_d1 = sum(r["D1_ICP"] for r in cards_results) / n
    avg_d2 = sum(r["D2_ACC"] for r in cards_results) / n
    avg_d3 = sum(r["D3_SYN"] for r in cards_results) / n
    avg_d5 = sum(r["D5_EFF"] for r in cards_results) / n

    mat_vals = [r["D4_MAT"] for r in cards_results if isinstance(r["D4_MAT"], (int, float))]
    avg_d4 = sum(mat_vals) / max(len(mat_vals), 1) if mat_vals else "N/A"

    # 角色分布
    role_dist = {}
    for r in cards_results:
        for role in r["roles"]:
            role_dist[role] = role_dist.get(role, 0) + 1

    # 排序
    cards_results.sort(key=lambda x: x["total"], reverse=True)

    # D6 coherence 已移除——卡组级评价由 SYN（基于 combo_search）承担
    deck_total_raw = deck_total

    result = {
        "deck_total": round(deck_total, 1),
        "deck_total_raw": round(deck_total_raw, 1),
        "card_count": n,
        "cards": cards_results,
        "avg_D1": round(avg_d1, 1), "avg_D2": round(avg_d2, 1),
        "avg_D3": round(avg_d3, 1), "avg_D4": avg_d4 if isinstance(avg_d4, str) else round(avg_d4, 1),
        "avg_D5": round(avg_d5, 1),
        "avg_D6": 10.0,
        "coherence_multiplier": 1.0,
        "coherence_details": {},
        "role_distribution": role_dist,
    }
    if combo_summary:
        result["combo_summary"] = combo_summary

    # §9: 边界验证
    from synergy.boundary_check import validate_boundary_coverage
    boundary = validate_boundary_coverage(deck)
    result["boundary_coverage"] = boundary
    if boundary.get("unhandled_cards"):
        result["validation_warnings"] = len(boundary["unhandled_cards"])

    # 卡组类型推断
    result["deck_type"] = _infer_deck_type(deck, cards_results, role_dist)

    return result


def _extract_top_actions(paths: list) -> List[str]:
    """从combo路径中提取最常见的操作"""
    from collections import Counter
    action_counter = Counter()
    for p in paths:
        for a in p.actions:
            action_counter[a] += 1
    return [a for a, _ in action_counter.most_common(5)]


def _infer_deck_type(deck: List[Card], cards: List[dict], roles: dict) -> str:
    """推断卡组类型"""
    types = []

    # 按角色分布
    if roles.get("EndBoard", 0) >= 3:
        types.append("控制型")
    if roles.get("Starter", 0) >= 3:
        types.append("展开型")
    if roles.get("BoardBreaker", 0) >= 3:
        types.append("解场型")
    if roles.get("Handtrap", 0) >= 4:
        types.append("手坑重")

    # 按额外卡组
    extra_types = {}
    for c in deck:
        mt = determine_monster_type(c.card_type)
        if mt:
            extra_types[mt] = extra_types.get(mt, 0) + 1
    dominant = max(extra_types, key=extra_types.get) if extra_types else None
    if dominant == "SYNCHRO": types.append("同调")
    elif dominant == "XYZ": types.append("超量")
    elif dominant == "FUSION": types.append("融合")
    elif dominant == "LINK": types.append("链接")
    elif dominant == "RITUAL": types.append("仪式")

    # 按比例
    monster_ratio = sum(1 for c in deck if c.card_type_name == "MONSTER") / max(len(deck), 1)
    if monster_ratio > 0.7: types.append("重怪兽")
    elif monster_ratio < 0.4: types.append("重魔陷")

    return "·".join(types) if types else "混合型"
