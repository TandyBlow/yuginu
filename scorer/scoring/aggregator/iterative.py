"""iterative — 由 aggregator.py 拆出"""

from model.card import Card, TriggerCondition, ROW_MAIN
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
        for effect in C.ceffects[ROW_MAIN]:
            if effect.trigger_condition == TriggerCondition.SUMMON_RULE:
                effect.atoms = []

    icp_scores: Dict[str, float] = {}
    acc_scores: Dict[str, float] = {}
    for C in deck_D:
        icp_scores[C.cname] = calculate_icp(C, deck_D)
        acc_scores[C.cname] = calculate_acc(C, deck_D)

    # 初始化syn为0，由迭代计算实际值
    syn_scores: Dict[str, float] = {C.cname: 0.0 for C in deck_D}

    all_iterations = []
    for iteration in range(max_iterations):
        max_change = 0.0
        new_syn_scores: Dict[str, float] = {}

        for C in deck_D:
            # 用当前已知的所有卡的ICP和SYN计算C的SYN
            new_syn = calculate_syn(C, deck_D, icp_scores=icp_scores, card_db=card_db)
            new_syn_scores[C.cname] = new_syn

            change = abs(new_syn - syn_scores[C.cname])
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
        icp_raw_val = icp_scores[C.cname] / ICP_SCALE_FACTOR if icp_scores[C.cname] is not None else 0.0
        eff = calculate_efficiency(C, icp_raw_val, deck_D)
        roles = classify_roles_full(C, deck_D)

        if mat is not None:
            weights = WEIGHTS_WITH_OPPONENT
            values = [icp_scores[C.cname], acc_scores[C.cname], syn_scores[C.cname], mat, eff]
        else:
            weights = WEIGHTS_WITHOUT_OPPONENT
            values = [icp_scores[C.cname], acc_scores[C.cname], syn_scores[C.cname], 5.0, eff]

        total = sum(w * v for w, v in zip(weights, values)) * 10

        results[C.cname] = {
            "card_name": C.cname,
            "total": round(min(total, 100), 1),
            "D1_ICP": round(icp_scores[C.cname], 1),
            "D2_ACC": round(acc_scores[C.cname], 1),
            "D3_SYN": round(syn_scores[C.cname], 1),
            "D4_MAT": round(mat, 1) if mat is not None else None,
            "D5_EFF": round(eff, 1),
            "roles": list(roles),
            "iterations": len(all_iterations),
            "converged": max_change < convergence_threshold if all_iterations else False,
        }

    return results
