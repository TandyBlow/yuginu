from model.card import effect_heads
from model.card import get_trigger_condition, get_trigger_decl

"""vul_prologue — 由 mat.py 拆出(surgery 后切片)"""

from database.card_db import TYPE_MONSTER, TYPE_PENDULUM
from math import comb
import re

from model.card import Card, TriggerCondition, ROW_MAIN, iter_effect_groups_full, all_atoms, meta_value
from utils import clamp

from ._common import _profile_opponent

def _vul_prologue(card, opp, profile, ctx, score):
    profile = _profile_opponent(opp)
    score = 5.0
    
    # P57-FIX-5: 灵摆对局特性——灵摆区卡片脆弱性与怪兽区不同
    is_pendulum = card.ctype & TYPE_PENDULUM
    if is_pendulum:
        # 灵摆区卡片不受怪兽战斗/效果影响，但可被S/T去除
        # 对手S/T去除密度影响
        st_removal_density = profile.get("spell_count", 0) / max(len(opp), 1)
        score -= st_removal_density * 0.5  # S/T去除威胁
        # 灵摆怪兽离场去额外卡组→对墓地除外/封印免疫
        has_gy_hate = any(
            "墓地" in (m.effect_text + m.condition_text) and ("除外" in m.effect_text or "不能" in m.effect_text)
            for c in opp for m in effect_heads(c, ROW_MAIN)
        )
        if has_gy_hate:
            score += 0.8  # 灵摆离场去额外→免疫墓地针对
        # 对手有"增殖的G"类手坑→灵摆召唤更危险
        has_maxx_c_like = any(
            "抽" in (m.effect_text + m.condition_text) and "特殊召唤" in (m.effect_text + m.condition_text)
            for c in opp for m, full, _ in iter_effect_groups_full(c, ROW_MAIN) if meta_value(full, 'SPELL_SPEED', 1) >= 2
        )
        if has_maxx_c_like:
            score -= 1.5  # 灵摆一次性铺场→对手抽更多

    # P48-FIX-4: designed_floater 检测
    # 触发∈{被破坏/送墓/除外/解放} + 产出正面价值(特召/检索/抽卡等) + 自身低ATK/DEF → 设计性脆弱
    # P49-FIX-7扩展：GY-watcher模式（activation_source=GY + 非自身主语触发）也属于designed_floater
    is_designed_floater = False
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        tc_name = get_trigger_condition(full).name if hasattr(get_trigger_condition(full), 'name') else str(get_trigger_condition(full))
        floater_triggers = {"ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED",
                           "ON_SENT_TO_GY", "ON_BANISHED", "ON_TRIBUTED"}
        # P49-FIX-7: 检查标准离场触发 或 GY-watcher模式（非自身主语触发+GY发动源+SELF_IN_GY约束）
        gy_watcher_triggers = {"ON_BATTLE_DESTROYED_MONSTER_ALL",
                               "ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER"}
        is_gy_watcher_trigger = (
            meta_value(full, 'ACTIVATION_SOURCE', None) == 'GY'
            and tc_name in gy_watcher_triggers
            and get_trigger_decl(full).trigger_constraint is not None
            and ('SELF_IN_GY' in str(get_trigger_decl(full).trigger_constraint)
                 or 'GY' in str(get_trigger_decl(full).trigger_constraint))
        )
        if tc_name in floater_triggers or is_gy_watcher_trigger:
            positive_atoms = {"SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_BANISH", "SS_SELF_FROM_GY",
                            "SS_SELF_FROM_BANISH", "SEARCH_EXACT_NAME", "SEARCH_ARCHETYPE",
                            "SEARCH_ANY_CARD", "DRAW_PURE", "RECOVER_TO_HAND", "RECOVER_TO_FIELD",
                            "SS_FROM_HAND", "SS_FROM_EXTRA_DECK", "DESTROY", "BANISH", "BOUNCE",
                            # P49-FIX-7: 烧血也是正面产出（浮游设计意图）
                            "LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"}
            if any(a.type in positive_atoms for a in atoms):
                atk = card.catk or 0
                if atk < 1500:  # 低ATK = 易被战破，脆弱的本质是帮助触发
                    is_designed_floater = True
                    break

    # P52-FIX-4: IGNITION效果"出场即用"VUL豁免——提前检测
    # 怪兽被召唤后可立即发动效果兑现全部价值，对手即使战破它也无法阻止
    # gy_vul仅墓地脆弱性(通用0.65×2.0≈1.3的基础威胁)
    # 场上stat_vul_penalty=0，floodgate_flip_vul_penalty=0
    # 对手去除威胁值×0.20（仅反制"召唤被无效"可影响IGNITION效果）
    # 关键守卫：无视CompoundTrigger（无需存活到特定阶段）
    has_compound_trigger = any(
        get_trigger_decl(m).compound_trigger is not None for m in effect_heads(card, ROW_MAIN)
    )
    is_ignition_only = all(
        get_trigger_condition(m) in (
            TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
            TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.PASSIVE,
            TriggerCondition.PASSIVE_SUBSTITUTE,
        )
        for m in effect_heads(card, ROW_MAIN) if get_trigger_condition(m) != TriggerCondition.UNKNOWN
    ) and any(card.ceffects) and not has_compound_trigger

    # P36新增·GAP修复：出场即自毁型怪兽 VUL 豁免检测
    # 条件：ON_SUMMON/ON_NORMAL_SUMMON触发 + DESTROY+OWN原子 + is_mandatory
    # 该怪兽出场后立即离场→场上脆弱性维度失去意义
    has_self_destruct_on_summon = False
    self_destruct_is_mandatory = False
    self_destruct_has_grave_outlet = False
    for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
        if get_trigger_condition(full) in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for a in atoms:
                if a.type in ("DESTROY", "DESTROY_MASS"):
                    target_own = getattr(a, 'target_owner', None)
                    if target_own == 'OWN':
                        has_self_destruct_on_summon = True
                        self_destruct_is_mandatory = bool(meta_value(full, 'MANDATORY', False))
                        break
            if has_self_destruct_on_summon:
                break
    if has_self_destruct_on_summon:
        # 检查是否有墓地触发效果作为价值的转化出口
        for m in effect_heads(card, ROW_MAIN):
            if get_trigger_condition(m) in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED_BY_OWN,
            ):
                self_destruct_has_grave_outlet = True
                break

    # P30-ISSUE-2: 计算有效ATK——纳入PASSIVE ATK增益（永续攻击力上升效果）
    # 当C有PASSIVE ATK_GAIN效果时，有效ATK = 基础ATK + PASSIVE增益
    # 仅考虑triggered_passive=False（真正的永续效果），排除"一次性触发→持续生效"复合模式
    effective_atk = card.catk
    if card.ctype & TYPE_MONSTER and not is_ignition_only:
        for m, full, atoms in iter_effect_groups_full(card, ROW_MAIN):
            if get_trigger_condition(full) in (
                TriggerCondition.PASSIVE,
                TriggerCondition.PASSIVE_SUBSTITUTE,
                TriggerCondition.PASSIVE_META_GRANT,
            ) and not meta_value(full, 'TRIGGERED_PASSIVE', False):
                for a in atoms:
                    if a.type and a.type == "ATK_GAIN_WHILE_ON_FIELD":
                        # AtomEffect 无 value 属性(仅 base_value/quantity)，
                        # 默认+500ATK（从base_value 0.38反推≈500/500*0.38）
                        effective_atk = (effective_atk or 0) + 500
                        break

    # P31-DISC-1: Floodgate-PASSIVE怪兽翻转连锁脆弱性检测
    # 低DEF + PASSIVE封锁卡被翻转→效果失效→战破的复合风险
    # P36豁免：出场即自毁怪兽不在场上持续存在，无LOCK效果可被翻转解除
    is_floodgate_flip_vul = False
    if card.ctype & TYPE_MONSTER and not is_ignition_only and not (has_self_destruct_on_summon and self_destruct_is_mandatory):
        has_passive_lock = any(
            get_trigger_condition(m) in (TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE)
            for m in effect_heads(card, ROW_MAIN)
        )
        if has_passive_lock:
            has_lock_atom = any(
                a.type and (a.type.startswith("LOCK") or a.type in (
                    "LOCK_SEARCH_DECK", "LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA",
                    "LOCK_SS_FROM_GY", "LOCK_DECK_TO_GY", "LOCK_ACTIVATE_SPELL",
                    "LOCK_ACTIVATE_TRAP", "LOCK_ACTIVATE_SPELL_TRAP", "LOCK_NO_SS_AT_ALL",
                ))
                for a in all_atoms(card, ROW_MAIN)
            )
            if has_lock_atom:
                def_val = card.def_value or 0
                # P31-DISC-1: 使用spec连续公式替代离散阈值
                # flip_vul_factor = (1500 - defense) / 1500
                # P_opponent_has_flip = 0.25
                # P_survive_after_flip = max(0, 1.0 - flip_vul_factor) = max(0, def/1500)
                # floodgate_flip_vul_penalty = P_opponent_has_flip × (1.0 - P_survive_after_flip) × 2.5
                if 0 < def_val < 1500:
                    flip_vul_factor = (1500 - def_val) / 1500.0
                    is_floodgate_flip_vul = True
                    P_opponent_has_flip = 0.25
                    floodgate_flip_vul_penalty = P_opponent_has_flip * flip_vul_factor * 2.5
                    # 复合折扣×0.85：叠加在stat_vul_penalty之上防止过度惩罚
                    score -= floodgate_flip_vul_penalty * 0.85
                elif def_val <= 0:
                    # DEF=0或未知→极脆弱
                    is_floodgate_flip_vul = True
                    # 等效公式：flip_vul_factor=1.0, penalty=0.25*1.0*2.5=0.625, 复合折扣×0.85
                    score -= 0.625 * 0.85
    ctx["is_designed_floater"] = is_designed_floater
    ctx["is_ignition_only"] = is_ignition_only
    ctx["has_self_destruct_on_summon"] = has_self_destruct_on_summon
    ctx["self_destruct_is_mandatory"] = self_destruct_is_mandatory
    ctx["effective_atk"] = effective_atk
    return score
