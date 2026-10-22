"""score_card — 由 aggregator.py 拆出"""


from model.card import Card, ROW_MAIN, ROW_PENDULUM, iter_effect_groups_full, meta_value
from typing import Dict, List, Optional
from probability_tables import WEIGHTS_WITH_OPPONENT, WEIGHTS_WITHOUT_OPPONENT
from utils import clamp
from scoring.icp import (calculate_icp, icp_to_raw,
                         _detect_cost_as_effect, apply_cost_as_effect_modifications)
from scoring.acc import calculate_acc
from scoring.syn import calculate_syn, classify_roles_full
from scoring.mat import calculate_mat
from scoring.eff import calculate_efficiency
from database.card_db import CardDatabase, determine_monster_type

def _reset_mutable_cost_state(card: Card):
    """评估入口复位 P52-ARCH-4 可变状态：cost_as_effect_flag 与 synergy_rebate。

    两者在管线中"只置位/只增不减"（detect 只设 True，apply 只取 max，
    syn 的 populate 跳过非零 rebate）。Card 对象在 GA 中跨候选卡组复用，
    不复位则上一副卡组的检测结论会污染下一副的 ICP/SYN/EFF 分数
    （实测同一张卡换卡组语境 EFF 可漂移 ±4）。
    复位后，当次评估的标记由 ICP 阶段的 detect+apply 按当前 D 重新建立。
    """
    card.cost_as_effect_flag = False
    for row in (ROW_MAIN, ROW_PENDULUM):
        for _, full, _ in iter_effect_groups_full(card, row):
            for cost in meta_value(full, 'COSTS', []):
                cost.cost_as_effect_flag = False
                cost.synergy_rebate = 0.0

def score_card(card: Card, deck: List[Card],
               opponent_deck: Optional[List[Card]] = None,
               ctx=None) -> dict:
    """
    综合评分入口。整合：
    - ICP独立计算（无跨卡依赖）
    - ACC依赖D上下文
    - SYN单遍计算（无迭代收敛；原iterative入口2026-10-02删除，全仓库无调用者）
    - MAT依赖对手卡组O
    - EFF依赖ICP_raw
    """
    # 2026-08-13 迁移：原"过滤 SUMMON_RULE 清空 atoms"的 Step 1 删除——SUMMON_RULE
    # 已迁为声明原子（ceffects[0]），parser 不再生成 row1 SUMMON_RULE 效果，无需兜底。
    # Type 2 INHERENT_SUMMON 原子正常计分（不在此过滤）。

    _reset_mutable_cost_state(card)
    icp = calculate_icp(card, deck)
    # §5.9.3: 存储ICP到card，供calculate_loop_bonus等函数使用
    acc = calculate_acc(card, deck, ctx)
    syn = calculate_syn(card, deck)
    # P52-ARCH-4: deck-aware cost_as_effect 重估。
    # ICP 阶段（_core.py 尾部）已用 deck 做过同样的 detect+apply，此处为 SYN 之后
    # 的重复执行（同 deck 下结果等价，属冗余兜底）；EFF 的 cost 惩罚消费其结果。
    _detect_cost_as_effect(card, deck)
    apply_cost_as_effect_modifications(card, deck)
    mat = calculate_mat(card, opponent_deck)
    # EFF 分子用未缩放 ICP raw(icp_to_raw 是唯一转换入口,勿内联同式)
    icp_raw = icp_to_raw(icp)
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
