"""
scoring/aggregator.py v2 — 五维加权聚合 + 卡组总分 + Combo集成
"""

from model.card import Card, TriggerCondition
from probability_tables import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT
from utils import clamp
from scoring.icp import calculate_icp
from scoring.acc import calculate_acc
from scoring.syn import calculate_syn, classify_roles_full
from scoring.mat import calculate_mat
from scoring.eff import calculate_efficiency
from synergy.combo_search import search_combos, combo_bonus_for_card


def score_card(card: Card, deck: list[Card],
               opponent_deck: list[Card] | None = None,
               combo_paths: list | None = None) -> dict:
    """对单张卡评分"""
    # P56-FIX-1: 用D数据重新计算deckbuilding_availability和gameplay_availability
    from scoring.icp import (recompute_deckbuilding_availability_from_deck,
                             recompute_gameplay_availability_for_named_costs)
    recompute_deckbuilding_availability_from_deck(card, deck)
    recompute_gameplay_availability_for_named_costs(card)

    icp = calculate_icp(card, deck)
    # §5.9.3: 存储ICP到card，供calculate_loop_bonus等函数使用
    card.icp = icp
    # P56-ARCH-3: 指名卡依赖度折扣
    from scoring.icp import named_card_dependency_score, scope_driven_named_card_requirement
    profiles = named_card_dependency_score(card, deck)
    if profiles:
        # 从profiles计算条件折扣因子：conditional / standalone 的均值
        ratios = [
            min(1.0, p.conditional_ICP / max(p.standalone_ICP, 0.1))
            for p in profiles
        ]
        dep_discount = sum(ratios) / max(len(ratios), 1)
        dep_discount = max(0.28, min(1.0, dep_discount))
        if dep_discount < 1.0:
            icp *= dep_discount
    # P56-FIX-4: scope驱动指名卡需求扣分
    scope_named_req = scope_driven_named_card_requirement(card, deck)
    icp -= scope_named_req.get('penalty', 0.0)
    acc = calculate_acc(card, deck)
    syn = calculate_syn(card, deck, combo_paths=combo_paths)
    # P52-ARCH-4: deck-aware cost_as_effect re-evaluation
    # _detect_cost_as_effect在ICP阶段已做保守估算（无deck），
    # 此处用deck进行精确的D中卡匹配，可在SYN之后覆盖标记
    from scoring.icp import _detect_cost_as_effect, apply_cost_as_effect_modifications
    _detect_cost_as_effect(card, deck)
    apply_cost_as_effect_modifications(card, deck)
    mat = calculate_mat(card, opponent_deck)
    eff = calculate_efficiency(card, deck)
    roles = classify_roles_full(card, deck)

    if mat is not None:
        weights = WEIGHTS_WITH_OPPONENT
        values = [icp, acc, syn, mat, eff]
    else:
        weights = WEIGHTS_WITHOUT_OPPONENT
        values = [icp, acc, syn, 5.0, eff]

    total = sum(w * v for w, v in zip(weights, values)) * 10

    return {
        "card_name": card.name, "card_id": card.id,
        "total": round(min(total, 100), 1),
        "D1_ICP": round(icp, 1), "D2_ACC": round(acc, 1),
        "D3_SYN": round(syn, 1),
        "D4_MAT": round(mat, 1) if mat is not None else "N/A",
        "D5_EFF": round(eff, 1),
        "roles": roles, "archetypes": list(card.archetypes),
        "monster_type": card.monster_type.name if card.monster_type else card.card_type.name,
        "atk": card.atk, "def": card.def_value, "level": card.level,
    }


def score_deck(deck: list[Card],
               opponent_decks: list[list[Card]] | None = None,
               enable_combo_search: bool = True) -> dict:
    """对整副卡组评分（含Combo发现）"""

    # 合并对手卡组
    combined_opp = None
    if opponent_decks:
        combined_opp = []
        for od in opponent_decks:
            combined_opp.extend(od)

    # Combo发现
    combo_paths = None
    combo_summary = None
    if enable_combo_search and len(deck) >= 10:
        combo_paths = search_combos(deck, max_depth=5, max_states=8000, sample_count=5)
        if combo_paths:
            depths = [len(p.actions) for p in combo_paths]
            boards = [p.end_board_score for p in combo_paths]
            combo_summary = {
                "paths_found": len(combo_paths),
                "avg_depth": sum(depths) / max(len(depths), 1),
                "max_depth": max(depths) if depths else 0,
                "best_endboard": max(boards) if boards else 0,
                "avg_consistency": sum(p.consistency for p in combo_paths) / max(len(combo_paths), 1),
                "top_actions": _extract_top_actions(combo_paths),
            }

    # 逐卡评分
    cards_results = []
    for card in deck:
        result = score_card(card, deck, combined_opp, combo_paths)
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

    result = {
        "deck_total": round(deck_total, 1),
        "card_count": n,
        "cards": cards_results,
        "avg_D1": round(avg_d1, 1), "avg_D2": round(avg_d2, 1),
        "avg_D3": round(avg_d3, 1), "avg_D4": avg_d4 if isinstance(avg_d4, str) else round(avg_d4, 1),
        "avg_D5": round(avg_d5, 1),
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


def _extract_top_actions(paths: list) -> list[str]:
    """从combo路径中提取最常见的操作"""
    from collections import Counter
    action_counter = Counter()
    for p in paths:
        for a in p.actions:
            action_counter[a] += 1
    return [a for a, _ in action_counter.most_common(5)]


def _infer_deck_type(deck: list[Card], cards: list[dict], roles: dict) -> str:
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
        if c.monster_type:
            extra_types[c.monster_type.name] = extra_types.get(c.monster_type.name, 0) + 1
    dominant = max(extra_types, key=extra_types.get) if extra_types else None
    if dominant == "SYNCHRO": types.append("同调")
    elif dominant == "XYZ": types.append("超量")
    elif dominant == "FUSION": types.append("融合")
    elif dominant == "LINK": types.append("链接")
    elif dominant == "RITUAL": types.append("仪式")

    # 按比例
    monster_ratio = sum(1 for c in deck if c.card_type.name == "MONSTER") / max(len(deck), 1)
    if monster_ratio > 0.7: types.append("重怪兽")
    elif monster_ratio < 0.4: types.append("重魔陷")

    return "·".join(types) if types else "混合型"
