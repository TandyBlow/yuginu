from model.card import get_trigger_condition

"""_frequency — 由 icp.py 拆出(含 calculate_effect_icp 手术产物)"""

from database.card_db import TYPE_MONSTER, TYPE_SPIRIT, TYPE_FLIP
import re

from model.card import (
    Card, Effect, TriggerCondition, FrequencyRestriction,

)
from probability_tables import (
    FREQUENCY,
)




def _aggregate_frequency(effect: Effect, card: Card) -> float:
    """聚合所有频率约束 — min规则（§2.5）"""
    freq_atom = next((a for a in effect.atoms if a.type == "FREQUENCY_RESTRICTION"), None)
    if freq_atom is not None:
        freq_str = freq_atom.declaration_payload.name if hasattr(freq_atom.declaration_payload, 'name') else str(freq_atom.declaration_payload)
        mult = freq_atom.base_value if freq_atom.base_value else FREQUENCY.get(freq_str, 2.0)
    else:
        freq_str = "NO_RESTRICTION"
        mult = FREQUENCY.get("NO_RESTRICTION", 2.0)

    # P45-FIX: 通用min规则——所有频率限制取最严格值
    if effect.is_one_time_use:
        mult = min(mult, FREQUENCY.get("ONE_TIME_USE", 1.0))

    # RESOURCE_BOUNDED: 动态公式 1.0 + 0.3 × (max_uses - 1), 上限 ×2.0
    # 默认 max_uses=2 → ×1.3; 尝试从效果文本提取 max_uses
    # spec: 代破 max_uses=2→×1.3, 3→×1.6, 4+→×2.0
    if freq_str == "RESOURCE_BOUNDED":
        # 从效果文本中提取最大使用次数
        max_uses = 2  # 默认值
        m_max = re.search(r'最多[まで]?(\d+)', effect.effect_text + effect.condition_text)
        if m_max:
            max_uses = max(int(m_max.group(1)), 2)
        # 计算动态乘数
        resource_mult = 1.0 + 0.3 * (max_uses - 1)
        resource_mult = min(resource_mult, 2.0)  # 上限 ×2.0
        mult = min(mult, resource_mult)

    # NO_RESTRICTION → ×2.0
    # 但物理一次性修正可能降级

    # P35: 自身召唤触发 + 自身约束 → 物理一次性
    if freq_str == "NO_RESTRICTION":
        # P35基础白名单：额外卡组特殊召唤触发
        extra_deck_triggers = {
            "ON_XYZ_SUMMON", "ON_SYNCHRO_SUMMON", "ON_FUSION_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON",
        }
        # P36扩展·GAP-MEDIUM扩展：ON_SUMMON/ON_NORMAL_SUMMON加入白名单（需额外含"这张卡破坏"）
        normal_summon_triggers = {
            "ON_SUMMON", "ON_NORMAL_SUMMON",
        }
        physical_one_shot_triggers = extra_deck_triggers | normal_summon_triggers
        tc_str = get_trigger_condition(effect).name if hasattr(get_trigger_condition(effect), 'name') else ""
        if tc_str in physical_one_shot_triggers and '这张卡' in (effect.condition_text + effect.effect_text):
            if tc_str in extra_deck_triggers or '这张卡破坏' in (effect.condition_text + effect.effect_text):
                mult = min(mult, 1.0)

        # SS_SELF类主动效果默认折扣 ×1.5（P24-G13）
        ss_self_types = {"SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH"}
        if any(a.type in ss_self_types for a in effect.atoms) and card.ctype & TYPE_MONSTER:
            mult = min(mult, 1.5)

        # P51-FIX-3: ON_ATTACK_DECLARED物理频率上限——无多攻能力时最多1次/回合→×1.2
        if tc_str == "ON_ATTACK_DECLARED":
            has_multi_attack = any(a.type in ("MULTI_ATTACK", "EXTRA_ATTACK") for a in effect.atoms)
            if not has_multi_attack:
                mult = min(mult, 1.2)

        # P42-GAP-5: Spirit回手物理一次性
        if bool(card.ctype & TYPE_SPIRIT):
            if any(a.type == "SELF_RETURN_TO_HAND" for a in effect.atoms):
                mult = min(mult, 1.0)
        
        # P36: 墓地触发回收效果物理约束 ×1.5
        grave_recovery_triggers = {"ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED"}
        if tc_str in grave_recovery_triggers:
            recovery_types = {"RECOVER_TO_HAND", "RECOVER_TO_FIELD", "RECOVER_TO_DECK"}
            if any(a.type in recovery_types for a in effect.atoms):
                mult = min(mult, 1.5)

        # P48-FIX-3: 不可逆离场触发的物理一次性约束
        # 触发=不可逆离场事件(破坏/送墓/除外/解放/作为素材)且效果不回收自身→×1.0
        irreversible_triggers = {
            "ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED",
            "ON_SENT_TO_GY", "ON_BANISHED", "ON_TRIBUTED", "ON_USED_AS_MATERIAL"
        }
        if tc_str in irreversible_triggers:
            self_recovery_types = {
                "SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY",
                "RECOVER_TO_HAND", "RECOVER_TO_FIELD", "RECOVER_TO_DECK",
                "SELF_RETURN_TO_HAND"
            }
            has_self_recovery = any(a.type in self_recovery_types for a in effect.atoms)
            if not has_self_recovery:
                mult = min(mult, 1.0)  # 物理一次性：卡离开原地后不可再次触发

        # P47-FIX-6: PASSIVE_SUBSTITUTE（代破）使用RESOURCE_BOUNDED频率模型
        # §2.5: 代破默认max_uses=2 → ×1.3, 受HARD_OPT约束时取min
        if get_trigger_condition(effect) == TriggerCondition.PASSIVE_SUBSTITUTE:
            # 从效果文本提取max_uses（代破默认2）
            max_uses = 2
            m_max = re.search(r'最多[まで]?(\d+)', effect.effect_text + effect.condition_text)
            if m_max:
                max_uses = max(int(m_max.group(1)), 1)
            resource_mult = 1.0 + 0.3 * (max_uses - 1)
            resource_mult = min(resource_mult, 2.0)  # 上限 ×2.0
            mult = min(mult, resource_mult)

        # P66-FIX-2: 自除外效果(BANISH_SELF)的物理一次性约束
        # 当效果使卡自身离场（除外）时，即使触发条件不是不可逆事件，
        # 卡离开场地后也无法再次触发（卡已离场）→频率上限×1.0
        # 检测：原子类型为BANISH_SELF且效果文本含"这张卡...除外"模式
        if any(a.type == "BANISH_SELF" for a in effect.atoms):
            combined = (effect.condition_text or "") + (effect.effect_text or "")
            if re.search(r"这张卡.{0,40}除外", combined):
                mult = min(mult, 1.0)

    # P30-GAP-1: PASSIVE 永续效果 frequency_multiplier 显式拦截为 ×1.0
    # PASSIVE 效果持续生效，不存在每回合主动发起的频率概念
    # 例外(1): triggered_passive == True → 按触发源的频率规则处理（不应用此拦截）
    # 例外(2): LOCK 原子 → 通过 lock_score 独立路径计分，不适用此拦截
    # 例外(3): FLOATING 原子 (§3.2.1 I) → 通过 floating_score 独立路径计分，不适用此拦截
    # 例外(4): DESTROY_SUBSTITUTE 原子 → 通过 destroy_substitute_score 独立路径, 使用RESOURCE_BOUNDED频率模型
    #   （已在P47-FIX-6的NO_RESTRICTION块中处理, 不适用此拦截）
    has_lock_atom = any(a.type.startswith("LOCK_") for a in effect.atoms)
    has_floating_atom = any(a.type.startswith("FLOATING_") for a in effect.atoms)
    has_destroy_substitute_atom = any(a.type in ("DESTROY_SUBSTITUTE", "DESTROY_SUBSTITUTE_SEND_SELF",
                                            "DESTROY_SUBSTITUTE_TRIBUTE_SELF", "DESTROY_SUBSTITUTE_BANISH_SELF",
                                            "DESTROY_SUBSTITUTE_DETACH") for a in effect.atoms)
    if (
        not effect.triggered_passive
        and not has_lock_atom
        and not has_floating_atom
        and not has_destroy_substitute_atom
        and get_trigger_condition(effect) in (
            TriggerCondition.RITUAL_CONDITION,
            TriggerCondition.PASSIVE,
            TriggerCondition.PASSIVE_META_GRANT,
            TriggerCondition.PENDULUM_SCALE_PASSIVE,
            TriggerCondition.FIELD_ARCHETYPE_LIMIT,
            TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
        )
    ):
        mult = min(mult, 1.0)

    # P26-I2: FLIP 怪兽 frequency_multiplier 自动修正 ×1.5
    # FLIP怪兽效果可通过重新盖放→翻开多次重复使用被翻开的场合效果
    # 频率上限比普通怪兽高50%（×1.5 vs ×1.0），但不高于硬性频率限制
    if bool(card.ctype & TYPE_FLIP) and get_trigger_condition(effect) in (
        TriggerCondition.ON_FLIP,
        TriggerCondition.ON_FLIP_SUMMON,
    ):
        mult = min(mult, 1.5)

    return mult
