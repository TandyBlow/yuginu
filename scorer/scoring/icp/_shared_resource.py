from model.card import get_trigger_condition

"""_shared_resource — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from dataclasses import dataclass
from typing import List

from model.card import (
    Card, TriggerCondition, ROW_MAIN,
    iter_effect_groups_full, meta_value,

)
from database.card_db import TYPE_XYZ
from utils import clamp


from ._raw import get_effect_icp_raw


@dataclass
class SharedResourcePool:
    """共享资源池描述"""
    pool_type: str          # "xyz_material" / "counter" / "atk_base" / "equip_slots"
    pool_identifier: str    # 素材类型/指示物名称/装备卡名
    max_capacity: int       # 初始池容量
    consuming_effects: List[int]  # 消耗此池的效果ID列表


def detect_shared_resource_pools(card: Card) -> List[SharedResourcePool]:
    """检测一张卡上的所有共享资源池"""
    pools = []

    # 1. 超量素材池
    if card.ctype & TYPE_XYZ:
        detach_effects = []
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            for cost in meta_value(full, 'COSTS', []):
                if cost.type in ("COST_DETACH_XYZ_MATERIAL", "COST_DETACH_XYZ_MATERIAL_MULTI"):
                    detach_effects.append(atoms[0].effect_id if atoms else full[0].effect_id)
                    break
        if len(detach_effects) >= 2:
            pools.append(SharedResourcePool(
                pool_type="xyz_material",
                pool_identifier="超量素材",
                max_capacity=2,
                consuming_effects=detach_effects
            ))

    # 2. 指示物池
    counter_effects_by_name = {}
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type == "COST_REMOVE_COUNTERS":
                counter_name = cost.counter_name
                if counter_name not in counter_effects_by_name:
                    counter_effects_by_name[counter_name] = []
                counter_effects_by_name[counter_name].append(atoms[0].effect_id if atoms else full[0].effect_id)

    for cname, eff_ids in counter_effects_by_name.items():
        if len(eff_ids) >= 2:
            pools.append(SharedResourcePool(
                pool_type="counter",
                pool_identifier=cname,
                max_capacity=3,
                consuming_effects=eff_ids
            ))

    return pools


def _shared_resource_penalty(card: Card) -> float:
    """检测共享资源池竞争并计算惩罚"""
    # 超量素材池
    if card.ctype & TYPE_XYZ:
        detach_count = sum(
            1 for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
            for cost in meta_value(full, 'COSTS', [])
            if cost.type == "COST_DETACH_XYZ_MATERIAL"
        )
        if detach_count >= 2:
            # 多个效果竞争同一素材池
            return 0.3 * detach_count

    # 指示物池检测
    counter_effects = {}
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        for cost in meta_value(full, 'COSTS', []):
            if cost.type == "COST_REMOVE_COUNTERS" and hasattr(cost, 'counter_name'):
                cn = cost.counter_name
                counter_effects.setdefault(cn, []).append(atoms[0].effect_id if atoms else full[0].effect_id)
    for cn, eff_ids in counter_effects.items():
        if len(eff_ids) >= 2:
            return 0.2 * len(eff_ids)

    # P47-FIX-5: 代破自愿牺牲 VUL 反向修正
    has_sub = any(get_trigger_condition(full) == TriggerCondition.PASSIVE_SUBSTITUTE for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
    if has_sub:
        return -0.3  # 代破可主动牺牲→VUL改善（不脆弱）

    # P47-SYSFIX-GAP14: PASSIVE光环怪兽的存活依赖性——
    # 当C有授予型PASSIVE保护效果时，C自身的脆弱性反向约束保护的有效持续时间
    # 此惩罚在ICP计算中通过VUL联动体现（见_calculate_effect_icp中的PASSIVE survival_VUL）
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.PASSIVE:
            for a in atoms:
                if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # C是光环怪兽——保护价值受C自身VUL约束
                    return -0.2  # 微调：光环怪兽比纯自身保护稍脆弱

    return 0.0


def apply_shared_resource_penalty(icp_raw: float, card: Card, pools: List[SharedResourcePool]) -> float:
    """应用共享资源池竞争惩罚（§3.4 ISSUE-1 规范版本）

    对每个共享资源池，按效果价值排序：
    - 最优效果全额保留
    - 其余效果仅保留35%
    - 差额为总惩罚
    """
    penalty = 0.0
    for pool in pools:
        consuming_effects = [(full, atoms) for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN)
                             if (full[0].effect_id if full else -1) in pool.consuming_effects]
        if len(consuming_effects) < 2:
            continue
        # 按价值排序，最优效果全额，其余35%
        sorted_effects = sorted(consuming_effects,
                                key=lambda pair: get_effect_icp_raw(pair[0], pair[1], card),
                                reverse=True)
        naive_sum = sum(get_effect_icp_raw(full, atoms, card) for full, atoms in sorted_effects)
        adjusted = get_effect_icp_raw(sorted_effects[0][0], sorted_effects[0][1], card)
        for full, atoms in sorted_effects[1:]:
            adjusted += get_effect_icp_raw(full, atoms, card) * 0.35
        penalty += naive_sum - adjusted
    return clamp(icp_raw - penalty, 0.0, 10.0)


# ===== 设计性自毁成本（§3.4.1） =====
