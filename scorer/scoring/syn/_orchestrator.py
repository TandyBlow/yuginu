"""_orchestrator — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)
from database.card_db import TYPE_LINK
from utils import clamp


from ._ti import _calc_ti
from ._to import _calc_to
from ._ns import _calc_ns
from ._role_score_core import _calc_role_score
from ._trait_core import _calc_trait_synergy
from ._synergy_asymmetry import calculate_synergy_asymmetry
from ._cost_synergy import _calc_cost_synergy_bonus, _calc_pendulum_scale_synergy

def calculate_syn(card, deck, icp_scores=None, combo_paths=None, card_db=None):
    """计算D3 SYN (0~10)"""
    if icp_scores is None:
        icp_scores = {}

    ti = _calc_ti(card, deck)
    to = _calc_to(card, deck)
    ns = _calc_ns(card, deck)
    role_score = _calc_role_score(card, deck)
    raw_trait_syn = _calc_trait_synergy(card, deck, card_db=card_db)
    # P51-ARCH-5: 字段协同不对称修正
    asymmetry_mult = calculate_synergy_asymmetry(card, deck)
    trait_synergy = raw_trait_syn * asymmetry_mult
    cost_bonus = _calc_cost_synergy_bonus(card, deck)
    pendulum_scale_bonus = _calc_pendulum_scale_synergy(card, deck)

    # P54-ARCH-1: 元效果协同（§2.3.2.5→§5.10 meta_effect_synergy）
    # C的元效果赋予X属性→X的价值提升反映为C→X的TO（触发出）贡献
    from scoring.icp import _calc_meta_effect_synergy
    meta_synergy_bonus = _calc_meta_effect_synergy(card, deck)

    from synergy.causal_chain import calculate_chain_bonus
    chain_bonus = calculate_chain_bonus(card, deck, max_depth=3)

    combo_bonus = 0.0
    if combo_paths:
        from synergy.combo_search import combo_bonus_for_card
        # combo_paths is a ComboSearchResult object
        combo_bonus = combo_bonus_for_card(card.cname, combo_paths)

    # P28-ISSUE-5: 链接箭头自我利用自协同 bonus（§5.7 SYN聚合公式）
    # 若 card 是链接怪兽且有 link_arrows，且某个 Effect 使用了 SPATIAL=LINKED_ZONE
    # → 该效果利用了 card 自己创造的链接区域，形成"自协同"（self synergy）
    self_link_zone_synergy = 0.0
    if card.ctype & TYPE_LINK and card.carrows:
        for eff in card.ceffects[ROW_MAIN]:
            # 每效果最多 +0.2（§5.7 spec：上限 0.2，避免多效果重复叠加过高）
            eff_bonus = 0.0
            for atom in eff.atoms:
                if atom.scopes_groups:
                    has_linked_zone = any(
                        sc.scope_type == "SPATIAL" and sc.value == "LINKED_ZONE"
                        for sg in atom.scopes_groups
                        for sc in sg
                    )
                    if has_linked_zone:
                        arrow_count = len(card.carrows)
                        eff_bonus += 0.2 * min(arrow_count / 3.0, 1.0)
            self_link_zone_synergy += min(eff_bonus, 0.2)  # per-effect cap at 0.2

    # === §5.7 SYN聚合公式：TI/TO/NS归一化到[0,3] ===
    # P54-FIX: TI/TO 改用全局 sigmoid 归一化（替换组内 min-max）
    # min-max 在卡组有 outlier 时压缩其他所有卡的归一化值——
    # 能玩 raw TI avg=1.14 > 垃圾 0.90，但归一化后 0.58 < 1.21（反转）
    # sigmoid 使归一化值成为绝对值，不受组内 outlier 影响
    # NS 保留 min-max：分布双峰(0/32-41/68-74)，sigmoid 不适用
    from utils import normalize_to_range
    all_ns_scores = [_calc_ns(c, deck) for c in deck if c.cname != card.cname]
    ti_norm = _sigmoid_normalize_ti(ti)
    to_norm = _sigmoid_normalize_to(to)
    ns_norm = normalize_to_range(ns, all_ns_scores, 0, 3)

    # TI/TO 与 trait_synergy（均为效果驱动，无标签匹配）
    syn = (
        ti_norm + to_norm - ns_norm
        + role_score * 0.3
        + trait_synergy * 2.0                             # 效果驱动：指名关联+字段检索+等级变更+稀缺性
        + cost_bonus
        + chain_bonus
        + combo_bonus
        + pendulum_scale_bonus
        + meta_synergy_bonus
        + self_link_zone_synergy
    )
    syn = _sigmoid_scale(syn)
    return round(clamp(syn, 0, 10), 1)


# P54-FIX: 全局 sigmoid 归一化参数（2000卡样本校准）
# TI_raw 全局分布: p0=0, p25=0, p50=0.57, p75=1.42, p90=2.65, p95=3.18, p99=4.50, max=6.32
_SIGMOID_TI_MID = 1.5   # sigmoid 中点（TI_raw=1.5 → TI_norm=1.5）
_SIGMOID_TI_K = 1.5     # 陡峭度（控制过渡带宽）
# TO_raw 全局分布: p0=0, p25=1.44, p50=2.48, p75=2.97, p90=5.54, p95=6.39, p99=7.47, max=15.0
_SIGMOID_TO_MID = 3.5   # sigmoid 中点（TO_raw=3.5 → TO_norm=1.5）
_SIGMOID_TO_K = 0.6     # 陡峭度


def _sigmoid_normalize_ti(ti_raw: float) -> float:
    """全局 sigmoid 归一化 TI_raw → [~0.29, 3.0]，不受卡组 outlier 影响"""
    import math
    return 3.0 / (1.0 + math.exp(-_SIGMOID_TI_K * (ti_raw - _SIGMOID_TI_MID)))


def _sigmoid_normalize_to(to_raw: float) -> float:
    """全局 sigmoid 归一化 TO_raw → [~0.33, 3.0]，不受卡组 outlier 影响"""
    import math
    return 3.0 / (1.0 + math.exp(-_SIGMOID_TO_K * (to_raw - _SIGMOID_TO_MID)))


def _sigmoid_scale(x):
    import math
    # P58重校: TI/TO ×2.5 移除后 raw SYN 分布整体下移（263卡样本: min=-1.83, p50=0.97, p75=2.39, p90=3.40, max=5.50）。
    # mid=1.0 使典型卡（raw≈1.0）映射到 5.0，恢复框架 §5.7 基准5的语义（§5.7: SYN = clamp(5 + TI+TO-NS+... , 0, 10)）。
    # mid=1.0, k=0.5: x=-1.83→2.4, x=0.97→5.0, x=3.4→7.7, x=5.5→9.1
    mid, k = 1.0, 0.5
    return 10.0 / (1.0 + math.exp(-k * (x - mid)))
