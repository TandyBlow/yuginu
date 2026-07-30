"""_orchestrator — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)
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
        combo_bonus = combo_bonus_for_card(card.name, combo_paths)

    # P28-ISSUE-5: 链接箭头自我利用自协同 bonus（§5.7 SYN聚合公式）
    # 若 card 是链接怪兽且有 link_arrows，且某个 Effect 使用了 SPATIAL=LINKED_ZONE
    # → 该效果利用了 card 自己创造的链接区域，形成"自协同"（self synergy）
    self_link_zone_synergy = 0.0
    if card.monster_type == MonsterType.LINK and card.link_arrows:
        for eff in card.effects:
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
                        arrow_count = len(card.link_arrows)
                        eff_bonus += 0.2 * min(arrow_count / 3.0, 1.0)
            self_link_zone_synergy += min(eff_bonus, 0.2)  # per-effect cap at 0.2

    # === §5.7 SYN聚合公式：TI/TO/NS归一化到[0,3] ===
    from utils import normalize_to_range
    all_ti_scores = [_calc_ti(c, deck) for c in deck if c.name != card.name]
    all_to_scores = [_calc_to(c, deck) for c in deck if c.name != card.name]
    all_ns_scores = [_calc_ns(c, deck) for c in deck if c.name != card.name]
    ti_norm = normalize_to_range(ti, all_ti_scores, 0, 3)
    to_norm = normalize_to_range(to, all_to_scores, 0, 3)
    ns_norm = normalize_to_range(ns, all_ns_scores, 0, 3)

    # TI/TO 是真正的效果级协同（不依赖字段标签），应占主导权重
    # trait_synergy 降权——字段相同≠能配合，字段不同≠不能配合
    syn = (
        ti_norm * 2.5 + to_norm * 2.5 - ns_norm       # TI/TO主导 (曾为1.0x)
        + role_score * 0.3
        + trait_synergy * 0.8                             # 字段匹配置信度降权 (曾为2.0x)
        + cost_bonus
        + chain_bonus
        + combo_bonus
        + pendulum_scale_bonus
        + meta_synergy_bonus
        + self_link_zone_synergy
    )
    syn = _sigmoid_scale(syn)
    return round(clamp(syn, 0, 10), 1)


def _sigmoid_scale(x):
    import math
    # raw SYN 实测范围 ~7–20，均值 ~13
    # mid=11, k=0.3: x=7→2.3, x=11→5.0, x=15→7.7, x=20→9.4
    mid, k = 11.0, 0.3
    return 10.0 / (1.0 + math.exp(-k * (x - mid)))
