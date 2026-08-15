"""_effect_icp_group — 由 _effect_icp_atoms.py 二次拆出"""


from model.card import (
    ThresholdSource, TargetType,
)
from probability_tables import (
    ATOM_BASE_VALUES,
)


from ._factors import removal_diminishing_factor
from ._quality import _calculate_quality, _calculate_source
from model.card import meta_value

def _accumulate_conditional_group_icp(meta, full, card, mults):
    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, self_select_discount, opponent_self_select = mults
    _gi_total = 0.0
    # 前段期望产出量估算（简版：基于阈值来源和文本线索）
    # P(≥k) = max(0, min(1, (expected - k + 1) / expected))
    expected_count = 2  # 默认期望数量
    _groups = meta_value(full, 'CONDITIONAL_GROUPS', None) or []
    for group in _groups:
        if group.threshold_source == ThresholdSource.PRECEDING_DESTROY_COUNT:
            expected_count = 2  # 默认双方灵摆区/场上卡
        elif group.threshold_source == ThresholdSource.PRECEDING_SPECIAL_SUMMON_COUNT:
            expected_count = 3  # 默认特殊召唤期望
        elif group.threshold_source == ThresholdSource.PRECEDING_SENT_TO_GY_COUNT:
            expected_count = 2
        k = group.threshold
        # P??-FIX: 根据comparator选择概率公式
        if group.comparator == "lte":
            # 以下 (count ≤ N): P = min(1, N/expected)
            prob = min(1.0, k / max(expected_count, 1))
        elif group.comparator == "range":
            # N至M张 (N ≤ count ≤ M)
            k_max = group.threshold_max if group.threshold_max is not None else k
            if k_max <= k:
                # 单值情况
                prob = max(0.0, min(1.0, 1.0 / max(expected_count, 1)))
            else:
                prob_gte_k = max(0.0, min(1.0, (expected_count - k + 1) / max(expected_count, 1)))
                prob_gt_kmax = max(0.0, min(1.0, (expected_count - k_max) / max(expected_count, 1)))
                prob = max(0.0, prob_gte_k - prob_gt_kmax)
        else:
            # gte (默认 ≥): P = (expected - k + 1) / expected
            prob = max(0.0, min(1.0, (expected_count - k + 1) / max(expected_count, 1)))
        # 计算该分支的标准ICP
        group_icp = 0.0
        for gatom in group.atoms:
            gbase = gatom.base_value
            if gbase == 0.0 and gatom.type in ATOM_BASE_VALUES:
                gbase = ATOM_BASE_VALUES[gatom.type]
            if gbase == 0.0:
                continue
            gquality = _calculate_quality(gatom, card, meta)
            gsource = _calculate_source(gatom)
            # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
            _eff_gquality = gquality
            if gatom.type and gatom.type.startswith("SEARCH") and gatom.search_precision_multiplier > 0:
                _eff_gquality = gatom.search_precision_multiplier
            gval = gbase * _eff_gquality * gsource * speed_mult * timing_mult * gatom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
            _g_removal_set = frozenset({'DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE', 'TRIBUTE', 'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS'})
            if gatom.type in _g_removal_set:
                # §3.3: 非取对象加成 — 对方自选时从×1.3降为×1.05
                _g_non_target = hasattr(gatom, 'targets_how') and gatom.targets_how == TargetType.NON_OBJECT
                if _g_non_target:
                    # P35: BATTLE_POSITION scope窄化→非取对象优势折扣
                    _g_nt_bonus = 1.3
                    if gatom.scopes_groups and not opponent_self_select:
                        _g_has_bp = any(s.scope_type == "BATTLE_POSITION" for group in gatom.scopes_groups for s in group)
                        if _g_has_bp:
                            _g_has_fd = any(s.value in ("FACEDOWN_DEFENSE", "FACEDOWN") for group in gatom.scopes_groups for s in group)
                            _g_nt_bonus = 1.05 if _g_has_fd else 1.15
                    gval *= 1.05 if opponent_self_select else _g_nt_bonus
                # P44-GAP-3B: 边际递减 × 对方自选折扣（复合乘法）
                if gatom.quantity >= 4:
                    gval *= removal_diminishing_factor(gatom.quantity, gatom.type)
                gval *= self_select_discount
            group_icp += gval
        _gi_total += group_icp * prob
    # 跳过传统原子循环

    return _gi_total
