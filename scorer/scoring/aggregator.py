"""
scoring/aggregator.py v2 — 五维加权聚合 + 卡组总分 + Combo集成
"""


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
from database.card_db import CardDatabase


def score_card(card: Card, deck: List[Card],
               opponent_deck: Optional[List[Card]] = None,
               combo_search_result: Optional[ComboSearchResult] = None) -> dict:
    """
    综合评分入口。整合：
    - ICP独立计算（无跨卡依赖）
    - ACC依赖D上下文
    - SYN通过定点迭代收敛
    - MAT依赖对手卡组O
    - EFF依赖ICP_raw
    """
    # Step 1: 过滤SUMMON_RULE效果（spec: 清空其atoms以确保这些效果仅通过ISD贡献）
    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.SUMMON_RULE:
            effect.atoms = []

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
    syn = calculate_syn(card, deck, combo_paths=combo_search_result)
    # P52-ARCH-4: deck-aware cost_as_effect re-evaluation
    # _detect_cost_as_effect在ICP阶段已做保守估算（无deck），
    # 此处用deck进行精确的D中卡匹配，可在SYN之后覆盖标记
    from scoring.icp import _detect_cost_as_effect, apply_cost_as_effect_modifications
    _detect_cost_as_effect(card, deck)
    apply_cost_as_effect_modifications(card, deck)
    mat = calculate_mat(card, opponent_deck)
    # 计算ICP_raw（未缩放的原始值）供EFF使用
    icp_raw = icp / ICP_SCALE_FACTOR if icp is not None else 0.0
    eff = calculate_efficiency(card, icp_raw, deck)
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
        "D4_MAT": round(mat, 1) if mat is not None else None,
        "D5_EFF": round(eff, 1),
        "roles": roles, "archetypes": list(card.archetypes),
        "monster_type": card.monster_type.name if card.monster_type else card.card_type.name,
        "atk": card.atk, "def": card.def_value, "level": card.level,
    }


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


def score_all_cards_iteratively(
    deck_D: List[Card],
    opponent_deck_O: Optional[List[Card]] = None,
    card_db: Optional[CardDatabase] = None,
    max_iterations: int = 5,
    convergence_threshold: float = 0.01,
) -> Dict[str, dict]:
    """
    使用定点迭代求解所有卡的总评分。（spec §补充4 跨维度迭代收敛方案）

    第1轮：所有卡ICP独立计算，SYN用ICP(0)=中性值初始化
    第2轮：用第1轮的ICP更新SYN
    ...
    直到收敛或max_iterations。
    """
    # 第0轮：过滤SUMMON_RULE效果（spec对齐），再计算ICP和ACC
    for C in deck_D:
        for effect in C.effects:
            if effect.trigger_condition == TriggerCondition.SUMMON_RULE:
                effect.atoms = []

    icp_scores: Dict[str, float] = {}
    acc_scores: Dict[str, float] = {}
    for C in deck_D:
        icp_scores[C.name] = calculate_icp(C, deck_D)
        acc_scores[C.name] = calculate_acc(C, deck_D)

    # 初始化syn为0，由迭代计算实际值
    syn_scores: Dict[str, float] = {C.name: 0.0 for C in deck_D}

    all_iterations = []
    for iteration in range(max_iterations):
        max_change = 0.0
        new_syn_scores: Dict[str, float] = {}

        for C in deck_D:
            # 用当前已知的所有卡的ICP和SYN计算C的SYN
            new_syn = calculate_syn(C, deck_D, icp_scores=icp_scores, card_db=card_db)
            new_syn_scores[C.name] = new_syn

            change = abs(new_syn - syn_scores[C.name])
            if change > max_change:
                max_change = change

        syn_scores = new_syn_scores
        all_iterations.append({
            "iteration": iteration + 1,
            "max_change": round(max_change, 4),
            "syn_scores": {k: round(v, 2) for k, v in syn_scores.items()},
        })

        if max_change < convergence_threshold:
            break

    # 终轮：用收敛后的SYN计算MAT和EFF，聚合总分
    results: Dict[str, dict] = {}
    for C in deck_D:
        mat = calculate_mat(C, opponent_deck_O)
        icp_raw_val = icp_scores[C.name] / ICP_SCALE_FACTOR if icp_scores[C.name] is not None else 0.0
        eff = calculate_efficiency(C, icp_raw_val, deck_D)
        roles = classify_roles_full(C, deck_D)

        if mat is not None:
            weights = WEIGHTS_WITH_OPPONENT
            values = [icp_scores[C.name], acc_scores[C.name], syn_scores[C.name], mat, eff]
        else:
            weights = WEIGHTS_WITHOUT_OPPONENT
            values = [icp_scores[C.name], acc_scores[C.name], syn_scores[C.name], 5.0, eff]

        total = sum(w * v for w, v in zip(weights, values)) * 10

        results[C.name] = {
            "card_name": C.name,
            "total": round(min(total, 100), 1),
            "D1_ICP": round(icp_scores[C.name], 1),
            "D2_ACC": round(acc_scores[C.name], 1),
            "D3_SYN": round(syn_scores[C.name], 1),
            "D4_MAT": round(mat, 1) if mat is not None else None,
            "D5_EFF": round(eff, 1),
            "roles": list(roles),
            "iterations": len(all_iterations),
            "converged": max_change < convergence_threshold if all_iterations else False,
        }

    return results
