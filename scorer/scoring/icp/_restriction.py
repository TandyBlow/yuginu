from model.card import get_trigger_condition

"""_restriction — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from typing import List

from model.card import (
    Card, ROW_MAIN,
    iter_effect_groups_full, meta_value,
)


# ===== 资源转换效率bonus（§3.4.2） =====


def _resource_conversion_bonus(card: Card) -> float:
    """付出→收益链条的投入产出比"""
    has_self_destruct = False
    has_grave_trigger = False
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            if any(a.type == "DESTROY" for a in atoms) and meta_value(full, 'MANDATORY', False):
                has_self_destruct = True
        if tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED"):
            has_grave_trigger = True

    if has_self_destruct and has_grave_trigger:
        input_cost = 1.0 + 1.5  # 手卡 + 通召权
        output_value = sum(
            sum(a.base_value for a in atoms if not a.is_multiplier)
            for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN)
            if get_trigger_condition(full).name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED")
        )
        net_efficiency = output_value / max(input_cost, 0.5)
        if net_efficiency >= 2.0:
            return 1.5
        elif net_efficiency >= 1.0:
            return 0.8
        elif net_efficiency >= 0.5:
            return 0.3
    return 0.0


# ===== P57-FIX-2: 效果副作用自毁成本 =====


def _cross_effect_constraint_penalty(card: Card) -> float:
    """Effect[i]的限制产出→封锁Effect[j]触发条件
    
    P51-ARCH-3: 三类约束传播模式
    模式1: 攻击限制→攻击宣言触发失效
    模式2: 条件性自身行为限制/不能发动效果→ON_*触发失效
    模式3: 召唤限制→召唤触发失效
    """
    penalty = 0.0
    row = list(iter_effect_groups_full(card, ROW_MAIN))
    for i, (_, full_i, atoms_i) in enumerate(row):
        # 收集mi的锁类型
        _locks_i = [a.declaration_payload for a in full_i if a.type == 'SELF_LOCK']
        ei_lock_types = {lock.lock_type for lock in _locks_i if lock.scope != 'OPPONENT_ONLY'}
        has_activation_lock = bool(ei_lock_types & {
            'LOCK_NO_MONSTER_EFFECT', 'LOCK_ACTIVATE_SPELL',
            'LOCK_ACTIVATE_TRAP', 'LOCK_ACTIVATE_SPELL_TRAP'
        })
        has_summon_lock = bool(ei_lock_types & {
            'LOCK_NO_SS_AT_ALL', 'LOCK_NO_SS_FROM_DECK',
            'LOCK_NO_SS_FROM_EXTRA', 'LOCK_NO_SS_FROM_GY',
            'LOCK_NO_SS_FROM_HAND', 'LOCK_NO_NORMAL_SUMMON'
        })

        for a in atoms_i:
            # ===== 模式1: 攻击限制→攻击宣言触发失效 =====
            # SELF_BEHAVIOR_RESTRICTION（条件性不能攻击）
            if a.type == 'SELF_BEHAVIOR_RESTRICTION':
                for j, (_, full_j, _) in enumerate(row):
                    if i == j: continue
                    if get_trigger_condition(full_j).name == 'ON_ATTACK_DECLARED':
                        penalty += 0.15
            # NEGATIVE_AURA（不能攻击）→同样封锁攻击触发
            if a.type == 'NEGATIVE_AURA':
                for j, (_, full_j, _) in enumerate(row):
                    if i == j: continue
                    if get_trigger_condition(full_j).name == 'ON_ATTACK_DECLARED':
                        penalty += 0.2

        # ===== 模式2: 不能发动效果→ON_*触发失效 =====
        # 通过self_lock或SELF_BEHAVIOR_RESTRICTION检测
        blocked_effect_triggers = {
            'IGNITION', 'CONDITIONAL_IGNITION_FROM_HAND',
            'CONDITIONAL_IGNITION_FROM_GY', 'CONDITIONAL_IGNITION_FROM_HAND_GY',
            'CONDITIONAL_IGNITION_FROM_BANISH', 'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE'
        }
        if has_activation_lock:
            for j, (_, full_j, _) in enumerate(row):
                if i == j: continue
                if get_trigger_condition(full_j).name in blocked_effect_triggers:
                    penalty += 0.30
        # 额外检测: SELF_BEHAVIOR_RESTRICTION涉及'不能发动效果'变体（sub_type=SELF_CANNOT_ACTIVATE）
        for a in atoms_i:
            if a.type == 'SELF_BEHAVIOR_RESTRICTION' and a.sub_type == 'SELF_CANNOT_ACTIVATE':
                for j, (_, full_j, _) in enumerate(row):
                    if i == j: continue
                    if get_trigger_condition(full_j).name in blocked_effect_triggers:
                        penalty += 0.25

        # ===== 模式3: 召唤限制→召唤触发失效 =====
        blocked_summon_triggers = {
            'ON_SUMMON', 'ON_SPECIAL_SUMMON', 'ON_NORMAL_SUMMON', 'ON_FLIP_SUMMON'
        }
        if has_summon_lock:
            for j, (_, full_j, _) in enumerate(row):
                if i == j: continue
                if get_trigger_condition(full_j).name in blocked_summon_triggers:
                    penalty += 0.40  # 召唤方式被封锁→完全无法触发
    return min(penalty, 1.0)


# ===== §3.4: self_enabling_chain_bonus（自设置链条） =====
