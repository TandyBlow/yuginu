"""_effect_icp_post — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""


from probability_tables import (
    ATOM_BASE_VALUES,
)
from database.card_db import TYPE_SPIRIT
from model.card import meta_value


from ._quality import _calculate_quality, _calculate_source

def _accumulate_conditional_amplification_icp(meta, full, card, mults):
    # 4b 收尾: meta.conditional_amplification 字段读 → CONDITIONAL_AMPLIFICATION 原子
    ca = meta_value(full, 'CONDITIONAL_AMPLIFICATION', None)
    if ca is None:
        return 0.0
    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult = mults[:5]
    _amp_total = 0.0
    # 阶段0语义盘点: 有发动状态条件类别时按类别查 P_state（替代旧 bool+原文文本读）
    st_cls = meta_value(full, 'ACTIVATION_STATE_CONDITION', None)
    if st_cls is not None:
        from probability_tables import estimate_P_state
        P_state = estimate_P_state(st_cls)
        amplification_prob = ca.P_amplification_condition_met * P_state
    else:
        amplification_prob = ca.P_amplification_condition_met
    for atom in ca.amplified_atoms:
        a_base = atom.base_value if atom.base_value != 0.0 else ATOM_BASE_VALUES.get(atom.type, 0.0)
        if a_base == 0.0:
            continue
        _a_quality = _calculate_quality(atom, card, meta)
        # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
        if atom.type and atom.type.startswith("SEARCH") and atom.search_precision_multiplier > 0:
            _a_quality = atom.search_precision_multiplier
        a_value = a_base * _a_quality * _calculate_source(atom)
        a_value *= speed_mult * timing_mult * atom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
        a_value *= amplification_prob
        _amp_total += a_value

    return _amp_total


def _apply_effect_level_finalizers(full, atoms, card, total):
    # P42-GAP-5/Spirit豁免: Spirit怪兽的强制性回手效果获得+1.25豁免（§3.3示例）
    # Spirit回手是种族机制的一部分，不是纯负面cost
    if bool(card.ctype & TYPE_SPIRIT):
        if any(a.type == "SELF_RETURN_TO_HAND" for a in atoms):
            total += 1.25

    # §3.2.1 H2: NEGATION_IMMUNE 效果可靠性溢价 +0.4（原子读）
    if meta_value(full, 'NEGATION_IMMUNE', False):
        total += 0.4

    # §2.6 规则8: CONDITIONAL_EFFECT_GRANT（P35新增·GAP-CRITICAL修复）——素材条件满足折扣
    ceg = meta_value(full, 'CONDITIONAL_EFFECT_GRANT', None)
    if ceg is not None:
        total *= ceg.P_material_satisfied  # P(素材条件满足) 折扣

    # P46新增·GAP-6修复: OPTIONAL_ALT_COST——双路径取max
    alt = meta_value(full, 'OPTIONAL_ALT_COST', None)
    if alt is not None:
        alt.baseline_icp = total  # baseline路径即为已计算的ICP
        # enhanced路径：若为CHOOSE_ONE_UPGRADE，原子取和（而非max）
        if alt.enhancement_type == 'CHOOSE_ONE_UPGRADE':
            enhanced_sum = sum(
                a.base_value for a in atoms if a.base_value > 0 and not a.is_multiplier
            )
            enhanced_flex = 0.5  # enhanced flexibility bonus（§3.3）
            alt.enhanced_icp = enhanced_sum + enhanced_flex
        else:
            alt.enhanced_icp = total  # 非CHOOSE_ONE模式采用baseline值
        total = max(alt.baseline_icp, alt.enhanced_icp - alt.cost_penalty)

    # P46新增·GAP-3修复: CONDITIONAL_CHOICE_UPGRADE——条件性升级路径取max
    upgrade = meta_value(full, 'CONDITIONAL_CHOICE_UPGRADE', None)
    if upgrade is not None:
        upgrade_base = total  # baseline = 已有total
        # enhanced路径：Σ(各bullet ICP) - condition_cost + enhanced_flex(0.5)
        enhanced_sum = sum(
            a.base_value for a in atoms if a.base_value > 0 and not a.is_multiplier
        )
        condition_cost_penalty = 2.0  # 默认解放cost
        if upgrade.condition_cost == 'COST_LP':
            condition_cost_penalty = 4.0
        elif upgrade.condition_cost == 'COST_BANISH':
            condition_cost_penalty = 1.5
        elif upgrade.condition_cost == 'COST_SEND_TO_GY':
            condition_cost_penalty = 1.0
        enhanced_total = enhanced_sum - condition_cost_penalty + 0.5
        if enhanced_total > upgrade_base:
            total = enhanced_total

    return total
