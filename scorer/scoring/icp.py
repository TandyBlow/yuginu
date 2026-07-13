import re
"""
scoring/icp.py v2 — D₁ 单卡强度（增强版）
含共享资源池竞争、设计性自毁成本、资源转换效率bonus、频率聚合min规则
"""

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, TimingWord,
    AtomEffect, CostAtom, FrequencyRestriction,
)
from probability_tables import (
    TIMING_WORD, SPELL_SPEED, SOURCE_LOCATION, QUALITY, TIMING_WINDOW,
    FREQUENCY, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION,
    ATOM_BASE_VALUES, AND_COMPACT_PENALTY, TRIGGER_CONSTRAINT,
    ICP_SCALE_FACTOR, clamp, lookup_norm, ATK_NORM, DEF_NORM, LEVEL_NORM,
    STAT_EXPECT, SELF_LOCK_PENALTIES, DURATION_MODIFIERS,
)


def calculate_icp(card: Card) -> float:
    """计算D₁ ICP（0~10）"""
    total = 0.0

    for effect in card.effects:
        if effect.trigger_condition in (
            TriggerCondition.SUMMON_RULE,
            TriggerCondition.NAME_TREATED_AS_ARCHETYPE,
            TriggerCondition.NAME_TREATED_AS_SPECIFIC_CARD,
        ):
            continue
        eff_value = _calculate_effect_icp(effect, card)
        total += eff_value

    # 所有怪兽添加身板价值
    if card.card_type == CardType.MONSTER:
        total += _calculate_battle_stat_icp(card)

    # 共享资源池竞争惩罚（§3.4 ISSUE-1）
    total -= _shared_resource_penalty(card)

    # 设计性自毁成本（§3.4.1）
    total -= _self_destruct_design_cost(card)

    # §3.2.1 K3: CounterATK 指示物驱动动态ATK
    for e in card.effects:
        for a in e.atoms:
            if a.type == 'COUNTER_PLACE':
                total += 0.3 * 3  # 期望3个指示物

    # 资源转换效率bonus（§3.4.2）
    total += _resource_conversion_bonus(card)

    # 自肃扣分
    for effect in card.effects:
        for lock in effect.self_lock:
            penalty = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
            duration_mod = DURATION_MODIFIERS.get(lock.duration, 1.0)
            total += penalty * duration_mod

    icp = clamp(total * ICP_SCALE_FACTOR, 0, 10)
    return round(icp, 1)


def _calculate_battle_stat_icp(card: Card) -> float:
    """战斗身板ICP贡献（§3.2.1 X）"""
    atk_val = lookup_norm(ATK_NORM, card.atk)
    def_val = lookup_norm(DEF_NORM, card.def_value)
    level_val = LEVEL_NORM.get(card.level or 0, 0.3)
    stat_base = atk_val + def_val + level_val
    
    # 质量修正
    quality = 1.0
    if card.level and card.level in STAT_EXPECT:
        exp_atk, exp_def = STAT_EXPECT[card.level]
        atk = card.atk or 1500
        defv = card.def_value or 1500
        atk_dev = (atk - exp_atk) / max(exp_atk, 1)
        def_dev = (defv - exp_def) / max(exp_def, 1)
        composite_dev = 0.65 * atk_dev + 0.35 * def_dev
        quality = clamp(1.0 + composite_dev * 0.5, 0.6, 1.4)
    
    return stat_base * quality * 1.35  # timing: 1.0 × 1.35(主动修正)


