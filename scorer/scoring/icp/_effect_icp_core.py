"""_effect_icp_core — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import math

from typing import List, Optional

from model.card import (
    Card, EffectMeta, FrequencyRestriction, meta_value,
)


from ._effect_icp_mult import _compute_effect_multipliers
from ._effect_icp_atoms import _accumulate_atoms_icp
from ._effect_icp_group import _accumulate_conditional_group_icp
from ._effect_icp_post import (_accumulate_conditional_amplification_icp, _apply_effect_level_finalizers)

def calculate_effect_icp(meta: EffectMeta, full: List, atoms: List, card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算单个效果的ICP贡献（公开接口，eff.py 复用）。meta=效果级字段（文本读过渡），full=全原子含元数据，atoms=动作原子。"""
    total = 0.0
    (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
     self_select_discount, opponent_self_select) = _compute_effect_multipliers(meta, full, atoms, card)
    if meta_value(full, 'CONDITIONAL_GROUPS', None):
        total += _accumulate_conditional_group_icp(
            meta, full, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
                               self_select_discount, opponent_self_select))
    else:
        _atoms_total, _ = _accumulate_atoms_icp(
            meta, full, atoms, card, deck, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult,
                                     self_select_discount, opponent_self_select))
        total += _atoms_total
    # P45/2026-08-12: effect内原子级互斥聚合——仅当效果非互斥组子效果（无shared_effect_ids）
    # 且含 CHOOSE_ONE_PER_TURN 频率 + 多选项原子时生效。子效果的互斥聚合由 calculate_icp
    # 按 shared_effect_ids 统一处理。组内 sum×1/√n（n=选项原子数）。
    _me_atoms = [a for a in atoms if not a.is_multiplier]
    if (any(a.declaration_payload == FrequencyRestriction.CHOOSE_ONE_PER_TURN
            for a in atoms if a.type == "FREQUENCY_RESTRICTION")
            and len(_me_atoms) > 1
            and not any(a.shared_effect_ids for a in atoms if a.type == "FREQUENCY_RESTRICTION")):
        total = _atoms_total / math.sqrt(len(_me_atoms))
    total += _accumulate_conditional_amplification_icp(
        meta, full, card, (freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult))
    # cost 已移出 ICP (归 EFF 分子 + ACC availability), 见 framework/decisions.md
    return _apply_effect_level_finalizers(full, atoms, card, total)
