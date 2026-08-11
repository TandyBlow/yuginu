"""_effect_icp_core — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List, Optional

from model.card import (
    Card, Effect, FrequencyRestriction,
)


from ._effect_icp_mult import _compute_effect_multipliers
from ._effect_icp_atoms import _accumulate_atoms_icp
from ._effect_icp_group import _accumulate_conditional_group_icp
from ._effect_icp_post import (_accumulate_conditional_amplification_icp, _accumulate_costs_icp, _apply_effect_level_finalizers)

def calculate_effect_icp(effect: Effect, card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算单个Effect的ICP贡献（公开接口，eff.py 复用）"""
    total = 0.0
    (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
     self_select_discount, opponent_self_select) = _compute_effect_multipliers(effect, card)
    max_atom_value = 0.0
    if effect.conditional_groups:
        total += _accumulate_conditional_group_icp(
            effect, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
                           self_select_discount, opponent_self_select))
    else:
        _atoms_total, max_atom_value = _accumulate_atoms_icp(
            effect, card, deck, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
                                 self_select_discount, opponent_self_select))
        total += _atoms_total
    # P45-DIV-FLEX: CHOOSE_ONE模态灵活性溢价
    # §3.3 公式: flexibility_bonus = 0.3 × (num_options - 1)
    # 聚合方式: max(bullet_ICP) + flexibility_bonus
    # P45: 原子级CHOOSE_ONE聚合——仅在Effect非子Effect（无choose_one_group_id）时生效
    # 子Effect的CHOOSE_ONE聚合由calculate_icp的效果级代码统一处理
    if (any(a.declaration_payload == FrequencyRestriction.CHOOSE_ONE_PER_TURN
            for a in effect.atoms if a.type == "FREQUENCY_RESTRICTION")
            and len([a for a in effect.atoms if not a.is_multiplier]) > 1
            and effect.choose_one_group_id is None):
        n = len(effect.atoms)
        flexibility_bonus = 0.3 * (n - 1)
        total = max_atom_value + flexibility_bonus
    total += _accumulate_conditional_amplification_icp(
        effect, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult))
    total += _accumulate_costs_icp(effect, card, timing_mult, freq_mult)
    return _apply_effect_level_finalizers(effect, card, total)