def _calculate_effect_icp(effect: Effect, card: Card) -> float:
    """计算单个Effect的ICP贡献"""
    total = 0.0
    freq_mult = _aggregate_frequency(effect, card)
    timing_mult = _get_timing_window(effect)
    speed_mult = SPELL_SPEED.get(effect.spell_speed, 1.0)
    # P45-GAP-SURPRISE: 对方回合惊喜/干扰溢价
    if effect.spell_speed >= 2 and card.card_type == CardType.MONSTER:
        speed_mult *= 1.12  # 怪兽Quick Effect额外溢价

    tword_key = "IF"
    if effect.timing_word == TimingWord.WHEN: tword_key = "WHEN"
    elif effect.timing_word == TimingWord.AT_THE_MOMENT_OF: tword_key = "AT_THE_MOMENT_OF"
    tword_mult = TIMING_WORD.get(tword_key, 1.0)
    mandatory_mult = 1.1 if effect.is_mandatory else 1.0

    # PASSIVE_SUBSTITUTE 特殊处理
    if effect.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
        timing_mult = 1.0  # 代破始终适用
        speed_mult = 1.0

    # P47-SYSFIX-GAP14: PASSIVE效果VUL生存联动
    # 当触发条件是PASSIVE时，timing_window应受C自身VUL影响
    # C越脆弱，PASSIVE效果的有效持续时间越短
    if effect.trigger_condition == TriggerCondition.PASSIVE:
        # 估算VUL因子——基于ATK粗略估算（避免循环依赖）
        atk = card.atk or 1500
        if atk >= 3000: vul_factor = 0.95
        elif atk >= 2500: vul_factor = 0.90
        elif atk >= 2000: vul_factor = 0.80
        elif atk >= 1500: vul_factor = 0.70
        else: vul_factor = 0.55
        # PASSIVE光环怪兽额外脆弱：被去除=全队失保
        for a in effect.atoms:
            if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                vul_factor *= 0.85  # 光环怪兽战略价值高→对手优先去除
                break
        timing_mult *= vul_factor

    # P44-GAP-3A/B/C: opponent_self_select_discount — 对方自选去除打折
    opponent_self_select = bool(re.search(
        r'对方(?:必须)?从(?:自身|自己)的.{0,10}(?:除外|送去墓地|回到)',
        effect.condition_text + effect.effect_text
    )) or bool(re.search(
        r'对方(?:必须)?选.{0,10}(?:除外|破坏|回到)',
        effect.condition_text + effect.effect_text
    ))
    self_select_discount = 0.65 if opponent_self_select else 1.0

    for atom in effect.atoms:
        base = atom.base_value
        if base == 0.0 and atom.type in ATOM_BASE_VALUES:
            base = ATOM_BASE_VALUES[atom.type]
        if base == 0.0:
            continue

        quality = _calculate_quality(atom, card)
        source = _calculate_source(atom)
        if atom.rider == "IGNORE_SUMMON_COND":
            base *= 1.5
        if atom.quantity > 1:
            if atom.quantity >= 99:  # '全部' legacy fallback
                base *= 2.5  # 期望同时去除2~3张
            elif atom.quantity > 3:
                # 最多N — 上下界天花板
                cautious = max(1, atom.quantity // 2)
                ceil_ = atom.quantity
                weight = max(0.15, 0.30 - (atom.quantity - 4) * 0.05)  # N越大上限权重越低
                expected = 0.7 * cautious + weight * ceil_ + (0.3 - weight) * cautious
                base *= expected
            else:
                base *= atom.quantity

        # P47-SYSFIX-GAP1: 授予型保护（光环效果）base_value增强
        # 当protection_target==SCOPE_OTHERS时，保护价值×1.5~2.0（团队价值）
        if atom.protection_target == "SCOPE_ALL":
            base *= 2.0  # 全体保护（含自身）
        elif atom.protection_target == "SCOPE_OTHERS":
            base *= 1.6  # 仅保护他人，自身无保护
        
        # P47-SYSFIX-GAP2: 授予型保护的per-beneficiary频率折减
        if atom.per_beneficiary_frequency > 0:
            # 每个受益者每回合只能享受N次 → 对连续战破场景需打折
            base *= 0.85  # 非终身免疫，有单回合使用上限

        # P47-SYSFIX-GAP8: 响应型去除——在对方发动效果时响应性破坏
        # 窗口极窄但打断价值高 → base上调但timing下调
        if atom.is_responsive_removal:
            base *= 1.25  # 打断价值溢价

        # P42-GAP-5: Spirit回手原子物理频率约束已在_aggregate_frequency中处理
        # P43-GAP-2: Spirit ISD折扣已在acc.py中通过ritual_isd_adjustment处理

        atom_value = base * quality * source * speed_mult * timing_mult * tword_mult * freq_mult * mandatory_mult
        # P44-GAP-3: 对方自选去除折扣
        if atom.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"):
            atom_value *= self_select_discount
        # P45-DIV-FLEX: CHOOSE_ONE模态灵活性溢价
        if effect.frequency_restriction == FrequencyRestriction.CHOOSE_ONE_PER_TURN:
            atom_value *= 1.15  # 多选项可选=灵活性溢价15%
        total += atom_value

    for cost in effect.costs:
        total += _calculate_cost_penalty(cost)

    return total


def _aggregate_frequency(effect: Effect, card: Card) -> float:
    """聚合所有频率约束 — min规则（§2.5）"""
    freq_str = effect.frequency_restriction.name if hasattr(effect.frequency_restriction, 'name') else str(effect.frequency_restriction)
    mult = FREQUENCY.get(freq_str, 2.0)

    # NO_RESTRICTION → ×2.0
    # 但物理一次性修正可能降级

    # P35: 自身召唤触发 + 自身约束 → 物理一次性
    if freq_str == "NO_RESTRICTION":
        physical_one_shot_triggers = {
            "ON_SUMMON", "ON_NORMAL_SUMMON", "ON_XYZ_SUMMON", "ON_SYNCHRO_SUMMON",
            "ON_FUSION_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON",
        }
        tc_str = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
        if tc_str in physical_one_shot_triggers and '这张卡' in (effect.condition_text + effect.effect_text):
            mult = min(mult, 1.0)

        # SS_SELF类主动效果默认折扣 ×1.5（P24-G13）
        ss_self_types = {"SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH"}
        if any(a.type in ss_self_types for a in effect.atoms) and card.card_type == CardType.MONSTER:
            mult = min(mult, 1.5)

        # P42-GAP-5: Spirit回手物理一次性
        if (card.is_spirit or card.inferred_spirit):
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

    return mult


def _get_timing_window(effect: Effect) -> float:
    """时机窗口乘数"""
    tc = effect.trigger_condition
    tc_str = tc.name if hasattr(tc, 'name') else str(tc)
    base = TIMING_WINDOW.get(tc_str, 0.50)
    # §3.3 ON_CHAIN dynamic: 1/(X+2)
    if tc_str == "ON_CHAIN":
        chain_num = 2  # default chain link
        m = re.search(r'连锁(\d+)以上', effect.condition_text + effect.effect_text)
        if m: chain_num = int(m.group(1))
        base = 1.0 / (chain_num + 2)
    if tc_str in PROACTIVE_TRIGGERS:
        base *= PROACTIVE_TRIGGERS.get(tc_str, DEFAULT_PROACTIVE_CORRECTION)
    if effect.trigger_constraint:
        ct = effect.trigger_constraint.constraint_type
        if ct in TRIGGER_CONSTRAINT:
            base *= TRIGGER_CONSTRAINT[ct]
        else:
            base *= TRIGGER_CONSTRAINT.get("GENERIC_TRIGGER_CONSTRAINT", 0.85)
    # §2.4.1 exact: compound_timing = min(primary_prob, secondary_survival × 0.85)
    if effect.compound_trigger:
        from probability_tables import PHASE_SURVIVAL
        phase = effect.compound_trigger.secondary_constraint
        survival = PHASE_SURVIVAL.get(phase, 0.70)
        # P41-9: survival_VUL联动 — VUL越低存活越难
        base = min(base, survival * 0.85)
    if effect.alternative_trigger:
        alt_window = 1.0
        for opt in effect.alternative_trigger.triggers:
            p = opt.get('timing_window', 0.3)
            alt_window *= (1.0 - p)
        base = 1.0 - alt_window
    return clamp(base, 0.05, 1.0)


def _calculate_quality(atom: AtomEffect, card: Card) -> float:
    if not atom.scopes_groups:
        return 1.0
    quality = 1.0
    for scopes in atom.scopes_groups:
        gq = 1.0
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else "ANY"
            gq *= QUALITY.get(st, 1.0)
        if len(scopes) >= 2:
            gq *= AND_COMPACT_PENALTY ** (len(scopes) - 1)
        quality = min(quality, gq)
    # P47-FIX-4: 代破scope四层复合折扣
    if atom.type == "DESTROY_SUBSTITUTE" and atom.scopes_groups:
        # 代破保护范围越窄→价值越低，但保护精准度折扣比去除scope温和
        for scopes in atom.scopes_groups:
            for scope in scopes:
                st = scope.scope_type if hasattr(scope, 'scope_type') else ""
                if st == "RACE": quality *= 0.95  # 种族限定的代破仅5%折扣
                if st == "ATTRIBUTE": quality *= 0.95
                if st == "ARCHETYPE": quality *= 0.90  # 字段限定的代破10%折扣
                if scope.self_excluded: quality *= 0.92  # self_excluded
    return quality


def _calculate_source(atom: AtomEffect) -> float:
    """来源位置乘数 — 含NEGATE source_location区分(P45-GAP-NEGLOC)"""
    if atom.source_locations:
        multipliers = [SOURCE_LOCATION.get(loc, 1.0) for loc in atom.source_locations]
        return sum(multipliers) / len(multipliers)
    # P45-GAP-NEGLOC: NEGATE source_location区分
    if atom.type and atom.type.startswith("NEGATE"):
        # 从文本推断negate来源位置
        if hasattr(atom, 'negate_source') and atom.negate_source:
            return SOURCE_LOCATION.get(atom.negate_source, 1.0)
        # 默认：场上发动=1.0, 手卡=0.8, 墓地=1.5
        # 此处保守取1.0（场上默认）
        return 1.0
    return 1.0


def _calculate_cost_penalty(cost: CostAtom) -> float:
    penalties = {
        "COST_TRIBUTE": -1.5, "COST_DISCARD": -1.0, "COST_SEND_TO_GY": -1.0,
        "COST_BANISH": -1.5, "COST_LP": -0.0003, "COST_DETACH_XYZ_MATERIAL": -0.8,
        "COST_RETURN_TO_HAND": -1.2,
        "COST_BANISH_FROM_HAND": -1.8, "COST_TRIBUTE_SELF": -1.0,
        "COST_DESTROY_OWN": -1.2, "COST_REMOVE_COUNTERS": -0.3,
        "COST_BANISH_SELF": -2.0,
    }
    base = penalties.get(cost.type, -0.5)
    if cost.type == "COST_LP":
        return base * cost.quantity  # LP cost = 每点扣0.0003
    return base * cost.quantity


# ===== 共享资源池竞争（P30 ISSUE-1） =====

def _shared_resource_penalty(card: Card) -> float:
    """检测共享资源池竞争并计算惩罚"""
    # 超量素材池
    if card.monster_type == MonsterType.XYZ:
        detach_count = sum(
            1 for eff in card.effects
            for cost in eff.costs
            if cost.type == "COST_DETACH_XYZ_MATERIAL"
        )
        if detach_count >= 2:
            # 多个效果竞争同一素材池
            return 0.3 * detach_count

    # 指示物池检测
    counter_effects = {}
    for eff in card.effects:
        for cost in eff.costs:
            if cost.type == "COST_REMOVE_COUNTERS" and hasattr(cost, 'counter_name'):
                cn = cost.counter_name
                counter_effects.setdefault(cn, []).append(eff.id)
    for cn, eff_ids in counter_effects.items():
        if len(eff_ids) >= 2:
            return 0.2 * len(eff_ids)

    # P47-FIX-5: 代破自愿牺牲 VUL 反向修正
    has_sub = any(e.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE for e in card.effects)
    if has_sub:
        return -0.3  # 代破可主动牺牲→VUL改善（不脆弱）

    # P47-SYSFIX-GAP14: PASSIVE光环怪兽的存活依赖性——
    # 当C有授予型PASSIVE保护效果时，C自身的脆弱性反向约束保护的有效持续时间
    # 此惩罚在ICP计算中通过VUL联动体现（见_calculate_effect_icp中的PASSIVE survival_VUL）
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.PASSIVE:
            for a in eff.atoms:
                if a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # C是光环怪兽——保护价值受C自身VUL约束
                    return -0.2  # 微调：光环怪兽比纯自身保护稍脆弱

    return 0.0


# ===== 设计性自毁成本（§3.4.1） =====

def _self_destruct_design_cost(card: Card) -> float:
    """自毁型卡片的净收益建模"""
    for effect in card.effects:
        tc_name = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            has_self_destroy = any(
                a.type == "DESTROY" for a in effect.atoms
            ) and effect.is_mandatory and '这张卡' in effect.effect_text
            if has_self_destroy:
                base_cost = 2.5  # 1次通召权 + 1张手卡
                # 检查墓地触发效果（补偿）
                for ef2 in card.effects:
                    if ef2.trigger_condition.name in ("ON_DESTROYED", "ON_SENT_TO_GY"):
                        discount = min(0.80, abs(sum(a.base_value for a in ef2.atoms)) / 5.0)
                        return base_cost * (1.0 - discount)
                return base_cost
    return 0.0


# ===== 资源转换效率bonus（§3.4.2） =====

def _resource_conversion_bonus(card: Card) -> float:
    """付出→收益链条的投入产出比"""
    has_self_destruct = False
    has_grave_trigger = False
    for eff in card.effects:
        tc_name = eff.trigger_condition.name if hasattr(eff.trigger_condition, 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            if any(a.type == "DESTROY" for a in eff.atoms) and eff.is_mandatory:
                has_self_destruct = True
        if tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED"):
            has_grave_trigger = True

    if has_self_destruct and has_grave_trigger:
        input_cost = 1.0 + 1.5  # 手卡 + 通召权
        output_value = sum(
            sum(a.base_value for a in eff.atoms)
            for eff in card.effects
            if eff.trigger_condition.name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED")
        )
        net_efficiency = output_value / max(input_cost, 0.5)
        if net_efficiency >= 2.0:
            return 1.5
        elif net_efficiency >= 1.0:
            return 0.8
        elif net_efficiency >= 0.5:
            return 0.3
    return 0.0


def _extract_costs_for_icp(effect: Effect) -> list[CostAtom]:
    """取effect的costs（兼容同名函数）"""
    return effect.costs
