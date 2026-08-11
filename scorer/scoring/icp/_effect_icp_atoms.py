"""_effect_icp_atoms — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import re

from model.card import (
    Rider, BattlePosition, TargetOwner, TargetType,
)
from probability_tables import (
    ATOM_BASE_VALUES,
)


from ._factors import removal_diminishing_factor, _marginal_factor_recover
from ._body_stats import adjust_ignore_summon_cond_bonus
from ._quality import _calculate_quality, _calculate_source
from ._post_destruct import _check_post_destruct_synergy

from database.card_db import TYPE_PENDULUM


def _accumulate_atoms_icp(effect, card, deck, mults):
    freq_mult, timing_mult, speed_mult, tword_mult, mandatory_mult, self_select_discount, opponent_self_select = mults
    _atoms_total = 0.0
    max_atom_value = 0.0
    for atom in effect.atoms:
        if atom.is_multiplier:
            continue  # 乘数原子（FREQUENCY_RESTRICTION）不进加法聚合，由 freq_mult 整体作用
        base = atom.base_value
        if base == 0.0 and atom.type in ATOM_BASE_VALUES:
            base = ATOM_BASE_VALUES[atom.type]
        if base == 0.0:
            continue

        quality = _calculate_quality(atom, card, effect)
        source = _calculate_source(atom)
        if atom.rider == Rider.RIDER_IGNORE_SUMMON_COND:
            base = adjust_ignore_summon_cond_bonus(atom, base, deck)

        # P41-8: battle_position ICP调整（spec §3.1: FACEUP_DEFENSE=0.75, FACEDOWN_DEFENSE=0.65）
        if atom.battle_position == BattlePosition.FACEUP_DEFENSE:
            base *= 0.75
        elif atom.battle_position == BattlePosition.FACEDOWN_DEFENSE:
            base *= 0.65
        # P19-FIX: RECOVER多张边际递减模型
        # RECOVER各目标位置使用marginal_factor替代线性累乘
        if atom.type and atom.type.startswith("RECOVER") and atom.quantity > 1:
            base *= _marginal_factor_recover(atom.quantity, atom.type)
        elif atom.quantity > 1:
            # P44-GAP-3B: 去除类型使用removal_diminishing_factor（N≥4时边际递减）
            _removal_types_for_diminish = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS", "SPIN_TO_BOTTOM"}
            if atom.type in _removal_types_for_diminish and atom.quantity >= 4:
                base *= atom.quantity * removal_diminishing_factor(atom.quantity, atom.type)
            elif atom.quantity >= 99:
                base *= 2.5
            elif atom.quantity > 3:
                cautious = max(1, atom.quantity // 2)
                ceil_ = atom.quantity
                weight = max(0.15, 0.30 - (atom.quantity - 4) * 0.05)
                expected = 0.7 * cautious + weight * ceil_ + (0.3 - weight) * cautious
                base *= expected
            else:
                base *= atom.quantity

        if atom.protection_target == "SCOPE_ALL":
            base *= 2.0
        elif atom.protection_target == "SCOPE_OTHERS":
            base *= 1.6

        if atom.per_beneficiary_frequency > 0:
            base *= 0.85

        if atom.self_destruct_consequence:
            if card.ctype & TYPE_PENDULUM:
                base *= 0.55
            else:
                base = -2.5
            has_designed_synergy = _check_post_destruct_synergy(card, atom)
            if has_designed_synergy:
                base *= 0.75

        # P56-FIX-2: RETURN_TO_DECK位置子类型折扣
        if atom.return_position is not None:
            from probability_tables import RETURN_TO_DECK_POSITION_MODIFIERS
            pos_key = atom.return_position.name if hasattr(atom.return_position, 'name') else str(atom.return_position)
            base *= RETURN_TO_DECK_POSITION_MODIFIERS.get(pos_key, 0.60)

        # P54-ARCH-1: 元效果——计算方式不同于普通原子
        if atom.meta_effect_type is not None:
            if atom.type in ATOM_BASE_VALUES:
                base = ATOM_BASE_VALUES[atom.type]

        # P55-FIX-3: 对方怪兽ATK_BECOME/DEF_BECOME未知变量估算
        # 仅当目标确认为对方怪兽（而非己方怪兽）时才应用负向估值
        # 二次验证：检查scopes中是否包含CONTROL=OWN（己方所属），若有则跳过
        if atom.type in ("ATK_BECOME", "DEF_BECOME") and atom.target_owner == TargetOwner.OPPONENT:
            _has_own_control = any(
                s.scope_type == 'CONTROL' and s.value == 'OWN'
                for group in atom.scopes_groups for s in group
            )
            if not _has_own_control:
                from probability_tables import OPPONENT_ATK_ESTIMATES, OPPONENT_DEF_ESTIMATE
                estimated_stat = OPPONENT_ATK_ESTIMATES.get("LINK_MONSTER", 2200)
                if atom.type == "DEF_BECOME":
                    estimated_stat = OPPONENT_DEF_ESTIMATE
                base = -(estimated_stat / 500 * 0.4) * 0.6

        # P52-FIX-2: LP_DAMAGE按damage_amount分段缩放
        if atom.type == "LP_DAMAGE" and atom.quantity > 1:
            from probability_tables import LP_DAMAGE_THRESHOLDS
            damage = atom.quantity
            scaled_base = 0.18
            for (hi, lo, val) in LP_DAMAGE_THRESHOLDS:
                if damage >= hi and (lo is None or damage <= lo):
                    scaled_base = val
                    break
            base *= (scaled_base / 0.5)

        # P53-ARCH-8: ATK_BECOME/DEF_BECOME非线性超量级映射
        if atom.type in ("ATK_BECOME", "DEF_BECOME") and atom.quantity >= 5000:
            from probability_tables import ATK_NORM, DEF_NORM
            target_val = atom.quantity
            norm_table = ATK_NORM if atom.type == "ATK_BECOME" else DEF_NORM
            nonlinear_val = 0.0
            for (hi, lo, nv) in norm_table:
                if target_val >= hi and (lo is None or target_val <= lo):
                    nonlinear_val = nv
                    break
            base = nonlinear_val * 0.4

        # placement_face_down_multiplier（P59新增·PLACE放置方向折扣）
        # 在 source_location_multiplier 之后、quality_multiplier 之前应用
        placement_fd_mult = 1.0
        if atom.placement_face_down is True:
            placement_fd_mult = 0.80  # 盖放延迟使用成本
        elif atom.placement_face_down is False:
            placement_fd_mult = 1.0   # 表侧表示放置，立即适用
        elif atom.placement_face_down is None and atom.type.startswith("PLACE"):
            # 未明确指定方向：保守折中
            placement_fd_mult = 0.90

        # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
        _eff_quality = quality
        if atom.type and atom.type.startswith("SEARCH") and atom.search_precision_multiplier > 0:
            _eff_quality = atom.search_precision_multiplier
        atom_value = base * _eff_quality * source * placement_fd_mult * speed_mult * timing_mult * atom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
        if re.search(r'双方.{0,10}(?:抽卡|特殊召唤|破坏|除外|送去墓地)|(?:各自|双方玩家).{0,10}(?:抽|特殊召唤)', effect.condition_text + effect.effect_text):
            atom_value *= 0.80
        # §3.3: 非取对象加成 — 对方自选时从×1.3降为×1.05
        _atom_removal_set = frozenset({'DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE', 'TRIBUTE', 'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS', 'SPIN_TO_BOTTOM'})
        if atom.type in _atom_removal_set and hasattr(atom, 'targets_how') and atom.targets_how == TargetType.NON_OBJECT:
            # P35: BATTLE_POSITION scope窄化→非取对象优势折扣
            _nt_bonus = 1.3
            if atom.scopes_groups and not opponent_self_select:
                _has_bp = any(s.scope_type == "BATTLE_POSITION" for group in atom.scopes_groups for s in group)
                if _has_bp:
                    _has_fd = any(s.value in ("FACEDOWN_DEFENSE", "FACEDOWN") for group in atom.scopes_groups for s in group)
                    _nt_bonus = 1.05 if _has_fd else 1.15
            atom_value *= 1.05 if opponent_self_select else _nt_bonus
        atom_value *= atom.sequential_dependency_discount
        if atom.type in _atom_removal_set:
            atom_value *= self_select_discount
        # P20修复·自我检索/自指循环检测：自维持溢价 ×1.3 + 闭环价值
        if atom.is_self_search:
            # ×1.3 自维持溢价（§3.2.1 B SEARCH 自指循环检测-1）
            atom_value *= 1.3
            # 闭环价值：SEARCH_EXACT_NAME基准(1.5) × (N-1) × 0.15，上限×1.0
            # 默认假设投入3张（标准构筑）；同名卡密度修正见§3.2.1-3
            deck_n = 3
            loop_count = max(0, deck_n - 1)
            loop_value = 1.5 * loop_count * 0.15
            loop_value = min(loop_value, 1.0)
            atom_value += loop_value
        _atoms_total += atom_value
        max_atom_value = max(max_atom_value, atom_value)

    return _atoms_total, max_atom_value
