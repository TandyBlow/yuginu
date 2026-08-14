"""score_card — 由 aggregator.py 拆出"""


from model.card import Card
from typing import Dict, List, Optional
from probability_tables import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT, ICP_SCALE_FACTOR
from utils import clamp
from scoring.icp import calculate_icp
from scoring.acc import calculate_acc
from scoring.syn import calculate_syn, classify_roles_full
from scoring.mat import calculate_mat
from scoring.eff import calculate_efficiency
from database.card_db import CardDatabase, determine_monster_type

def score_card(card: Card, deck: List[Card],
               opponent_deck: Optional[List[Card]] = None) -> dict:
    """
    综合评分入口。整合：
    - ICP独立计算（无跨卡依赖）
    - ACC依赖D上下文
    - SYN通过定点迭代收敛
    - MAT依赖对手卡组O
    - EFF依赖ICP_raw
    """
    # 2026-08-13 迁移：原"过滤 SUMMON_RULE 清空 atoms"的 Step 1 删除——SUMMON_RULE
    # 已迁为声明原子（ceffects[0]），parser 不再生成 row1 SUMMON_RULE 效果，无需兜底。
    # Type 2 INHERENT_SUMMON 原子正常计分（不在此过滤）。

    # P56-FIX-1: 用D数据重新计算deckbuilding_availability和gameplay_availability
    from scoring.icp import (recompute_deckbuilding_availability_from_deck,
                             recompute_gameplay_availability_for_named_costs)
    recompute_deckbuilding_availability_from_deck(card, deck)
    recompute_gameplay_availability_for_named_costs(card)

    icp = calculate_icp(card, deck)
    # §5.9.3: 存储ICP到card，供calculate_loop_bonus等函数使用
    acc = calculate_acc(card, deck)
    syn = calculate_syn(card, deck)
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
