from model.card import effect_heads
from model.card import get_trigger_condition

"""_core — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import math

from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Tuple

from model.card import (
    Card, EffectMeta, TriggerCondition,
    declaration_pairs, ROW_MAIN, ROW_PENDULUM,
    iter_effect_groups,

)
from database.card_db import TYPE_PENDULUM
from probability_tables import (
    ICP_SCALE_FACTOR, FIELD_STATE_CONSTRAINT_PENALTIES,
)
from utils import clamp


from ._effect_icp_core import calculate_effect_icp
from ._named_scope import effect_named_card_available
from ._body_stats import _calculate_battle_stat_icp, dynamic_body_baseline
from ._cost_as_effect_detect import _detect_cost_as_effect
from ._shared_resource import _shared_resource_penalty
from ._restriction import (_resource_conversion_bonus, _cross_effect_constraint_penalty)
from ._self_destruct import _post_success_self_destruct_cost, _self_destruct_design_cost
from ._self_lock import _apply_self_lock_penalty
from ._meta_synergy import _meta_effect_grant_bonus
from ._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus
from ._cost_as_effect import apply_cost_as_effect_modifications

def _mutual_exclusive_gid(atoms):
    """读互斥组id：FREQUENCY_RESTRICTION 原子的 shared_effect_ids 非空时返回（tuple），否则 None。
    统一 CHOOSE_ONE 与 SHARED_OPT 两种检测模式的组身份（2026-08-12）。"""
    for a in atoms:
        if a.type == "FREQUENCY_RESTRICTION" and a.shared_effect_ids:
            return tuple(a.shared_effect_ids)
    return None


def calculate_icp(card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算D₁ ICP（0~10）
    P52-ARCH-4: deck参数用于cost_as_effect_flag的精确检测
    """

    total = 0.0

    # === 怪兽效果（含互斥组聚合） ===
    # 先计算所有效果的ICP，再按 shared_effect_ids 统一分组（CHOOSE_ONE + SHARED_OPT 两种检测模式）
    # 2026-08-13 迁移：原排除列表（SUMMON_RULE/USE_RESTRICTION/RITUAL_CONDITION/NAME_TREATED_AS_*）
    # 全部删除——这些声明/规则/限制已迁为 ceffects[0] 声明原子，parser 不再生成 row1 效果，
    # 行1 纯净（仅真效果 + INHERENT_SUMMON）。
    _eff_icp_cache: List[Tuple[EffectMeta, List, float]] = []
    for meta, atoms in iter_effect_groups(card, ROW_MAIN):
        eff_value = calculate_effect_icp(meta, atoms, card, deck) * effect_named_card_available(atoms, card, deck)
        _eff_icp_cache.append((meta, atoms, eff_value))

    # 2026-08-12 统一互斥组聚合：组内 sum×1/√n（n≥2），n=1 不打折。其余正常求和。
    _me_groups: Dict[tuple, List[float]] = {}
    for meta, atoms, eff_value in _eff_icp_cache:
        gid = _mutual_exclusive_gid(atoms)
        if gid is not None:
            _me_groups.setdefault(gid, []).append(eff_value)
        else:
            total += eff_value

    for values in _me_groups.values():
        n = len(values)
        if n >= 2:
            total += sum(values) / math.sqrt(n)
        else:
            total += values[0]

    # === P57-ARCH-1: 灵摆效果独立解析和计分 ===
    # 2026-08-13 迁移：排除列表删除（同主效果行，见上方注释）。
    for meta, atoms in iter_effect_groups(card, ROW_PENDULUM):
        eff_value = calculate_effect_icp(meta, atoms, card, deck) * effect_named_card_available(atoms, card, deck)
        total += eff_value

    # 所有怪兽添加身板价值（身体存在基线 + 战斗数值）
    if card.ctype & TYPE_MONSTER:
        total += dynamic_body_baseline(card) + _calculate_battle_stat_icp(card)

    # 共享资源池竞争惩罚（§3.4 ISSUE-1）
    total -= _shared_resource_penalty(card)

    # 设计性自毁成本（§3.4.1）
    total -= _self_destruct_design_cost(card)

    # P57-FIX-2: 效果副作用自毁成本
    total -= _post_success_self_destruct_cost(card)

    # §3.2.1 K3: CounterATK 指示物驱动动态ATK
    for _, atoms in iter_effect_groups(card, ROW_MAIN):
        for a in atoms:
            if a.type == 'COUNTER_PLACE':
                total += 0.3 * 3  # 期望3个指示物

    # 资源转换效率bonus（§3.4.2）
    total += _resource_conversion_bonus(card)

    # §3.4: self_enabling_chain_bonus——cost为另一效果创造触发前提
    total += _self_enabling_chain_bonus(card)

    # §3.4: cost_reuse_bonus——同一笔cost服务多个效果
    total += _cost_reuse_bonus(card)

    # P54-ARCH-1: 元效果子系统——C赋予D中其他卡的价值
    total += _meta_effect_grant_bonus(card)

    # P56-FIX-4（2026-08-14 重做）：指名卡依赖已在效果循环内以 effect_named_card_available
    # 门处理（效果 scope 指名卡 0 张 → 效果值归 0），无需此处独立折扣。

    # 自肃扣分
    # spec §4.3: lock_penalty = sum(
    #     base × duration_mult × timing_mult × scope_mult × conflict_ratio
    # )
    total += _apply_self_lock_penalty(card)

    # §4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束）扣分
    # 独立于LOCK自肃（两者叠加），反映场域状态层面的设计成本
    # 公式：
    #   FIELD_ARCHETYPE_LIMIT: -1.5 + (limit-1)×0.5
    #   NAME_ON_FIELD_LIMIT:   -1.0
    #   CARD_TYPE_ON_FIELD_LIMIT: -2.0
    _slot_limits = dict(declaration_pairs(card, "FIELD_SLOT_LIMIT"))
    if _slot_limits:
        for archetype, limit in _slot_limits.items():
            # 若为TriggerCondition指定了字段限制，据此计算惩罚
            for m in effect_heads(card, ROW_MAIN):
                if get_trigger_condition(m) == TriggerCondition.FIELD_ARCHETYPE_LIMIT:
                    penalty = FIELD_STATE_CONSTRAINT_PENALTIES.get('FIELD_ARCHETYPE_LIMIT', -1.5)
                    penalty += (limit - 1) * 0.5  # limit≥1时递增
                    total += penalty
                    break
            else:
                # 无FIELD_ARCHETYPE_LIMIT效果时，按默认字段限制扣分
                # 但若实际为NAME_ON_FIELD_LIMIT（自名在场限制），跳过后由下方专用逻辑处理
                # P??-FIX: 同时检查field_slot_limits的key是否等于卡自身名（NAME限），
                # 不依赖trigger_condition，因含「才能发动」的卡其触发条件为IGNITION而非NAME_ON_FIELD_LIMIT
                _is_name_limit = any(
                    get_trigger_condition(m) == TriggerCondition.NAME_ON_FIELD_LIMIT
                    for m in effect_heads(card, ROW_MAIN)
                ) or archetype == card.cname
                if not _is_name_limit:
                    penalty = FIELD_STATE_CONSTRAINT_PENALTIES.get('FIELD_ARCHETYPE_LIMIT', -1.5)
                    penalty += (limit - 1) * 0.5
                    total += penalty
        # 检查是否有NAME_ON_FIELD_LIMIT效果
        for m in effect_heads(card, ROW_MAIN):
            if get_trigger_condition(m) == TriggerCondition.NAME_ON_FIELD_LIMIT:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
                break
        else:
            # P??-FIX: 无NAME_ON_FIELD_LIMIT效果时，检查field_slot_limits是否含自名（如「才能发动」卡）
            if _slot_limits and card.cname in _slot_limits:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
        for m in effect_heads(card, ROW_MAIN):
            if get_trigger_condition(m) == TriggerCondition.CARD_TYPE_ON_FIELD_LIMIT:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('CARD_TYPE_ON_FIELD_LIMIT', -2.0)
                break

    # P51-ARCH-3: 跨效果约束传播——Effect[i]限制产出→封锁Effect[j]触发
    total -= _cross_effect_constraint_penalty(card)

    # P52-ARCH-4: cost_as_effect_flag自动检测
    # 检测规则：effect产出价值<0.5 且 cost动作可通过TI桥接触发≥1个D中卡
    _detect_cost_as_effect(card, deck)
    apply_cost_as_effect_modifications(card, deck)

    icp = clamp(total * ICP_SCALE_FACTOR, 0, 10)
    return round(icp, 1)
