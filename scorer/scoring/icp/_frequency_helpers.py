from model.card import get_trigger_condition

"""_frequency_helpers — 由 _frequency.py 二次拆出"""

import re

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP, TYPE_SPIRIT

from model.card import (
    Card, Effect, FrequencyRestriction,

)


def get_frequency_decl(effect: Effect):
    """从效果的 FREQUENCY_RESTRICTION 乘数原子读频率声明；无原子 → None（= NO_RESTRICTION）。"""
    for a in effect.atoms:
        if a.type == "FREQUENCY_RESTRICTION":
            return a.declaration_payload
    return None


def calculate_resource_bound(effect: Effect, card: Card) -> float:
    """
    RESOURCE_BOUNDED计算：1.0 + 0.3×(max_uses-1), 上限×2.0
    """
    max_uses = 2
    m_max = re.search(r'最多[まで]?(\d+)', effect.effect_text + effect.condition_text)
    if m_max:
        max_uses = max(int(m_max.group(1)), 2)
    resource_mult = 1.0 + 0.3 * (max_uses - 1)
    return min(resource_mult, 2.0)


def has_ss_self_atom(effect: Effect) -> bool:
    """检查效果是否包含SS_SELF类主动特召原子"""
    ss_self_types = {"SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY",
                     "SS_SELF_FROM_BANISH"}
    return any(a.type in ss_self_types for a in effect.atoms)


def is_grave_recovery_effect(effect: Effect) -> bool:
    """检查是否为墓地触发回收效果"""
    grave_recovery_triggers = {"ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED"}
    tc_str = get_trigger_condition(effect).name if hasattr(get_trigger_condition(effect), 'name') else ""
    if tc_str not in grave_recovery_triggers:
        return False
    recovery_types = {"RECOVER_TO_HAND", "RECOVER_TO_FIELD", "RECOVER_TO_DECK"}
    return any(a.type in recovery_types for a in effect.atoms)


def check_physical_one_time(effect: Effect, card: Card) -> bool:
    """
    检查是否为物理一次性效果（P35/P36/P42-GAP-5）：
    - 额外卡组特殊召唤触发 + 自身约束
    - 通常召唤触发 + 自身破坏约束
    - Spirit回手
    - 不可逆离场触发 + 无自身回收
    """
    extra_deck_triggers = {
        "ON_XYZ_SUMMON", "ON_SYNCHRO_SUMMON", "ON_FUSION_SUMMON",
        "ON_LINK_SUMMON", "ON_RITUAL_SUMMON",
    }
    normal_summon_triggers = {"ON_SUMMON", "ON_NORMAL_SUMMON"}
    physical_one_shot_triggers = extra_deck_triggers | normal_summon_triggers
    tc_str = get_trigger_condition(effect).name if hasattr(get_trigger_condition(effect), 'name') else ""
    combined_text = effect.condition_text + effect.effect_text
    if tc_str in physical_one_shot_triggers and '这张卡' in combined_text:
        if tc_str in extra_deck_triggers or '这张卡破坏' in combined_text:
            return True
    # P42-GAP-5: Spirit回手
    if bool(card.ctype & TYPE_SPIRIT):
        if any(a.type == "SELF_RETURN_TO_HAND" for a in effect.atoms):
            return True
    # 不可逆离场触发 + 无自身回收
    irreversible_triggers = {
        "ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED",
        "ON_SENT_TO_GY", "ON_BANISHED", "ON_TRIBUTED", "ON_USED_AS_MATERIAL",
    }
    if tc_str in irreversible_triggers:
        self_recovery_types = {
            "SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY",
            "RECOVER_TO_HAND", "RECOVER_TO_FIELD", "RECOVER_TO_DECK",
            "SELF_RETURN_TO_HAND",
        }
        has_self_recovery = any(a.type in self_recovery_types for a in effect.atoms)
        if not has_self_recovery:
            return True
    return False


def aggregate_frequency_multiplier(effect: Effect, card: Card) -> float:
    """
    聚合所有频率约束，取最严格的（最低值）。
    约束来源优先级：
    1. 物理一次性（physical_one_time）：×1.0
    2. HARD_OPT_CARDNAME / HARD_OPT_PER_EFFECT：×1.0
    3. ONE_TIME_USE（魔陷天然）：×1.0
    4. RESOURCE_BOUNDED（素材/指示物限制）：resource_multiplier
    5. NO_RESTRICTION：×2.0（默认）

    核心规则：所有约束取min。
    """
    multipliers = []

    # 魔陷天然一次性
    if card.ctype & (TYPE_SPELL | TYPE_TRAP):
        multipliers.append(1.0)

    # 文本频率声明
    freq_map = {
        "HARD_OPT_CARDNAME": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH": 1.0,
        "HARD_OPT_CARDNAME_VARIANT_LAUNCH_SELF_REF": 1.0,
        "HARD_OPT_PER_EFFECT": 1.0,
        "CHOOSE_ONE_PER_TURN": 1.0,
        "ONE_TIME_USE": 1.0,
        "SOFT_OPT": 1.5,
        "NO_RESTRICTION": 2.0,
    }
    freq_decl = get_frequency_decl(effect)
    freq_str = freq_decl.name if freq_decl is not None else "NO_RESTRICTION"
    if freq_str in freq_map:
        multipliers.append(freq_map[freq_str])

    # RESOURCE_BOUNDED计算
    if freq_str == "RESOURCE_BOUNDED":
        resource_limit = calculate_resource_bound(effect, card)
        multipliers.append(resource_limit)

    # 物理一次性修正（P35/P36/P42-GAP-5）
    physical_one_time = check_physical_one_time(effect, card)
    if physical_one_time:
        multipliers.append(1.0)

    # NO_RESTRICTION特殊修正
    if freq_str == "NO_RESTRICTION":
        # SS_SELF类主动效果默认折扣×1.5（P24-G13）
        if has_ss_self_atom(effect) and card.ctype & TYPE_MONSTER:
            multipliers.append(1.5)
        # 墓地触发回收效果物理约束×1.5（P36）
        if is_grave_recovery_effect(effect):
            multipliers.append(1.5)

    if not multipliers:
        return 1.0

    return min(multipliers)


