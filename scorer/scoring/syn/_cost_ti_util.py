"""_cost_ti_util — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, iter_effect_groups, iter_effect_groups_full, meta_value,
)


from ._cost_ti_locations import get_cost_target_location, extract_target_card_info_from_cost, effect_uses_location_as_source, scope_matches_target_card, get_scope_locations
from ._ti_matching import get_effect_value

def estimate_expected_targets(atoms, location, deck):
    """估算D中满足effect的scope且在指定位置存在的卡的期望数量（spec P54-FIX-2）

    Args:
        atoms: 效果的原子列表（去 Effect 包装后由调用方传入）
        location: str（如"GY" / "BANISH"）
        deck: List[Card]

    Returns:
        float: 期望数量
    """
    # 收集D中卡的info
    target_info_list = []
    for c in deck:
        info = {
            'card_name': c.cname,
            'race': c.crace,
            'attribute': c.cattr,
            'level': c.clevel,
            'archetype': list(c.carchetypes)[0] if c.carchetypes else '',
            'card_type': c.card_type_name,
        }
        # 检查effect的scope（取第一个有效scope组）
        for atom in atoms:
            scopes = getattr(atom, 'scopes_groups', [])
            for group in scopes:
                if all(scope_matches_target_card([sc], info) for sc in group):
                    target_info_list.append(info)
                    break
            else:
                continue
            break
    # 期望：D中满足scope的卡 × (1/3)（默认约1/3可能在该位置）
    return max(1, len(target_info_list) / 3.0)


def calculate_reachability_for_target(card, target_location, atoms):
    """计算C的cost使目标卡到达指定位置后，effect能利用该目标的可达性

    Args:
        card: 卡C
        target_location: str
        atoms: D中卡的效果原子列表（去 Effect 包装后由调用方传入）

    Returns:
        float: 可达性因子 ∈ [0, 1]
    """
    # 默认可达性=0.75（大多数情况下，cost将卡移至某位置后，
    # 该位置对D中其他效果是可操作的）
    reachability = 0.75
    # 若位置为BANISH，可达性略低于GY
    if target_location.upper() == "BANISH":
        reachability = 0.65
    # 若effect有source_locations限定，验证
    for atom in atoms:
        src_locs = getattr(atom, 'source_locations', None)
        if src_locs and target_location.upper() not in {s.upper() for s in src_locs}:
            return 0.0  # effect不能操作该位置
    return reachability


# ===== P54-FIX-2: calculate_active_utilization_synergy =====


def calculate_active_utilization_synergy(card, deck):
    """计算C的cost动作使目标卡移动到特定位置后，
    D中其他卡可利用该位置目标的额外价值。

    典型场景：
    - 自奏下级怪兽COST_BANISH_SELF_FROM_GY → 将自己从墓地移至除外区
      → 为伽拉忒亚的"以除外区机械族为对象回卡组"效果增加了一个可利用目标
    - COST_SEND_TO_GY（从场上）→ 为D中墓地苏生效果增加了一个苏生目标
    - COST_DISCARD → 为D中墓地回收效果增加了一个目标

    Args:
        card: 目标卡C
        deck: 己方卡组D

    Returns:
        active_util_score ∈ [0.0, 2.0]
    """
    active_util_score = 0.0
    if not deck:
        return 0.0

    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            # 1. 确定cost产生的"可利用目标"的位置
            target_location = get_cost_target_location(cost)
            target_card_info = extract_target_card_info_from_cost(cost, card)

            # 2. 搜索D中所有可利用该位置目标的IGNITION/CONDITIONAL_IGNITION_FROM_*效果
            for other in deck:
                if other.cname == card.cname:
                    continue
                for _, o_atoms in iter_effect_groups(other, ROW_MAIN):
                    # 检测X是否有以该位置为source_location的效果
                    if not effect_uses_location_as_source(o_atoms, target_location):
                        continue

                    # 检查effect scope是否匹配C被移动的卡
                    effect_scope_ok = False
                    for atom in o_atoms:
                        scopes = getattr(atom, 'scopes_groups', [])
                        for group in scopes:
                            if scope_matches_target_card(group, target_card_info):
                                effect_scope_ok = True
                                break
                        if effect_scope_ok:
                            break
                    if not effect_scope_ok:
                        continue

                    # C的cost为X的效果贡献了1个额外目标
                    N_expected = estimate_expected_targets(o_atoms, target_location, deck)
                    if N_expected > 0:
                        # 用get_effect_value估算效果价值（复用现有函数）
                        atom_val = get_effect_value(other, o_atoms)
                        # C的贡献 = X效果价值的1/N（每增加一个目标，边际价值递减）
                        contribution = atom_val / N_expected
                        contribution *= calculate_reachability_for_target(
                            card, target_location, o_atoms
                        )
                        active_util_score += contribution * 0.25  # 主动利用折扣
                        break  # 每个other只计一次

    return min(2.0, active_util_score)


# ===== P52-ARCH-2: get_cost_ti_events / calculate_cost_ti_score =====
# spec §2.4.2 cost→TI桥接层：计算C的cost动作触发的TI价值
