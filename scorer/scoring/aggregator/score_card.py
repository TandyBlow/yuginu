from model.card import get_trigger_condition

"""score_card — 由 aggregator.py 拆出"""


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
from database.card_db import CardDatabase, determine_monster_type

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
    # Step 1: 过滤 SUMMON_RULE（Type 1 纯限制声明）效果——清空 atoms 确保其不进原子打分。
    # 2026-08-11 Type1/Type2 拆分后：Type 2（INHERENT_SUMMON 固有自召）原子的保留计分，
    # 此处只兜底 Type 1 残余 SUMMON_RULE，不碰 INHERENT_SUMMON。
    for effect in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(effect) == TriggerCondition.SUMMON_RULE:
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
        "card_name": card.cname, "card_id": card.cid,
        "total": round(min(total, 100), 1),
        "D1_ICP": round(icp, 1), "D2_ACC": round(acc, 1),
        "D3_SYN": round(syn, 1),
        "D4_MAT": round(mat, 1) if mat is not None else None,
        "D5_EFF": round(eff, 1),
        "roles": roles, "archetypes": list(card.carchetypes),
        "monster_type": determine_monster_type(card.ctype) or card.card_type_name,
        "atk": card.catk, "def": card.def_value, "level": card.clevel,
    }
