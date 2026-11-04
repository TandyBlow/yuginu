from model.card import get_trigger_condition

"""_role_score_bonus — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_TRAP
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, all_atoms, iter_effect_groups, iter_effect_groups_full,
    meta_value,

)
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL


from ._constants import _OTHER_ROLE_SCORES

def _calc_soft_endboard_bonus(card, roles, base):
    from ._role_score_core import _covers_other_monsters  # lazy import to break circular dep with _role_score_core
    # §5.5 R4软终端：PASSIVE保护效果覆盖其他怪兽时的附加role_score
    # spec: 每个保护性PASSIVE效果+0.5，上限+1.5
    # 仅在真正的EndBoard角色（NEGATE/REMOVAL/LOCK）不匹配时生效
    # "其他怪兽"判定：scope != SELF_ONLY 或 scopes_groups 中包含 ARCHETYPE/RACE/MONSTER_CARD_TYPE
    if "EndBoard" not in roles:
        soft_bonus = 0.0
        for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) == TriggerCondition.PASSIVE:
                for a in atoms:
                    if a.type and ("IMMUNE" in a.type or "UNAFFECTED" in a.type or a.type.startswith("DESTROY_SUBSTITUTE")) \
                            and _covers_other_monsters(a):
                        soft_bonus += 0.5
                        break  # 每个效果只计一次
        soft_bonus = min(soft_bonus, 1.5)
        base += soft_bonus
    return base


def _calc_passive_lock_bonus(card, base):
    # --- PASSIVE 型封锁（Floodgate）+ LOCK 原子：+0.5 / 每个 LOCK 原子 ---
    # 当 Card 有 PASSIVE + LOCK 原子时（已在 classify_roles_full 中被标记为 EndBoard）
    # role_score 贡献 +0.5 per LOCK 原子
    for _, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) == TriggerCondition.PASSIVE:
            for a in atoms:
                if a.type and a.type.startswith("LOCK"):
                    base += 0.5

    # --- 代破效果（DESTROY_SUBSTITUTE 及其子类型）：+0.5 / 每个代破原子 ---
    # spec: 每个代破原子视为"软阻抗"，role_score 附加 +0.5
    for a in all_atoms(card, ROW_MAIN):
        if a.type and a.type.startswith("DESTROY_SUBSTITUTE"):
            base += 0.5
    return base


def _calc_event_summon_bonus(card, deck, base):
    # --- 事件触发型出场卡的 EndBoard 隐性贡献（P17修复）：+0.3 ---
    # 若 C 的出场是事件触发型（ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON /
    # ON_XYZ_SUMMON / ON_LINK_SUMMON 等），其出场本身不产生阻抗但出场后的
    # 存在可成为对手需要处理的"场面威胁" → role_score 附加 +0.3
    # 在 D 中存在同调/融合/超量/链接等展开手段时生效
    event_summon_tcs_map = {
        TriggerCondition.ON_SYNCHRO_SUMMON: TYPE_SYNCHRO,
        TriggerCondition.ON_FUSION_SUMMON: TYPE_FUSION,
        TriggerCondition.ON_XYZ_SUMMON: TYPE_XYZ,
        TriggerCondition.ON_LINK_SUMMON: TYPE_LINK,
        TriggerCondition.ON_RITUAL_SUMMON: TYPE_RITUAL,
        TriggerCondition.ON_PENDULUM_SUMMON: None,  # special: check any ED monster
    }
    eff_tcs = {get_trigger_condition(full) for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)}
    matched_event_tc = next((tc for tc in event_summon_tcs_map if tc in eff_tcs), None)
    if matched_event_tc is not None:
        expected_bit = event_summon_tcs_map[matched_event_tc]
        if expected_bit is None:
            # 灵摆/仪式召唤：检查 D 中有任意额外卡组怪兽
            d_has_summon_means = any(
                c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)
                for c in deck
            )
        else:
            d_has_summon_means = any(c.ctype & expected_bit for c in deck)
        if d_has_summon_means:
            base += 0.3
    return base


def _calc_endboard_coverage(card, deck, roles, base):
    # --- 覆盖面评估（Coverage Spectrum，P0修复）---
    # EndBoard 角色的阻抗覆盖面决定其作为终端的实际价值。
    # counter_coverage 统计 C 的阻抗能响应哪些对方操作类型
    if "EndBoard" in roles:
        has_ss2 = any(meta_value(full, 'SPELL_SPEED', 1) >= 2 for _, full, _ in iter_effect_groups_full(card, ROW_MAIN))
        is_trap = card.ctype & TYPE_TRAP
        can_activate_opponent_turn = has_ss2 or is_trap

        counter_coverage = 0.0

        if can_activate_opponent_turn:
            all_atom_types = {a.type for a in all_atoms(card, ROW_MAIN) if a.type}
            has_negate_activation = any(t in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY", "NEGATE_EFFECT_AND_DESTROY") for t in all_atom_types)
            has_negate_any = any(t and t.startswith("NEGATE") for t in all_atom_types)
            has_removal = any(
                a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS")
                for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN) if meta_value(full, 'SPELL_SPEED', 1) >= 2 or (is_trap and meta_value(full, 'SPELL_SPEED', 1) >= 1)
                for a in atoms if a.type
            )
            has_lock = any(t and t.startswith("LOCK") for t in all_atom_types)

            # 能响应怪兽效果发动 → +1.0
            if has_negate_any or has_removal:
                counter_coverage += 1.0
            # 能响应魔法卡发动 → +0.8
            if has_negate_activation or has_negate_any:
                counter_coverage += 0.8
            # 能响应陷阱卡发动 → +0.6
            if has_negate_activation or has_negate_any:
                counter_coverage += 0.6
            # 能响应怪兽召唤/特殊召唤 → +1.0
            has_summon_response = any(t == "NEGATE_SUMMON" for t in all_atom_types) or (
                has_removal and any(
                    get_trigger_condition(full) in (
                        TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON,
                        TriggerCondition.ON_SPECIAL_SUMMON, TriggerCondition.ON_SYNCHRO_SUMMON,
                        TriggerCondition.ON_FUSION_SUMMON, TriggerCondition.ON_XYZ_SUMMON,
                        TriggerCondition.ON_LINK_SUMMON, TriggerCondition.ON_PENDULUM_SUMMON,
                        TriggerCondition.ON_FLIP_SUMMON, TriggerCondition.ON_ANY,
                    )
                    for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
                )
            )
            if has_summon_response:
                counter_coverage += 1.0
            # 能响应攻击宣言 → +0.5
            has_attack_response = any(
                get_trigger_condition(full) == TriggerCondition.ON_ATTACK_DECLARED
                for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
            ) or any(t in ("NEGATE_ATTACK", "DESTROY_ATTACKING") for t in all_atom_types)
            if has_attack_response:
                counter_coverage += 0.5
            # 持续型封锁（LOCK 原子）→ +1.5
            if has_lock:
                counter_coverage += 1.5

            counter_coverage = min(counter_coverage, 5.4)
            coverage_multiplier = counter_coverage / 5.4

        else:
            coverage_multiplier = 0.0

        # 覆盖面乘数只应用于 EndBoard 部分，不调整其他角色的 role_score
        endboard_component = _OTHER_ROLE_SCORES.get("EndBoard", 2.5)
        non_endboard = base - endboard_component
        adjusted_endboard = endboard_component * (0.25 + 0.75 * coverage_multiplier)
        base = non_endboard + adjusted_endboard
    return base
