"""_core — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Tuple

from model.card import (
    Card, Effect, TriggerCondition,
    declaration_pairs, ROW_MAIN, ROW_PENDULUM,
)
from database.card_db import TYPE_NORMAL, TYPE_PENDULUM
from probability_tables import (
    ICP_SCALE_FACTOR, FIELD_STATE_CONSTRAINT_PENALTIES,
)
from utils import clamp


from ._effect_icp_core import calculate_effect_icp
from ._effect_icp_post import _accumulate_costs_icp
from ._effect_icp_mult import _compute_effect_multipliers
from ._body_stats import _calculate_battle_stat_icp, normal_monster_icp_path
from ._cost_as_effect_detect import _detect_cost_as_effect
from ._shared_resource import _shared_resource_penalty
from ._restriction import (_use_restriction_penalty, _resource_conversion_bonus, _cross_effect_constraint_penalty)
from ._self_destruct import _post_success_self_destruct_cost, _self_destruct_design_cost
from ._self_lock import _apply_self_lock_penalty
from ._meta_synergy import _meta_effect_grant_bonus
from ._shared_opt import _shared_opt_adjustment
from ._synergy_bonuses import _self_enabling_chain_bonus, _cost_reuse_bonus
from ._cost_as_effect import apply_cost_as_effect_modifications

def calculate_icp(card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算D₁ ICP（0~10）
    P52-ARCH-4: deck参数用于cost_as_effect_flag的精确检测
    P37-FIX: 通常怪兽替代ICP路径（§3.4.4）
    """
    # §3.4.4: 通常怪兽替代ICP计算路径
    if card.ctype & TYPE_NORMAL:
        has_non_empty_effects = any(
            eff.atoms for eff in card.ceffects[ROW_MAIN] if eff.atoms
        )
        if not has_non_empty_effects:
            return normal_monster_icp_path(card)

    total = 0.0

    # §7 EFF分子复用：累计本卡ICP中已扣的cost总额（负值），供EFF分子加回避免双重扣分
    # 路径与calculate_effect_icp内部的_accumulate_costs_icp完全一致（含timing/freq折扣）
    card.icp_cost_total = 0.0
    for _eff in card.ceffects[ROW_MAIN] + card.ceffects[ROW_PENDULUM]:
        if _eff.trigger_condition in (
            TriggerCondition.RITUAL_CONDITION,
            TriggerCondition.SUMMON_RULE,
            TriggerCondition.NAME_TREATED_AS_ARCHETYPE,
            TriggerCondition.NAME_TREATED_AS_SPECIFIC_CARD,
            TriggerCondition.USE_RESTRICTION,
        ):
            continue
        if not _eff.costs:
            continue
        (_fq, _tm, _sm, _tw, _mm) = _compute_effect_multipliers(_eff, card)[:5]
        card.icp_cost_total += _accumulate_costs_icp(_eff, card, _tm, _fq)

    # === 怪兽效果（含P45 CHOOSE_ONE max聚合） ===
    # 先计算所有效果的ICP，再按choose_one_group_id分组
    _eff_icp_cache: List[Tuple[Effect, float]] = []
    for effect in card.ceffects[ROW_MAIN]:
        if effect.trigger_condition in (
            TriggerCondition.RITUAL_CONDITION,
            TriggerCondition.SUMMON_RULE,
            TriggerCondition.NAME_TREATED_AS_ARCHETYPE,
            TriggerCondition.NAME_TREATED_AS_SPECIFIC_CARD,
            TriggerCondition.USE_RESTRICTION,  # handled by _use_restriction_penalty separately
        ):
            continue
        eff_value = calculate_effect_icp(effect, card, deck)
        _eff_icp_cache.append((effect, eff_value))

    # P45: CHOOSE_ONE_PER_TURN组效应取max聚合，其余正常求和
    _choose_one_groups: Dict[int, List[float]] = {}
    for effect, eff_value in _eff_icp_cache:
        gid = effect.choose_one_group_id
        if gid is not None:
            _choose_one_groups.setdefault(gid, []).append(eff_value)
        else:
            total += eff_value

    for gid, values in _choose_one_groups.items():
        if len(values) >= 2:
            # §3.3: max(各子项ICP) + flexibility_bonus
            # flexibility_bonus = 0.3 × (num_options - 1)
            flexibility_bonus = 0.3 * (len(values) - 1)
            total += max(values) + flexibility_bonus
        elif len(values) == 1:
            total += values[0]

    # P28: USE_RESTRICTION 惩罚（独立于常规ICP，在deck层面计算冲突）
    total += _use_restriction_penalty(card, deck)

    # === P57-ARCH-1: 灵摆效果独立解析和计分 ===
    for effect in card.ceffects[ROW_PENDULUM]:
        if effect.trigger_condition in (
            TriggerCondition.RITUAL_CONDITION,
            TriggerCondition.SUMMON_RULE,
            TriggerCondition.NAME_TREATED_AS_ARCHETYPE,
            TriggerCondition.NAME_TREATED_AS_SPECIFIC_CARD,
            TriggerCondition.USE_RESTRICTION,  # handled by _use_restriction_penalty separately
        ):
            continue
        eff_value = calculate_effect_icp(effect, card, deck)
        total += eff_value

    # 所有怪兽添加身板价值
    if card.ctype & TYPE_MONSTER:
        total += _calculate_battle_stat_icp(card)

    # P57-FIX-6: 灵摆刻度base_value（ICP仅保留"能力标签"固定贡献）
    if card.ctype & TYPE_PENDULUM:
        total += 1.0  # pendulum_scale_base_value=1.0

    # 共享资源池竞争惩罚（§3.4 ISSUE-1）
    total -= _shared_resource_penalty(card)

    # 设计性自毁成本（§3.4.1）
    total -= _self_destruct_design_cost(card)

    # P57-FIX-2: 效果副作用自毁成本
    total -= _post_success_self_destruct_cost(card)

    # §3.2.1 K3: CounterATK 指示物驱动动态ATK
    for e in card.ceffects[ROW_MAIN]:
        for a in e.atoms:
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

    # P56-ARCH-3: 指名卡依赖度折扣——需要deck参数，此处作为独立函数暴露
    # 实际调用需在score_card中传入deck后应用
    # named_card_dependency_score(card, deck) 在score_card/syn计算阶段调用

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
            for effect in card.ceffects[ROW_MAIN]:
                if effect.trigger_condition == TriggerCondition.FIELD_ARCHETYPE_LIMIT:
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
                    e.trigger_condition == TriggerCondition.NAME_ON_FIELD_LIMIT
                    for e in card.ceffects[ROW_MAIN]
                ) or archetype == card.cname
                if not _is_name_limit:
                    penalty = FIELD_STATE_CONSTRAINT_PENALTIES.get('FIELD_ARCHETYPE_LIMIT', -1.5)
                    penalty += (limit - 1) * 0.5
                    total += penalty
        # 检查是否有NAME_ON_FIELD_LIMIT效果
        for effect in card.ceffects[ROW_MAIN]:
            if effect.trigger_condition == TriggerCondition.NAME_ON_FIELD_LIMIT:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
                break
        else:
            # P??-FIX: 无NAME_ON_FIELD_LIMIT效果时，检查field_slot_limits是否含自名（如「才能发动」卡）
            if _slot_limits and card.cname in _slot_limits:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
        for effect in card.ceffects[ROW_MAIN]:
            if effect.trigger_condition == TriggerCondition.CARD_TYPE_ON_FIELD_LIMIT:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('CARD_TYPE_ON_FIELD_LIMIT', -2.0)
                break

    # P54-FIX-5: 共享OPT效果max聚合调整（§2.5 spec对齐：SHARED_OPT_MAX模式）
    total += _shared_opt_adjustment(card, deck)

    # P51-ARCH-3: 跨效果约束传播——Effect[i]限制产出→封锁Effect[j]触发
    total -= _cross_effect_constraint_penalty(card)

    # P52-ARCH-4: cost_as_effect_flag自动检测
    # 检测规则：effect产出价值<0.5 且 cost动作可通过TI桥接触发≥1个D中卡
    _detect_cost_as_effect(card, deck)
    apply_cost_as_effect_modifications(card, deck)

    icp = clamp(total * ICP_SCALE_FACTOR, 0, 10)
    return round(icp, 1)
