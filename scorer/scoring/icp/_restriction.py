from model.card import get_trigger_condition

"""_restriction — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

import re
from typing import List, Optional

from model.card import (
    Card, Effect, TriggerCondition, CostAtom, ROW_MAIN,

)


def _use_restriction_penalty(card: Card, deck: Optional[List[Card]]) -> float:
    """§4.3: USE_RESTRICTION 使用方式限制惩罚
    惩罚 = base_penalty × conflict_ratio × duration_modifier
    基础 = 0.5 + 0.2×禁止方式数（§4.3 公式）

    区分两类USE_RESTRICTION:
    1) 禁止型: "不能作为...素材" — 卡牌不能被用作素材，全额惩罚
    2) 条件约束型: "作为...素材...必须是" — 卡牌可以用作素材，但有条件，极低惩罚
    """
    from probability_tables import DURATION_MODIFIERS
    total_penalty = 0.0
    for effect in card.ceffects[ROW_MAIN]:
        if get_trigger_condition(effect) != TriggerCondition.USE_RESTRICTION:
            continue
        text = effect.effect_text
        # 禁止型: 卡牌不能被用作某种素材
        forbidden_methods = 0
        for kw in ['同调素材', '融合素材', '超量素材', '链接素材', 'XYZ素材',
                    '同调召唤', '融合召唤', '超量召唤', '链接召唤', '连接召唤']:
            if kw in text:
                forbidden_methods += 1
        base_penalty = 0.5 + 0.2 * max(forbidden_methods, 1)
        # 冲突率：D中有多少卡需要C作为素材
        conflict = 0.0
        if deck:
            for other in deck:
                if other.cname == card.cname:
                    continue
                for o_eff in other.ceffects[ROW_MAIN]:
                    tc_name = get_trigger_condition(o_eff).name if hasattr(get_trigger_condition(o_eff), 'name') else ''
                    if tc_name in ("SUMMON_RULE", "INHERENT_SUMMON", "RITUAL_CONDITION"):
                        continue
                    # 检查other是否可能使用C作为素材
                    if any(a.type in ("SS_FROM_EXTRA_DECK", "FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON")
                           for a in o_eff.atoms):
                        conflict += 0.3
            conflict = min(conflict / max(len(deck), 1), 1.0)
        else:
            conflict = 0.5  # 无deck时使用默认值
        duration_mod = DURATION_MODIFIERS.get(getattr(effect, 'restriction_duration', 'PERMANENT'), 1.0)
        total_penalty -= base_penalty * conflict * duration_mod
    return total_penalty


# ===== 资源转换效率bonus（§3.4.2） =====


def _resource_conversion_bonus(card: Card) -> float:
    """付出→收益链条的投入产出比"""
    has_self_destruct = False
    has_grave_trigger = False
    for eff in card.ceffects[ROW_MAIN]:
        tc_name = get_trigger_condition(eff).name if hasattr(get_trigger_condition(eff), 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            if any(a.type == "DESTROY" for a in eff.atoms) and eff.is_mandatory:
                has_self_destruct = True
        if tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED"):
            has_grave_trigger = True

    if has_self_destruct and has_grave_trigger:
        input_cost = 1.0 + 1.5  # 手卡 + 通召权
        output_value = sum(
            sum(a.base_value for a in eff.atoms if not a.is_multiplier)
            for eff in card.ceffects[ROW_MAIN]
            if get_trigger_condition(eff).name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED")
        )
        net_efficiency = output_value / max(input_cost, 0.5)
        if net_efficiency >= 2.0:
            return 1.5
        elif net_efficiency >= 1.0:
            return 0.8
        elif net_efficiency >= 0.5:
            return 0.3
    return 0.0


def _extract_costs_for_icp(effect: Effect) -> List[CostAtom]:
    """取effect的costs（兼容同名函数）"""
    return effect.costs


# ===== P57-FIX-2: 效果副作用自毁成本 =====


def _cross_effect_constraint_penalty(card: Card) -> float:
    """Effect[i]的限制产出→封锁Effect[j]触发条件
    
    P51-ARCH-3: 三类约束传播模式
    模式1: 攻击限制→攻击宣言触发失效
    模式2: 条件性自身行为限制/不能发动效果→ON_*触发失效
    模式3: 召唤限制→召唤触发失效
    """
    penalty = 0.0
    for i, ei in enumerate(card.ceffects[ROW_MAIN]):
        # 收集ei的锁类型
        ei_lock_types = {lock.lock_type for lock in ei.self_lock if lock.scope != 'OPPONENT_ONLY'}
        has_activation_lock = bool(ei_lock_types & {
            'LOCK_NO_MONSTER_EFFECT', 'LOCK_ACTIVATE_SPELL',
            'LOCK_ACTIVATE_TRAP', 'LOCK_ACTIVATE_SPELL_TRAP'
        })
        has_summon_lock = bool(ei_lock_types & {
            'LOCK_NO_SS_AT_ALL', 'LOCK_NO_SS_FROM_DECK',
            'LOCK_NO_SS_FROM_EXTRA', 'LOCK_NO_SS_FROM_GY',
            'LOCK_NO_SS_FROM_HAND', 'LOCK_NO_NORMAL_SUMMON'
        })

        for a in ei.atoms:
            # ===== 模式1: 攻击限制→攻击宣言触发失效 =====
            # SELF_BEHAVIOR_RESTRICTION（条件性不能攻击）
            if a.type == 'SELF_BEHAVIOR_RESTRICTION':
                for j, ej in enumerate(card.ceffects[ROW_MAIN]):
                    if i == j: continue
                    if get_trigger_condition(ej).name == 'ON_ATTACK_DECLARED':
                        penalty += 0.15
            # NEGATIVE_AURA（不能攻击）→同样封锁攻击触发
            if a.type == 'NEGATIVE_AURA':
                for j, ej in enumerate(card.ceffects[ROW_MAIN]):
                    if i == j: continue
                    if get_trigger_condition(ej).name == 'ON_ATTACK_DECLARED':
                        penalty += 0.2

        # ===== 模式2: 不能发动效果→ON_*触发失效 =====
        # 通过self_lock或SELF_BEHAVIOR_RESTRICTION检测
        blocked_effect_triggers = {
            'IGNITION', 'CONDITIONAL_IGNITION_FROM_HAND',
            'CONDITIONAL_IGNITION_FROM_GY', 'CONDITIONAL_IGNITION_FROM_HAND_GY',
            'CONDITIONAL_IGNITION_FROM_BANISH', 'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE'
        }
        if has_activation_lock:
            for j, ej in enumerate(card.ceffects[ROW_MAIN]):
                if i == j: continue
                if get_trigger_condition(ej).name in blocked_effect_triggers:
                    penalty += 0.30
        # 额外检测: SELF_BEHAVIOR_RESTRICTION涉及'不能发动效果'变体（sub_type=SELF_CANNOT_ACTIVATE）
        for a in ei.atoms:
            if a.type == 'SELF_BEHAVIOR_RESTRICTION' and a.sub_type == 'SELF_CANNOT_ACTIVATE':
                for j, ej in enumerate(card.ceffects[ROW_MAIN]):
                    if i == j: continue
                    if get_trigger_condition(ej).name in blocked_effect_triggers:
                        penalty += 0.25

        # ===== 模式3: 召唤限制→召唤触发失效 =====
        blocked_summon_triggers = {
            'ON_SUMMON', 'ON_SPECIAL_SUMMON', 'ON_NORMAL_SUMMON', 'ON_FLIP_SUMMON'
        }
        if has_summon_lock:
            for j, ej in enumerate(card.ceffects[ROW_MAIN]):
                if i == j: continue
                if get_trigger_condition(ej).name in blocked_summon_triggers:
                    penalty += 0.40  # 召唤方式被封锁→完全无法触发
    return min(penalty, 1.0)


# ===== §3.4: self_enabling_chain_bonus（自设置链条） =====
