"""_shared_opt — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import re
from typing import Dict, List, Optional

from model.card import (
    Card, EffectMeta, ROW_MAIN,
    iter_effect_groups,
)


from ._effect_icp_core import calculate_effect_icp


def _shared_effect_groups(card: Card) -> Dict[tuple, List[tuple]]:
    """按 SHARED_OPT 原子的 shared_effect_ids 分组效果（2026-08-11 由 shared_opt_group 字段迁移）。
    每组值 = [(meta, atoms), ...] 效果组。"""
    shared_groups: Dict[tuple, List[tuple]] = {}
    for m, atoms in iter_effect_groups(card, ROW_MAIN):
        for a in atoms:
            if a.type == "FREQUENCY_RESTRICTION" and a.shared_effect_ids:
                shared_groups.setdefault(tuple(sorted(a.shared_effect_ids)), []).append((m, atoms))
                break
    return shared_groups


def detect_shared_opt_effects(card: Card) -> List[List[EffectMeta]]:
    """检测卡片的共享OPT效果组，返回效果组列表。
    每组中所有effect共享同一次使用次数（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）。
    例：自奏之阶（Crescendo）→ ①和②共享OPT → [[eff_1, eff_2]]
    """
    return [[m for m, atoms in group] for group in _shared_effect_groups(card).values()]


def extract_affected_effect_numbers(card: Card) -> List[int]:
    """提取共享OPT声明的受影响编号列表（从 SHARED_OPT 原子的 shared_effect_ids 读）。
    如"这个卡名的①②的效果1回合只能有1次使用其中任意1个" → [1, 2]
    """
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        for a in atoms:
            if a.type == "FREQUENCY_RESTRICTION" and a.shared_effect_ids:
                return sorted(a.shared_effect_ids)
    return []



# §2.5 spec对齐: extract_affected_numbers_from_freq_text 作为同一函数的别名


extract_affected_numbers_from_freq_text = extract_affected_effect_numbers


def _shared_opt_adjustment(card: Card, deck: Optional[List[Card]] = None) -> float:
    """共享OPT（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）
    效果组使用max聚合+flexibility_bonus而非求和。
    同时填充card.effect_group_icp[group_id] = aggregated_value。
    §2.5 spec对齐: 设置shared_opt_detected/icp_aggregation_mode/aggregation_mode。
    """
    shared_groups = _shared_effect_groups(card)

    if not shared_groups:
        return 0.0

    # §2.5 spec对齐: 标记共享OPT模式
    card.shared_opt_detected = True
    card.icp_aggregation_mode = 'SHARED_OPT_MAX'

    adjustment = 0.0
    card.effect_group_icp.clear()
    for gid, group in shared_groups.items():
        values = []
        for m, atoms in group:
            # §2.5 spec对齐: 标记组内效果为MAX_IN_GROUP聚合模式
            m.aggregation_mode = 'MAX_IN_GROUP'
            # 计算该效果的ICP贡献
            try:
                eff_val = calculate_effect_icp(m, atoms, card, deck)
            except:
                eff_val = sum(a.base_value for a in atoms if not a.is_multiplier) * 0.5
            values.append(eff_val)

        if len(values) >= 2:
            sum_val = sum(values)
            max_val = max(values)
            flexibility_bonus = 0.5  # 可选更优项
            adjusted = max_val + flexibility_bonus
            # 存储聚合值到effect_group_icp（§2.5 spec对齐）
            card.effect_group_icp[gid] = adjusted
            # 从原始sum中减去过度计分的部分
            overcount = sum_val - adjusted
            adjustment -= overcount
    return adjustment


# ===== P53-FIX-3: 辅助函数 =====


def _detect_stat_replacement(card: Card) -> bool:
    """检测身板替代范式：同一Effect同时含ATK_BECOME和DEF_BECOME
    此Effect本质上重写了卡的身板数据，应替代而非叠加BATTLE_STAT_VALUE
    """
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        has_atk_become = any(a.type == "ATK_BECOME" for a in atoms)
        has_def_become = any(a.type == "DEF_BECOME" for a in atoms)
        if has_atk_become and has_def_become:
            return True
    return False
