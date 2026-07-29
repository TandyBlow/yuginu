"""
scoring/icp.py v2 — D₁ 单卡强度（增强版）
含共享资源池竞争、设计性自毁成本、资源转换效率bonus、频率聚合min规则
"""

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, TimingWord,
    AtomEffect, CostAtom, FrequencyRestriction, ActivationSource,
    ThresholdConvergeInfo,
    ScopeCondition, MetaEffectType, Rider, BattlePosition, ThresholdSource, TargetOwner,
    TargetType, RoleType,
    NamedCardDependencyProfile,
)
from probability_tables import (
    TIMING_WORD, SPELL_SPEED, SOURCE_LOCATION, QUALITY, TIMING_WINDOW,
    FREQUENCY, PROACTIVE_TRIGGERS, DEFAULT_PROACTIVE_CORRECTION,
    ATOM_BASE_VALUES, AND_COMPACT_PENALTY, TRIGGER_CONSTRAINT,
    ICP_SCALE_FACTOR, ATK_NORM, DEF_NORM, LEVEL_NORMALIZATION,
    STAT_EXPECT, EXPECTED_STATS_BY_LEVEL, SELF_LOCK_PENALTIES, DURATION_MODIFIERS, TIMING_MODIFIERS,
    FIELD_STATE_CONSTRAINT_PENALTIES,
)
from utils import clamp, lookup_norm


# ===== 补充13：self_excluded 乘数常量集中管理 (AMBIG) =====
# 触发源层面self_excluded（影响timing_window_multiplier）
TRIGGER_SOURCE_SELF_EXCLUDED_MULTIPLIER = 0.92

# 原子目标层面self_excluded（影响quality_multiplier）
TARGET_SCOPE_SELF_EXCLUDED_MULTIPLIER = 0.92


# ===== P44-GAP-3A: opponent_self_select_patterns 对方自选去除匹配模式 =====
opponent_self_select_patterns = [
    r'对方(?:必须)?从(?:自身|自己)的',   # "对方必须从自身的手卡·额外卡组·场上·墓地"
    r'对方(?:必须)?选',               # "对方选X张卡除外"
    r'由对方(?:选择|挑选)',            # "由对方选择X张卡除外"
    r'对方(?:把|将).{0,10}自身选',     # 变体
]


def compute_self_select_discount(N_cards: int, zones: List[str], is_mandatory: bool) -> float:
    """P44-GAP-3A: 对方自选去除折扣计算（按§3.4.1.1 spec公式）

    Args:
        N_cards: 需去除的卡数量（当前未使用，保留供后续精细调节）
        zones: 涉及的区域集合，如 OPPONENT_HAND, OPPONENT_FIELD 等
        is_mandatory: 是否强制（"必须"=True, "可以"=False）

    Returns:
        discount ∈ [0.40, 0.75] — 乘数越低表示对方自选造成的折扣越大
    """
    # 区域数修正：区域越多，对方选择空间越大
    zone_penalty = min(0.15, (len(zones) - 1) * 0.05)
    # 1区域→0, 2区域→-0.05, 3区域→-0.10, 4区域→-0.15
    base_discount = 0.65 - zone_penalty

    # 强制修正："必须"使折扣更轻（对方无法完全规避），"可以"使折扣更重
    if is_mandatory:
        base_discount += 0.05  # 强制→对方必须选够数量，无法完全避免
    else:
        base_discount -= 0.05  # 可选→对方可少选或不选

    base_discount = max(0.40, min(0.75, base_discount))
    return base_discount


# ===== P44-GAP-3B: removal_diminishing_factor — 大规模去除边际递减模型 =====
# 当去除数量N≥4时，线性加和严重高估实际价值。
# 前3张全价，第4-6张逐渐递减，第7+张大幅递减。
# 不同去除类型（BANISH/DESTROY vs BOUNCE vs SEND_TO_GY）有不同的递减曲线。


def diminishing_factor(i: int, removal_type: str = 'BANISH') -> float:
    """
    第i张卡的边际价值保留率。
    i是1-indexed（第1张被去除的卡）。

    Args:
        i: 第i张卡（1-indexed）
        removal_type: 去除类型（BANISH/DESTROY/BOUNCE/SEND_TO_GY等）

    Returns:
        边际保留率 ∈ [0.15, 1.0]
    """
    if removal_type == 'BOUNCE':
        # 弹回手卡：递减更慢——对方可重新使用弹回的卡
        if i <= 4:
            return 1.0
        elif i <= 7:
            return max(0.40, 1.0 - 0.08 * (i - 4))
            # i=5: 0.92, i=6: 0.84, i=7: 0.76
        else:
            return max(0.20, 1.0 - 0.08 * 3 - 0.15 * (i - 7))
            # i=8: 0.61, i=9: 0.46, i=10: 0.31
    else:
        # BANISH/DESTROY（不可逆去除）
        if i <= 3:
            return 1.0  # 全价
        elif i <= 6:
            return max(0.3, 1.0 - 0.15 * (i - 3))
            # i=4: 0.85, i=5: 0.70, i=6: 0.55
        else:
            return max(0.15, 1.0 - 0.15 * 3 - 0.20 * (i - 6))
            # i=7: 0.35, i=8: 0.15


def removal_diminishing_factor(N: int, removal_type: str = 'BANISH') -> float:
    """
    将diminishing_factor应用于N张卡的整体等效乘数。
    返回一个乘数，可直接与 N × base_value 相乘。

    对于N≤3直接返回1.0（无递减）。
    对于N≥4，计算 Σdiminishing_factor(i) / N。

    Args:
        N: 去除数量
        removal_type: 去除原子类型（'BANISH', 'DESTROY', 'BOUNCE', 'SEND_TO_GY'等）

    Returns:
        等效乘数 ∈ [0.15, 1.0]
    """
    if N <= 3:
        return 1.0
    total = sum(diminishing_factor(i, removal_type) for i in range(1, int(N) + 1))
    return total / N


def _marginal_factor_recover(N: int, target_location: str) -> float:
    """RECOVER边际递减因子（§3.2.1 D RECOVER边际递减模型）

    当 RECOVER 回收多张卡（≥2张）时，适用边际递减模型，防止线性累乘导致价值虚高。
    不同目标位置的边际递减曲线不同。
    """
    if target_location in ("RECOVER_TO_HAND", "RECOVER_TO_FIELD"):
        # 回手/回场：每张都可直接利用，边际递减较慢
        if N <= 3:
            return N
        elif N <= 6:
            return 3 + (N - 3) * 0.7
        else:
            return 3 + 3 * 0.7 + (N - 6) * 0.5
    elif target_location == "RECOVER_TO_DECK":
        # 回卡组：需再检索/抽到，边际递减较快
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) * 0.6
        else:
            return 2 + 3 * 0.6 + (N - 5) * 0.35
    elif target_location == "RECOVER_TO_EXTRA":
        # 回额外：介于回卡组和回手之间
        if N <= 2:
            return N
        elif N <= 5:
            return 2 + (N - 2) * 0.65
        else:
            return 2 + 3 * 0.65 + (N - 5) * 0.40
    else:  # RECOVER_BANISH_TO_GY 等中间态
        return N


def adjust_ignore_summon_cond_bonus(atom: AtomEffect, current_base: float, deck: Optional[List[Card]] = None) -> float:
    """P41-8: RIDER_IGNORE_SUMMON_COND 冗余检测。

    当"无视召唤条件"修饰器的目标怪兽本身并无召唤条件限制时，
    ×1.5 加成应降级。使用 scope 条件和 D（卡组数据）检测实际受限比例。

    流程:
        1. 若 deck 可用，通过 resolve_scope_to_cards 获取目标卡列表，
           检查每张是否有召唤条件限制（额外卡组怪兽类型/cannot_be_special_summoned 等）
        2. 若 deck 不可用，回退到 scope 条件启发式判断：
           MONSTER_CARD_TYPE_SINGLE 涉及额外卡组类型→高受限；
           ARCHETYPE→中等受限（保守保留加成）；否则→低受限
        3. 根据受限比例调整加成
    """
    # 仅对 RIDER_IGNORE_SUMMON_COND 生效
    if atom.rider != Rider.RIDER_IGNORE_SUMMON_COND:
        return current_base

    # 判断 scopes_groups 是否包含任何有效 scope 条件
    def _has_any_scope_conditions(scopes_groups) -> bool:
        for scopes in scopes_groups:
            for scope in scopes:
                st = scope.scope_type if hasattr(scope, 'scope_type') else ''
                if st:
                    return True
        return False

    has_scope = atom.scopes_groups and _has_any_scope_conditions(atom.scopes_groups)

    # ——— 分支1: deck 可用且存在有效 scope，执行完整卡级检测 ———
    if has_scope and deck is not None and len(deck) > 0:
        num_with_restriction = 0
        total_checked = 0
        for scopes in atom.scopes_groups:
            for card_in_deck in deck:
                # 检查 card_in_deck 是否匹配所有 scope 条件
                matches = True
                for scope in scopes:
                    st = scope.scope_type if hasattr(scope, 'scope_type') else ''
                    if not st:
                        continue
                    if not _scope_condition_matches_card(card_in_deck, scope):
                        matches = False
                        break
                if not matches:
                    continue
                total_checked += 1
                # 检查是否有召唤条件限制
                has_restriction = (
                    card_in_deck.monster_type in [MonsterType.RITUAL, MonsterType.FUSION,
                                                  MonsterType.SYNCHRO, MonsterType.XYZ,
                                                  MonsterType.LINK]
                    or card_in_deck.cannot_be_special_summoned
                    or card_in_deck.cannot_be_normal_summoned
                    or '才能从额外卡组特殊召唤' in card_in_deck.effect_text
                    or bool(re.search(r'必须用.{0,10}才能特殊召唤', card_in_deck.effect_text))
                )
                if has_restriction:
                    num_with_restriction += 1

        if total_checked == 0:
            return current_base * 1.5  # 无匹配卡→保守保留

        ratio_restricted = num_with_restriction / total_checked
        if ratio_restricted >= 0.8:
            return current_base * 1.5       # 保留 ×1.5
        elif ratio_restricted >= 0.5:
            return current_base * 1.35  # 等效 ×1.35
        elif ratio_restricted >= 0.2:
            return current_base * 1.15  # 等效 ×1.15
        else:
            return current_base * 1.05  # 等效 ×1.05

    # ——— 分支2: deck 不可用或无有效 scope → scope 启发式判断 ———
    if not has_scope:
        # 无有效 scope → 无法判断，保守保留全加成
        return current_base * 1.5

    has_extra_deck_type_scope = False
    has_archetype_scope = False
    for scopes in atom.scopes_groups:
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else ''
            sv = scope.value if hasattr(scope, 'value') else ''
            if st == 'MONSTER_CARD_TYPE_SINGLE' and sv in ('RITUAL', 'FUSION', 'SYNCHRO', 'XYZ', 'LINK'):
                has_extra_deck_type_scope = True
            if st == 'ARCHETYPE':
                has_archetype_scope = True

    if has_extra_deck_type_scope:
        # 明确指定了额外卡组怪兽类型→必然受限→保留 ×1.5
        return current_base * 1.5
    elif has_archetype_scope:
        # 有字段限制→推测中等受限→保守保留 ×1.5
        return current_base * 1.5
    else:
        # 泛用 scope（如 4星以下怪兽）→推测低受限→等效 ×1.15
        return current_base * 1.15


def dynamic_body_baseline(card: Card) -> float:
    """动态身板基线（§3.4.4 P38新增·I1修复）
    反映卡在场上作为一个怪兽身体的基础存在价值。
    基于等级分档，而非旧硬编码5。
    """
    level = card.level or 0
    if level <= 4:
        return 2.5
    elif level <= 6:
        return 1.5
    elif level <= 8:
        return 1.0
    else:  # level >= 9
        return 0.5


def normal_monster_icp_path(card: Card) -> float:
    """通常怪兽替代ICP计算路径（§3.4.4 P37新增·通常怪兽覆盖修复）
    不依赖效果文本提取，从ATK/DEF/Level/Race/Attribute通过统计基线模型机械计算。
    """
    baseline = dynamic_body_baseline(card)
    battle_stat = _calculate_battle_stat_icp(card)
    raw = baseline + battle_stat
    return round(clamp(raw, 0, 10), 1)


def calculate_icp(card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算D₁ ICP（0~10）
    P52-ARCH-4: deck参数用于cost_as_effect_flag的精确检测
    P37-FIX: 通常怪兽替代ICP路径（§3.4.4）
    """
    # §3.4.4: 通常怪兽替代ICP计算路径
    if card.monster_type == MonsterType.NORMAL:
        has_non_empty_effects = any(
            eff.atoms for eff in card.effects if eff.atoms
        )
        if not has_non_empty_effects:
            return normal_monster_icp_path(card)

    total = 0.0

    # === 怪兽效果（含P45 CHOOSE_ONE max聚合） ===
    # 先计算所有效果的ICP，再按choose_one_group_id分组
    _eff_icp_cache: List[Tuple[Effect, float]] = []
    for effect in card.effects:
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
    for effect in card.pendulum_effects:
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
    if card.card_type == CardType.MONSTER:
        total += _calculate_battle_stat_icp(card)

    # P57-FIX-6: 灵摆刻度base_value（ICP仅保留"能力标签"固定贡献）
    if card.pendulum_scale is not None:
        total += 1.0  # pendulum_scale_base_value=1.0

    # 共享资源池竞争惩罚（§3.4 ISSUE-1）
    total -= _shared_resource_penalty(card)

    # 设计性自毁成本（§3.4.1）
    total -= _self_destruct_design_cost(card)

    # P57-FIX-2: 效果副作用自毁成本
    total -= _post_success_self_destruct_cost(card)

    # §3.2.1 K3: CounterATK 指示物驱动动态ATK
    for e in card.effects:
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
    for effect in card.effects:
        for lock in effect.self_lock:
            # §4.3.0.3: OPPONENT_ONLY scope的LOCK是正面封锁（非自肃），跳过扣分
            if lock.scope == 'OPPONENT_ONLY':
                continue
            penalty = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
            # §3.2.1 H2: 自肃效果含 is_negation_immune → 不可被无效规避 → 惩罚 ×1.3
            if effect.is_negation_immune:
                penalty *= 1.3
            duration_mod = DURATION_MODIFIERS.get(lock.duration, 1.0)
            timing_mod = TIMING_MODIFIERS.get(lock.timing, 1.0)
            # scope折扣：SELF仅影响卡自身→0.5；BOTH_PLAYERS双方受影响→0.65；DECK_WIDE全局→1.0
            if lock.scope == "DECK_WIDE":
                scope_mod = 1.0
            elif lock.scope == "BOTH_PLAYERS":
                scope_mod = 0.65  # 双方封锁，折扣介于SELF与DECK_WIDE之间
            else:
                scope_mod = 0.5   # SELF（默认）
            # conflict_ratio：与D中卡的实际冲突程度（暂用默认值0.5，由acc.py精细化）
            conflict_ratio = 1.0  # 默认全面冲突，acc.py中进一步细化
            total += penalty * duration_mod * timing_mod * scope_mod * conflict_ratio

    # §4.3.1 FIELD_STATE_CONSTRAINT（场域状态约束）扣分
    # 独立于LOCK自肃（两者叠加），反映场域状态层面的设计成本
    # 公式：
    #   FIELD_ARCHETYPE_LIMIT: -1.5 + (limit-1)×0.5
    #   NAME_ON_FIELD_LIMIT:   -1.0
    #   CARD_TYPE_ON_FIELD_LIMIT: -2.0
    if card.field_slot_limits:
        for archetype, limit in card.field_slot_limits.items():
            # 若为TriggerCondition指定了字段限制，据此计算惩罚
            for effect in card.effects:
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
                    for e in card.effects
                ) or archetype == card.name
                if not _is_name_limit:
                    penalty = FIELD_STATE_CONSTRAINT_PENALTIES.get('FIELD_ARCHETYPE_LIMIT', -1.5)
                    penalty += (limit - 1) * 0.5
                    total += penalty
        # 检查是否有NAME_ON_FIELD_LIMIT效果
        for effect in card.effects:
            if effect.trigger_condition == TriggerCondition.NAME_ON_FIELD_LIMIT:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
                break
        else:
            # P??-FIX: 无NAME_ON_FIELD_LIMIT效果时，检查field_slot_limits是否含自名（如「才能发动」卡）
            if card.field_slot_limits and card.name in card.field_slot_limits:
                total += FIELD_STATE_CONSTRAINT_PENALTIES.get('NAME_ON_FIELD_LIMIT', -1.0)
        for effect in card.effects:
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


def _calculate_battle_stat_icp(card: Card) -> float:
    """战斗身板ICP贡献（§3.2.1 X）——P53-ARCH-7/ARCH-8/P53-FIX-6"""
    # P53-ARCH-7: stat_resolution_path——"?" ATK/DEF的状态解析
    if card.stat_resolution_path is not None:
        sr = card.stat_resolution_path
        atk_val = lookup_norm(ATK_NORM, sr.resolved_atk or 0)
        def_val = lookup_norm(DEF_NORM, sr.resolved_def or 0)
        # P53-FIX-6: resolution_probability折扣
        # 区别于"天生ATK=N"的卡，条件性ATK需乘以resolution_probability
        atk_val *= sr.resolution_probability
        def_val *= sr.resolution_probability
    elif card.atk is not None:
        atk_val = lookup_norm(ATK_NORM, card.atk)
        def_val = lookup_norm(DEF_NORM, card.def_value)
    else:
        # ATK=None（"?"且无stat_resolution）——使用保守估值
        atk_val = 1.0  # 中等ATK的默认估值
        def_val = 0.5
    
    level_val = LEVEL_NORMALIZATION.get(card.level or 0, 0.3)
    stat_base = atk_val + def_val + level_val
    
    # P53-ARCH-8: 超高ATK/DEF在OBB/VUL中的溢价（已通过ATK_NORM非线性扩展体现）
    # 质量修正
    quality = 1.0
    if card.level and card.level in STAT_EXPECT:
        exp_atk, exp_def = STAT_EXPECT[card.level]
        atk = card.atk or 1500
        # 若使用stat_resolution，优先用解析值
        if card.stat_resolution_path and card.stat_resolution_path.resolved_atk is not None:
            atk = card.stat_resolution_path.resolved_atk
        defv = card.def_value or 1500
        atk_dev = (atk - exp_atk) / max(exp_atk, 1)
        def_dev = (defv - exp_def) / max(exp_def, 1)
        composite_dev = 0.65 * atk_dev + 0.35 * def_dev
        quality = clamp(1.0 + composite_dev * 0.5, 0.6, 1.4)
    
    # P53-FIX-3: 身板替代范式——当同一Effect含ATK_BECOME+DEF_BECOME两者同步设置时
    # stat_replacement_value已在calculate_effect_icp中处理，此处不再额外加分
    has_stat_replacement = _detect_stat_replacement(card)
    if has_stat_replacement:
        # 身板价值已通过ATK_BECOME+DEF_BECOME的替代范式计入→不重复计算原始身板
        return 0.0
    
    return stat_base * quality * 1.35  # timing: 1.0 × 1.35(主动修正)


def calculate_effect_icp(effect: Effect, card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算单个Effect的ICP贡献（公开接口，eff.py 复用）"""
    total = 0.0
    freq_mult = _aggregate_frequency(effect, card)
    timing_mult = _get_timing_window(effect, card)
    # §2.4.3: AlternativeTrigger的spell_speed = max(各子选项spell_speed)
    if effect.alternative_trigger and effect.alternative_trigger.triggers:
        alt_ss = max(opt.spell_speed for opt in effect.alternative_trigger.triggers)
        effective_spell_speed = max(effect.spell_speed, alt_ss)
    else:
        effective_spell_speed = effect.spell_speed
    speed_mult = SPELL_SPEED.get(effective_spell_speed, 1.0)
    # P45-GAP-SURPRISE: 对方回合惊喜/干扰溢价
    if effective_spell_speed >= 2 and card.card_type == CardType.MONSTER:
        speed_mult *= 1.12  # 怪兽Quick Effect额外溢价

    tword_key = "IF"
    if effect.timing_word == TimingWord.WHEN: tword_key = "WHEN"
    elif effect.timing_word == TimingWord.AT_THE_MOMENT_OF: tword_key = "AT_THE_MOMENT_OF"
    tword_mult = TIMING_WORD.get(tword_key, 1.0)
    # P51-FIX-2: ON_ATTACK_DECLARED + WHEN → 豁免（攻击宣言是单一事件时点，不会错过）
    if tword_key == "WHEN" and effect.trigger_condition == TriggerCondition.ON_ATTACK_DECLARED:
        tword_mult = 1.0
    # §2.4.0.2: ON_TARGETED + WHEN — 子类型拆分WHEN乘数
    if tword_key == "WHEN" and effect.trigger_condition == TriggerCondition.ON_TARGETED:
        if hasattr(effect, 'on_targeted_sub_type') and effect.on_targeted_sub_type in ("ATTACK_TARGET", "BOTH"):
            tword_mult = 0.95  # 攻击步骤不可跳过，miss timing概率极低
    # §2.4.1.3: AUTO_APPLY_ON_SUMMON 召唤时自动适用 → timing_word_multiplier=1.0
    if effect.trigger_condition == TriggerCondition.AUTO_APPLY_ON_SUMMON:
        tword_mult = 1.0
    # P30-ISSUE-4: IGNITION 起动效果 timing_word_multiplier 强制 ×1.0
    # IGNITION 类效果无触发时机词(文本不含时场合), 无miss timing风险
    if effect.trigger_condition in (
        TriggerCondition.IGNITION,
        TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
    ):
        tword_mult = 1.0
    # §2.6: is_mandatory必发效果触发概率=1.0, 不受timing_word惩罚
    # 选发效果触发概率=0.9默认玩家会在有利时发动, 受timing_word惩罚
    mandatory_mult = 1.0 if effect.is_mandatory else 0.9
    if effect.is_mandatory:
        tword_mult = 1.0  # 不受 timing_word 惩罚

    # P53-ARCH-9: SPECIALLY_SUMMONED_BY_OWN_RULE出场方式条件折扣×0.7
    # 通过自身SUMMON_RULE特殊召唤的怪兽, 其PASSIVE/AUTO_APPLY效果受出场方式条件约束
    from model.card import SummonOrigin
    if effect.summon_origin_requirement == SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE:
        timing_mult *= 0.70  # 出场方式条件折扣

    # PASSIVE_SUBSTITUTE 特殊处理
    if effect.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
        timing_mult = 1.0  # 代破始终适用
        speed_mult = 1.0
    # IGNITION型效果：怪兽被召唤后可立即发动，对手战破无法阻止
    igniton_vul_exemption = (
        effect.trigger_condition in (
            TriggerCondition.IGNITION, TriggerCondition.IGNITION_FROM_HAND,
            TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
            TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
        )
        and effect.compound_trigger is None  # 无CompoundTrigger（无需存活到特定阶段）
    )
    if igniton_vul_exemption:
        # 场上生存性维度惩罚归零
        speed_mult = max(speed_mult, 1.0)  # 不受VUL低值的speed折扣

    # P56-ARCH-2/FIX-7: TriggerSubject timing_window修正
    if effect.trigger_subject is not None:
        from probability_tables import TRIGGER_SUBJECT_TIMING_MODIFIERS
        subj_key = effect.trigger_subject.name if hasattr(effect.trigger_subject, 'name') else str(effect.trigger_subject)
        timing_mult *= TRIGGER_SUBJECT_TIMING_MODIFIERS.get(subj_key, 1.0)
    # 当触发条件是PASSIVE（或连续型PASSIVE变体）时，timing_window应受C自身VUL影响
    # C越脆弱，PASSIVE效果的有效持续时间越短
    _passive_vul_triggers = frozenset({
        TriggerCondition.PASSIVE,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
        TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION,
        TriggerCondition.PASSIVE_META_GRANT,
        TriggerCondition.PENDULUM_SCALE_PASSIVE,
    })
    if effect.trigger_condition in _passive_vul_triggers:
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
    # P45-GAP-DIV-5: PASSIVE区域失效场景补充
    if effect.passive_zone and effect.passive_zone != "FIELD":
        if effect.passive_zone == "MONSTER_ZONE":
            timing_mult *= 0.95  # 仅怪兽区→被移动到魔陷区时失效
        elif effect.passive_zone == "SPELL_TRAP_ZONE":
            timing_mult *= 0.90  # 仅魔陷区→被移动到怪兽区时失效

    # P44-DIV-5: COND→timing_window 条件联动折扣
    # spec §4.3: cond_timing_discount = 0.50 + 0.50 × P_cond_met
    # P_cond_met = max(0.1, 1.0 - abs(cond_penalty) / 5.0)
    # 适用范围：CONDITIONAL_IGNITION_FROM_*, IGNITION_FROM_HAND, ON_ACTIVATION_CONDITIONAL
    _cond_timing_triggers = frozenset({
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
        TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
        TriggerCondition.IGNITION_FROM_HAND,
        TriggerCondition.ON_ACTIVATION_CONDITIONAL,
    })
    if effect.trigger_condition in _cond_timing_triggers:
        # 估算cond_penalty（spec §4.3：COND扣分 = 条件文本扣分，不含trigger_condition基础扣分）
        # trigger_condition基础扣分(-1.5)已在acc.py的COND扣分表中处理，此处只取条件文本扣分
        cond_penalty_est = 0
        if effect.condition_text:
            ct = effect.condition_text
            # 自己场上没有怪兽存在的场合才能发动 → -1.0
            if re.search(r'自己场上没有怪兽存在的场合才能发动', ct):
                cond_penalty_est += -1.0
            # 对方场上有怪兽存在，自己场上没有怪兽存在的场合 → -1.5
            elif re.search(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合', ct):
                cond_penalty_est += -1.5
            # 自己场上有「字段」怪兽存在的场合才能发动 → -2.0 + D密度×2.0
            elif re.search(r'自己场上有「[^」]+」怪兽存在的场合才能发动', ct):
                cond_penalty_est += -2.0
            # 自己墓地有「字段」仪式魔法卡存在的场合 → -2.4（spec line 9703）
            elif re.search(r'自己墓地有「[^」]+」', ct):
                cond_penalty_est += -2.4
            # 自己手卡是0张的场合才能发动 → -3.0
            elif re.search(r'自己手卡[是]?0张的场合才能发动', ct):
                cond_penalty_est += -3.0
            # 自己基本分是1000以下的场合才能发动 → -3.0
            elif re.search(r'自己基本分[是]?1000以下的场合才能发动', ct):
                cond_penalty_est += -3.0
            # 其他条件文本 → 按文本长度粗略估计（每40字约-0.5）
            else:
                len_penalty = min(0.0, -len(ct) / 80.0)
                cond_penalty_est += len_penalty
        P_cond_met = max(0.1, 1.0 - abs(cond_penalty_est) / 5.0)
        cond_timing_discount = 0.50 + 0.50 * P_cond_met
        for atom in effect.atoms:
            atom.timing_window_multiplier *= cond_timing_discount

    # P44-GAP-3A/B/C: opponent_self_select_discount — 对方自选去除打折
    # P44-GAP-3C增强: 多区域OR选择时按对手偏好重新加权（§3.4.1.1）
    all_text = effect.condition_text + effect.effect_text
    opponent_self_select = any(
        bool(re.search(pattern, all_text))
        for pattern in opponent_self_select_patterns
    )
    if opponent_self_select:
        # P44-GAP-3C: 从文本中检测涉及的区域，按对手偏好加权
        zone_keywords = {
            '额外卡组': 'OPPONENT_EXTRA_DECK',
            '场上': 'OPPONENT_FIELD',
            '手卡': 'OPPONENT_HAND',
            '墓地': 'OPPONENT_GY',
        }
        detected_zones = [
            pref_key for kw, pref_key in zone_keywords.items()
            if kw in all_text
        ]
        is_mandatory = '必须' in all_text[:50]
        self_select_discount = compute_self_select_discount(
            N_cards=1, zones=detected_zones, is_mandatory=is_mandatory
        )
    else:
        self_select_discount = 1.0
    max_atom_value = 0.0

    # P20修复·新增: ConditionalAtomGroup●子弹条件分支ICP聚合
    # 当 conditional_groups 不为空时，使用多阈值条件分支模式替代传统全加
    if effect.conditional_groups:
        # 前段期望产出量估算（简版：基于阈值来源和文本线索）
        # P(≥k) = max(0, min(1, (expected - k + 1) / expected))
        expected_count = 2  # 默认期望数量
        for group in effect.conditional_groups:
            if group.threshold_source == ThresholdSource.PRECEDING_DESTROY_COUNT:
                expected_count = 2  # 默认双方灵摆区/场上卡
            elif group.threshold_source == ThresholdSource.PRECEDING_SPECIAL_SUMMON_COUNT:
                expected_count = 3  # 默认特殊召唤期望
            elif group.threshold_source == ThresholdSource.PRECEDING_SENT_TO_GY_COUNT:
                expected_count = 2
            k = group.threshold
            # P??-FIX: 根据comparator选择概率公式
            if group.comparator == "lte":
                # 以下 (count ≤ N): P = min(1, N/expected)
                prob = min(1.0, k / max(expected_count, 1))
            elif group.comparator == "range":
                # N至M张 (N ≤ count ≤ M)
                k_max = group.threshold_max if group.threshold_max is not None else k
                if k_max <= k:
                    # 单值情况
                    prob = max(0.0, min(1.0, 1.0 / max(expected_count, 1)))
                else:
                    prob_gte_k = max(0.0, min(1.0, (expected_count - k + 1) / max(expected_count, 1)))
                    prob_gt_kmax = max(0.0, min(1.0, (expected_count - k_max) / max(expected_count, 1)))
                    prob = max(0.0, prob_gte_k - prob_gt_kmax)
            else:
                # gte (默认 ≥): P = (expected - k + 1) / expected
                prob = max(0.0, min(1.0, (expected_count - k + 1) / max(expected_count, 1)))
            # 计算该分支的标准ICP
            group_icp = 0.0
            for gatom in group.atoms:
                gbase = gatom.base_value
                if gbase == 0.0 and gatom.type in ATOM_BASE_VALUES:
                    gbase = ATOM_BASE_VALUES[gatom.type]
                if gbase == 0.0:
                    continue
                gquality = _calculate_quality(gatom, card, effect)
                gsource = _calculate_source(gatom)
                # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
                _eff_gquality = gquality
                if gatom.type and gatom.type.startswith("SEARCH") and gatom.search_precision_multiplier > 0:
                    _eff_gquality = gatom.search_precision_multiplier
                gval = gbase * _eff_gquality * gsource * speed_mult * timing_mult * gatom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
                _g_removal_set = frozenset({'DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE', 'TRIBUTE', 'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS'})
                if gatom.type in _g_removal_set:
                    # §3.3: 非取对象加成 — 对方自选时从×1.3降为×1.05
                    _g_non_target = hasattr(gatom, 'targets_how') and gatom.targets_how == TargetType.NON_OBJECT
                    if _g_non_target:
                        # P35: BATTLE_POSITION scope窄化→非取对象优势折扣
                        _g_nt_bonus = 1.3
                        if gatom.scopes_groups and not opponent_self_select:
                            _g_has_bp = any(s.scope_type == "BATTLE_POSITION" for group in gatom.scopes_groups for s in group)
                            if _g_has_bp:
                                _g_has_fd = any(s.value in ("FACEDOWN_DEFENSE", "FACEDOWN") for group in gatom.scopes_groups for s in group)
                                _g_nt_bonus = 1.05 if _g_has_fd else 1.15
                        gval *= 1.05 if opponent_self_select else _g_nt_bonus
                    # P44-GAP-3B: 边际递减 × 对方自选折扣（复合乘法）
                    if gatom.quantity >= 4:
                        gval *= removal_diminishing_factor(gatom.quantity, gatom.type)
                    gval *= self_select_discount
                group_icp += gval
            total += group_icp * prob
        # 跳过传统原子循环
    else:
        for atom in effect.atoms:
            base = atom.base_value
            if base == 0.0 and atom.type in ATOM_BASE_VALUES:
                base = ATOM_BASE_VALUES[atom.type]
            if base == 0.0:
                continue

            quality = _calculate_quality(atom, card, effect)
            source = _calculate_source(atom)
            if atom.rider == Rider.RIDER_IGNORE_SUMMON_COND:
                base = adjust_ignore_summon_cond_bonus(atom, base, deck)

            # P41-8: battle_position ICP调整（spec §3.1: FACEUP_DEFENSE=0.75, FACEDOWN_DEFENSE=0.65）
            if atom.battle_position == BattlePosition.FACEUP_DEFENSE:
                base *= 0.75
            elif atom.battle_position == BattlePosition.FACEDOWN_DEFENSE:
                base *= 0.65
            # P19-FIX: RECOVER多张边际递减模型
            # RECOVER各目标位置使用marginal_factor替代线性累乘
            if atom.type and atom.type.startswith("RECOVER") and atom.quantity > 1:
                base *= _marginal_factor_recover(atom.quantity, atom.type)
            elif atom.quantity > 1:
                # P44-GAP-3B: 去除类型使用removal_diminishing_factor（N≥4时边际递减）
                _removal_types_for_diminish = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS", "SPIN_TO_BOTTOM"}
                if atom.type in _removal_types_for_diminish and atom.quantity >= 4:
                    base *= atom.quantity * removal_diminishing_factor(atom.quantity, atom.type)
                elif atom.quantity >= 99:
                    base *= 2.5
                elif atom.quantity > 3:
                    cautious = max(1, atom.quantity // 2)
                    ceil_ = atom.quantity
                    weight = max(0.15, 0.30 - (atom.quantity - 4) * 0.05)
                    expected = 0.7 * cautious + weight * ceil_ + (0.3 - weight) * cautious
                    base *= expected
                else:
                    base *= atom.quantity

            if atom.protection_target == "SCOPE_ALL":
                base *= 2.0
            elif atom.protection_target == "SCOPE_OTHERS":
                base *= 1.6

            if atom.per_beneficiary_frequency > 0:
                base *= 0.85

            if atom.self_destruct_consequence:
                if card.pendulum_scale is not None:
                    base *= 0.55
                else:
                    base = -2.5
                has_designed_synergy = _check_post_destruct_synergy(card, atom)
                if has_designed_synergy:
                    base *= 0.75

            # P56-FIX-2: RETURN_TO_DECK位置子类型折扣
            if atom.return_position is not None:
                from probability_tables import RETURN_TO_DECK_POSITION_MODIFIERS
                pos_key = atom.return_position.name if hasattr(atom.return_position, 'name') else str(atom.return_position)
                base *= RETURN_TO_DECK_POSITION_MODIFIERS.get(pos_key, 0.60)

            # P54-ARCH-1: 元效果——计算方式不同于普通原子
            if atom.meta_effect_type is not None:
                if atom.type in ATOM_BASE_VALUES:
                    base = ATOM_BASE_VALUES[atom.type]

            # P55-FIX-3: 对方怪兽ATK_BECOME/DEF_BECOME未知变量估算
            # 仅当目标确认为对方怪兽（而非己方怪兽）时才应用负向估值
            # 二次验证：检查scopes中是否包含CONTROL=OWN（己方所属），若有则跳过
            if atom.type in ("ATK_BECOME", "DEF_BECOME") and atom.target_owner == TargetOwner.OPPONENT:
                _has_own_control = any(
                    s.scope_type == 'CONTROL' and s.value == 'OWN'
                    for group in atom.scopes_groups for s in group
                )
                if not _has_own_control:
                    from probability_tables import OPPONENT_ATK_ESTIMATES, OPPONENT_DEF_ESTIMATE
                    estimated_stat = OPPONENT_ATK_ESTIMATES.get("LINK_MONSTER", 2200)
                    if atom.type == "DEF_BECOME":
                        estimated_stat = OPPONENT_DEF_ESTIMATE
                    base = -(estimated_stat / 500 * 0.4) * 0.6

            # P52-FIX-2: LP_DAMAGE按damage_amount分段缩放
            if atom.type == "LP_DAMAGE" and atom.quantity > 1:
                from probability_tables import LP_DAMAGE_THRESHOLDS
                damage = atom.quantity
                scaled_base = 0.18
                for (hi, lo, val) in LP_DAMAGE_THRESHOLDS:
                    if damage >= hi and (lo is None or damage <= lo):
                        scaled_base = val
                        break
                base *= (scaled_base / 0.5)

            # P53-ARCH-8: ATK_BECOME/DEF_BECOME非线性超量级映射
            if atom.type in ("ATK_BECOME", "DEF_BECOME") and atom.quantity >= 5000:
                from probability_tables import ATK_NORM, DEF_NORM
                target_val = atom.quantity
                norm_table = ATK_NORM if atom.type == "ATK_BECOME" else DEF_NORM
                nonlinear_val = 0.0
                for (hi, lo, nv) in norm_table:
                    if target_val >= hi and (lo is None or target_val <= lo):
                        nonlinear_val = nv
                        break
                base = nonlinear_val * 0.4

            # placement_face_down_multiplier（P59新增·PLACE放置方向折扣）
            # 在 source_location_multiplier 之后、quality_multiplier 之前应用
            placement_fd_mult = 1.0
            if atom.placement_face_down is True:
                placement_fd_mult = 0.80  # 盖放延迟使用成本
            elif atom.placement_face_down is False:
                placement_fd_mult = 1.0   # 表侧表示放置，立即适用
            elif atom.placement_face_down is None and atom.type.startswith("PLACE"):
                # 未明确指定方向：保守折中
                placement_fd_mult = 0.90

            # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
            _eff_quality = quality
            if atom.type and atom.type.startswith("SEARCH") and atom.search_precision_multiplier > 0:
                _eff_quality = atom.search_precision_multiplier
            atom_value = base * _eff_quality * source * placement_fd_mult * speed_mult * timing_mult * atom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
            if re.search(r'双方.{0,10}(?:抽卡|特殊召唤|破坏|除外|送去墓地)|(?:各自|双方玩家).{0,10}(?:抽|特殊召唤)', effect.condition_text + effect.effect_text):
                atom_value *= 0.80
            # §3.3: 非取对象加成 — 对方自选时从×1.3降为×1.05
            _atom_removal_set = frozenset({'DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE', 'TRIBUTE', 'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS', 'SPIN_TO_BOTTOM'})
            if atom.type in _atom_removal_set and hasattr(atom, 'targets_how') and atom.targets_how == TargetType.NON_OBJECT:
                # P35: BATTLE_POSITION scope窄化→非取对象优势折扣
                _nt_bonus = 1.3
                if atom.scopes_groups and not opponent_self_select:
                    _has_bp = any(s.scope_type == "BATTLE_POSITION" for group in atom.scopes_groups for s in group)
                    if _has_bp:
                        _has_fd = any(s.value in ("FACEDOWN_DEFENSE", "FACEDOWN") for group in atom.scopes_groups for s in group)
                        _nt_bonus = 1.05 if _has_fd else 1.15
                atom_value *= 1.05 if opponent_self_select else _nt_bonus
            atom_value *= atom.sequential_dependency_discount
            if atom.type in _atom_removal_set:
                atom_value *= self_select_discount
            # P20修复·自我检索/自指循环检测：自维持溢价 ×1.3 + 闭环价值
            if atom.is_self_search:
                # ×1.3 自维持溢价（§3.2.1 B SEARCH 自指循环检测-1）
                atom_value *= 1.3
                # 闭环价值：SEARCH_EXACT_NAME基准(1.5) × (N-1) × 0.15，上限×1.0
                # 默认假设投入3张（标准构筑）；同名卡密度修正见§3.2.1-3
                deck_n = 3
                loop_count = max(0, deck_n - 1)
                loop_value = 1.5 * loop_count * 0.15
                loop_value = min(loop_value, 1.0)
                atom_value += loop_value
            total += atom_value
            max_atom_value = max(max_atom_value, atom_value)

    # P45-DIV-FLEX: CHOOSE_ONE模态灵活性溢价
    # §3.3 公式: flexibility_bonus = 0.3 × (num_options - 1)
    # 聚合方式: max(bullet_ICP) + flexibility_bonus
    # P45: 原子级CHOOSE_ONE聚合——仅在Effect非子Effect（无choose_one_group_id）时生效
    # 子Effect的CHOOSE_ONE聚合由calculate_icp的效果级代码统一处理
    if (effect.frequency_restriction == FrequencyRestriction.CHOOSE_ONE_PER_TURN
            and len(effect.atoms) > 1
            and effect.choose_one_group_id is None):
        n = len(effect.atoms)
        flexibility_bonus = 0.3 * (n - 1)
        total = max_atom_value + flexibility_bonus

    # P55-ARCH-2/P22: ConditionalEffectAmplification——条件性效果增强
    # 含发动时状态条件概率(P_state)和素材条件概率(P_amplification_condition_met)的独立/联合估算
    if effect.conditional_amplification is not None:
        ca = effect.conditional_amplification
        # P22: 当 has_activation_state_condition=True 时，使用 estimate_P_state 估算
        if effect.has_activation_state_condition:
            from probability_tables import estimate_P_state
            P_state = estimate_P_state(effect.condition_text + effect.effect_text)
            amplification_prob = ca.P_amplification_condition_met * P_state
        else:
            amplification_prob = ca.P_amplification_condition_met
        for atom in ca.amplified_atoms:
            a_base = atom.base_value if atom.base_value != 0.0 else ATOM_BASE_VALUES.get(atom.type, 0.0)
            if a_base == 0.0:
                continue
            _a_quality = _calculate_quality(atom, card, effect)
            # P20修复·SEARCH原子使用search_precision_multiplier替代quality_multiplier
            if atom.type and atom.type.startswith("SEARCH") and atom.search_precision_multiplier > 0:
                _a_quality = atom.search_precision_multiplier
            a_value = a_base * _a_quality * _calculate_source(atom)
            a_value *= speed_mult * timing_mult * atom.timing_window_multiplier * tword_mult * freq_mult * mandatory_mult
            a_value *= amplification_prob
            total += a_value

    for cost in effect.costs:
        cost_penalty = _calculate_cost_penalty(cost, card)
        # Apply timing_window and frequency discount to costs.
        # Costs are only incurred when the effect activates, so they
        # should be subject to the same constraints as atom benefits.
        cost_penalty *= timing_mult * freq_mult
        total += cost_penalty

    # P42-GAP-5/Spirit豁免: Spirit怪兽的强制性回手效果获得+1.25豁免（§3.3示例）
    # Spirit回手是种族机制的一部分，不是纯负面cost
    if (card.is_spirit or card.inferred_spirit):
        if any(a.type == "SELF_RETURN_TO_HAND" for a in effect.atoms):
            total += 1.25

    # §3.2.1 H2: is_negation_immune 效果可靠性溢价 +0.4
    if effect.is_negation_immune:
        total += 0.4

    # §2.6 规则8: ConditionalEffectGrant（P35新增·GAP-CRITICAL修复）——素材条件满足折扣
    if effect.conditional_effect_grant is not None:
        ceg = effect.conditional_effect_grant
        total *= ceg.P_material_satisfied  # P(素材条件满足) 折扣

    # P46新增·GAP-6修复: OptionalAlternativeActivationCost——双路径取max
    if effect.optional_alt_cost is not None:
        alt = effect.optional_alt_cost
        alt.baseline_icp = total  # baseline路径即为已计算的ICP
        # enhanced路径：若为CHOOSE_ONE_UPGRADE，原子取和（而非max）
        if alt.enhancement_type == 'CHOOSE_ONE_UPGRADE':
            enhanced_sum = sum(
                a.base_value for a in effect.atoms if a.base_value > 0
            )
            enhanced_flex = 0.5  # enhanced flexibility bonus（§3.3）
            alt.enhanced_icp = enhanced_sum + enhanced_flex
        else:
            alt.enhanced_icp = total  # 非CHOOSE_ONE模式采用baseline值
        total = max(alt.baseline_icp, alt.enhanced_icp - alt.cost_penalty)

    # P46新增·GAP-3修复: ConditionalChoiceUpgrade——条件性升级路径取max
    if effect.conditional_choice_upgrade is not None:
        upgrade = effect.conditional_choice_upgrade
        upgrade_base = total  # baseline = 已有total
        # enhanced路径：Σ(各bullet ICP) - condition_cost + enhanced_flex(0.5)
        enhanced_sum = sum(
            a.base_value for a in effect.atoms if a.base_value > 0
        )
        condition_cost_penalty = 2.0  # 默认解放cost
        if upgrade.condition_cost == 'COST_LP':
            condition_cost_penalty = 4.0
        elif upgrade.condition_cost == 'COST_BANISH':
            condition_cost_penalty = 1.5
        elif upgrade.condition_cost == 'COST_SEND_TO_GY':
            condition_cost_penalty = 1.0
        enhanced_total = enhanced_sum - condition_cost_penalty + 0.5
        if enhanced_total > upgrade_base:
            total = enhanced_total

    return total


def get_effect_icp_raw(effect: Effect, card: Card) -> float:
    """获取效果原始ICP值（用于共享资源池竞争惩罚等场景）
    调用calculate_effect_icp并忽略deck参数（原始值无需卡组级修正）。
    """
    return calculate_effect_icp(effect, card, deck=None)


def _aggregate_frequency(effect: Effect, card: Card) -> float:
    """聚合所有频率约束 — min规则（§2.5）"""
    freq_str = effect.frequency_restriction.name if hasattr(effect.frequency_restriction, 'name') else str(effect.frequency_restriction)
    mult = FREQUENCY.get(freq_str, 2.0)

    # P45-FIX: 通用min规则——所有频率限制取最严格值
    if effect.is_one_time_use:
        mult = min(mult, FREQUENCY.get("ONE_TIME_USE", 1.0))

    # RESOURCE_BOUNDED: 动态公式 1.0 + 0.3 × (max_uses - 1), 上限 ×2.0
    # 默认 max_uses=2 → ×1.3; 尝试从效果文本提取 max_uses
    # spec: 代破 max_uses=2→×1.3, 3→×1.6, 4+→×2.0
    if effect.frequency_restriction == FrequencyRestriction.RESOURCE_BOUNDED:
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
        tc_str = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
        if tc_str in physical_one_shot_triggers and '这张卡' in (effect.condition_text + effect.effect_text):
            if tc_str in extra_deck_triggers or '这张卡破坏' in (effect.condition_text + effect.effect_text):
                mult = min(mult, 1.0)

        # SS_SELF类主动效果默认折扣 ×1.5（P24-G13）
        ss_self_types = {"SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH"}
        if any(a.type in ss_self_types for a in effect.atoms) and card.card_type == CardType.MONSTER:
            mult = min(mult, 1.5)

        # P51-FIX-3: ON_ATTACK_DECLARED物理频率上限——无多攻能力时最多1次/回合→×1.2
        if tc_str == "ON_ATTACK_DECLARED":
            has_multi_attack = any(a.type in ("MULTI_ATTACK", "EXTRA_ATTACK") for a in effect.atoms)
            if not has_multi_attack:
                mult = min(mult, 1.2)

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

        # P47-FIX-6: PASSIVE_SUBSTITUTE（代破）使用RESOURCE_BOUNDED频率模型
        # §2.5: 代破默认max_uses=2 → ×1.3, 受HARD_OPT约束时取min
        if effect.trigger_condition == TriggerCondition.PASSIVE_SUBSTITUTE:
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
        and effect.trigger_condition in (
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
    if card.is_flip and effect.trigger_condition in (
        TriggerCondition.ON_FLIP,
        TriggerCondition.ON_FLIP_SUMMON,
    ):
        mult = min(mult, 1.5)

    return mult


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
    tc_str = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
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
    tc_str = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
    combined_text = effect.condition_text + effect.effect_text
    if tc_str in physical_one_shot_triggers and '这张卡' in combined_text:
        if tc_str in extra_deck_triggers or '这张卡破坏' in combined_text:
            return True
    # P42-GAP-5: Spirit回手
    if (card.is_spirit or card.inferred_spirit):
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
    if card.card_type in ("SPELL", "TRAP"):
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
    freq_str = effect.frequency_restriction.name if hasattr(effect.frequency_restriction, 'name') else str(effect.frequency_restriction)
    if freq_str in freq_map:
        multipliers.append(freq_map[freq_str])

    # RESOURCE_BOUNDED计算
    if effect.frequency_restriction == FrequencyRestriction.RESOURCE_BOUNDED:
        resource_limit = calculate_resource_bound(effect, card)
        multipliers.append(resource_limit)

    # 物理一次性修正（P35/P36/P42-GAP-5）
    physical_one_time = check_physical_one_time(effect, card)
    if physical_one_time:
        multipliers.append(1.0)

    # NO_RESTRICTION特殊修正
    if freq_str == "NO_RESTRICTION":
        # SS_SELF类主动效果默认折扣×1.5（P24-G13）
        if has_ss_self_atom(effect) and card.card_type == "MONSTER":
            multipliers.append(1.5)
        # 墓地触发回收效果物理约束×1.5（P36）
        if is_grave_recovery_effect(effect):
            multipliers.append(1.5)

    if not multipliers:
        return 1.0

    return min(multipliers)


def _get_timing_window(effect: Effect, card: Card) -> float:
    """时机窗口乘数"""
    tc = effect.trigger_condition
    tc_str = tc.name if hasattr(tc, 'name') else str(tc)
    base = TIMING_WINDOW.get(tc_str, 0.50)
    # §2.4.0.2: ON_TARGETED 子类型 timing_window 覆写
    if tc_str == "ON_TARGETED" and hasattr(effect, 'on_targeted_sub_type') and effect.on_targeted_sub_type:
        sub_tw_key = f"ON_TARGETED_{effect.on_targeted_sub_type}"
        if sub_tw_key in TIMING_WINDOW:
            base = TIMING_WINDOW[sub_tw_key]
    # P45-FIX: 双方主要阶段timing_window精细化——区分自己/对方/任意主要阶段
    if tc_str == "ON_MAIN_PHASE":
        all_text = effect.condition_text + effect.effect_text
        if re.search(r'任意.*主要阶段|双方.*主要阶段|自己[·.．]?对方.*主要阶段', all_text):
            base = 1.0  # 任意/双方主要阶段→无窗口限制
        elif re.search(r'对方.*主要阶段', all_text) and not re.search(r'自己', all_text):
            base = 0.5  # 仅对方主要阶段→窗口仅一半回合
        elif re.search(r'自己.*主要阶段', all_text) and not re.search(r'对方|双方|任意', all_text):
            base = 0.9  # 仅自己主要阶段→窗口略窄
    # §3.3 ON_CHAIN dynamic: 1/(X+2)
    if tc_str == "ON_CHAIN":
        chain_num = 2  # default chain link
        m = re.search(r'连锁(\d+)以上', effect.condition_text + effect.effect_text)
        if m: chain_num = int(m.group(1))
        base = 1.0 / (chain_num + 2)
    # §2.4.1/P43-ISSUE-1: CompoundTrigger复合概率直接替代标准timing_window
    # compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
    # 必须在proactive/constraint调整之前执行，因为compound值替代的是§3.3的标准窗口值
    if effect.compound_trigger:
        from probability_tables import PHASE_SURVIVAL
        # §2.4.1/P43-ISSUE-1: CompoundTrigger复合概率
        # compound_timing_window = min(primary_trigger_prob, secondary_survival_prob)
        # primary_trigger 可能是:
        #   - TIMING_WINDOW 已有键 (如 "ON_SYNCHRO_SUMMON")
        #   - 中文被动事件字符串 (如 "被送去墓地", "被破坏", "被除外")
        #   - 自身召唤事件 (如 "ON_SELF_SUMMONED")
        _primary_map = {
            '被送去墓地': 'ON_SENT_TO_GY', '被破坏': 'ON_DESTROYED',
            '被除外': 'ON_BANISHED', '被解放': 'ON_TRIBUTED',
            '被特殊召唤': 'ON_SPECIAL_SUMMON',
        }
        pt = effect.compound_trigger.primary_trigger
        if pt in _primary_map:
            primary_prob = TIMING_WINDOW.get(_primary_map[pt], 0.50)
        elif pt in TIMING_WINDOW:
            primary_prob = TIMING_WINDOW[pt]
        elif pt in ('ON_SELF_SUMMONED', 'ON_SELF_SUMMONED_OR_FLIPPED',
                     'ON_SELF_SUMMONED_OR_SS', 'ON_SELF_SUMMONED_OR_FLIP_SUMMONED_OR_SS'):
            primary_prob = 1.0  # 自身召唤是确定性事件
        else:
            primary_prob = base  # fallback: use trigger_condition's own window
        phase = effect.compound_trigger.secondary_constraint
        survival = PHASE_SURVIVAL.get(phase, 0.70)
        # P41-9: survival_VUL联动——VUL越低存活越难
        atk = card.atk or 1500
        if atk >= 3000: vul_est = 9.5
        elif atk >= 2500: vul_est = 9.0
        elif atk >= 2000: vul_est = 8.0
        elif atk >= 1500: vul_est = 7.0
        else: vul_est = 5.5
        survival *= (vul_est / 10.0)
        # P41-9: 高ATK怪兽→战破概率降低→存活修正向上调整
        if card.atk and card.atk >= 2500 and card.monster_type != MonsterType.LINK:
            atk_survival_bonus = min(0.15, (card.atk - 2500) / 3000 * 0.15)
            survival = min(1.0, survival + atk_survival_bonus)
        base = min(primary_prob, survival) * 0.85  # 瓶颈原则 + 复合约束惩罚
    if tc_str in PROACTIVE_TRIGGERS:
        base *= PROACTIVE_TRIGGERS.get(tc_str, DEFAULT_PROACTIVE_CORRECTION)
    if effect.trigger_constraint:
        ct = effect.trigger_constraint.constraint_type
        # P43新增·GAP-1: TRIGGER_SOURCE_SCOPE 使用 scope quality_multiplier（不用通用惩罚）
        if ct == "TRIGGER_SOURCE_SCOPE" and effect.trigger_constraint.scope:
            from probability_tables import QUALITY
            s = effect.trigger_constraint.scope
            st = s.scope_type if hasattr(s, 'scope_type') else ""
            sv = s.value if hasattr(s, 'value') and s.value else ""
            lookup_key = st
            composite_key = f"{st}_{sv}" if sv else ""
            if composite_key and composite_key in QUALITY:
                lookup_key = composite_key
            base *= QUALITY.get(lookup_key, 0.85)
        elif ct == "AFTER_CHAIN_LINK" and tc_str == "ON_CHAIN":
            pass  # ON_CHAIN 已通过 1/(X+2) 公式处理连锁折扣，避免重复
        elif ct in TRIGGER_CONSTRAINT:
            base *= TRIGGER_CONSTRAINT[ct]
        else:
            base *= TRIGGER_CONSTRAINT.get("GENERIC_TRIGGER_CONSTRAINT", 0.85)
        # §2.4.2: trigger_source_self_excluded — 触发源中排除自身，×0.92
        if effect.trigger_constraint.trigger_source_self_excluded:
            base *= 0.92
    # §4.3 BATTLE_OPPONENT_ATK_RANGE 双惩罚说明: 自身参战怪兽 → ×0.9
    if effect.trigger_constraint and effect.trigger_constraint.constraint_type == "BATTLE_OPPONENT_ATK_RANGE":
        # BATTLE_OPPONENT_ATK_RANGE 隐含 card 自身是参战怪兽
        battle_tcs = {"ON_ATTACK_DECLARED", "ON_DAMAGE_STEP", "ON_DAMAGE_STEP_START",
                      "ON_DAMAGE_STEP_CALC", "ON_DAMAGE_STEP_AFTER", "ON_DAMAGE_STEP_END"}
        if tc_str in battle_tcs:
            base *= 0.9
    # P18修复: 召唤触发自身约束——只有当"这张卡"出现在召唤触发条件中（即此卡自身被召唤时）才应用×0.65折扣
    # 若"这张卡"仅出现在效果部分（如从墓地特殊召唤自身），则不应应用此折扣（卡19605133）
    summon_tcs = {"ON_SUMMON", "ON_NORMAL_SUMMON", "ON_SYNCHRO_SUMMON", "ON_FUSION_SUMMON",
                  "ON_XYZ_SUMMON", "ON_LINK_SUMMON", "ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"}
    if tc_str in summon_tcs:
        _full_text = (effect.condition_text or "") + " " + (effect.effect_text or "")
        if re.search(r'这张卡(?:的)?[^。，\n]{0,10}(?:同调|融合|超量|链接|连接|仪式|通常|特殊)?召唤成功', _full_text):
            base *= 0.65  # 自身约束折扣
    if effect.alternative_trigger:
        alt_window = 1.0
        for opt in effect.alternative_trigger.triggers:
            p = opt.timing_window if hasattr(opt, "timing_window") else opt.get("timing_window", 0.3)
            alt_window *= (1.0 - p)
        base = 1.0 - alt_window
    return clamp(base, 0.05, 1.0)


def _calculate_quality(atom: AtomEffect, card: Card, effect: Optional[Effect] = None) -> float:
    # P20修复·SEARCH原子不使用quality_multiplier（改用search_precision_multiplier）
    if atom.type and atom.type.startswith("SEARCH"):
        return 1.0
    if not atom.scopes_groups:
        return 1.0
    quality = 0.0  # OR语义：各ScopeGroup取最大值
    for scopes in atom.scopes_groups:
        scope_qualities = []
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else "ANY"
            # P55-FIX-4/P56-ARCH-1: scope types with value-dependent quality (LINK_STATE, SUMMON_ORIGIN)
            # 在这些情况下，scope_type是分类，value区分具体状态→用组合键 "TYPE_VALUE" 查询
            lookup_key = st
            if hasattr(scope, 'value') and scope.value:
                composite_key = f"{st}_{scope.value}"
                if composite_key in QUALITY:
                    lookup_key = composite_key
            # spec §3.2.1: SS语境 EXACT_NAME quality = 0.85（PLACE/SEARCH语境保留0.90）
            if st == "EXACT_NAME" and atom.type and (
                atom.type.startswith("SS_") or
                atom.type in ("FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON")
            ):
                scope_qualities.append(0.85)
                continue
            # §3.2.1 A MILL: 堆墓操作的ARCHETYPE_CARD/ARCHETYPE_MONSTER scope quality
            # 使用spec定义的1.0/0.9（而非QUALITY表中SEARCH导向的0.60/0.55）
            # 因为堆墓到墓地几乎总是可用资源，字段限定不降低价值
            if atom.type and atom.type.startswith("MILL"):
                if st == "ARCHETYPE_CARD":
                    scope_qualities.append(1.0)
                    continue
                elif st == "ARCHETYPE_MONSTER":
                    scope_qualities.append(0.9)
                    continue
            scope_qualities.append(QUALITY.get(lookup_key, 1.0))
        # §3.1 AND组: quality_of(group) = min(各scope类型乘数) × 0.85^(n-1)
        gq = min(scope_qualities) if scope_qualities else 1.0
        if len(scopes) >= 2:
            gq *= AND_COMPACT_PENALTY ** (len(scopes) - 1)
        quality = max(quality, gq)  # OR语义：取最优选择对应的质量乘数
    # P28-ISSUE-2: SPATIAL/ZONE 约束惩罚分化
    _spatial_zone_scope_types = frozenset({
        "SPATIAL", "ZONE",
        "LINKED_ZONE", "LINK_ARROW_POINTS_TO", "SAME_COLUMN", "ADJACENT_ZONE",
        "MAIN_MONSTER_ZONE", "EXTRA_MONSTER_ZONE", "PENDULUM_ZONE",
    })
    has_spatial_zone = any(
        s.scope_type in _spatial_zone_scope_types
        for group in atom.scopes_groups for s in group
    )
    if has_spatial_zone:
        # HAND来源修正×1.25：从手卡·墓地特召时SPATIAL只影响放置位置不影响能否找到目标
        if atom.source_locations and any(loc == "HAND" for loc in atom.source_locations):
            quality *= 1.25
        # IGNITION/QUICK修正×1.15：发动前提已被ISD惩罚过，SPATIAL不应重复叠加
        if effect is not None and effect.spell_speed >= 1:
            _departure_triggers = frozenset({
                TriggerCondition.ON_LEAVE_FIELD,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_EFFECT,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT_BATTLE,
                TriggerCondition.ON_DESTROYED_BY_OWN,
                TriggerCondition.ON_BANISHED,
                TriggerCondition.ON_BANISHED_FROM_HAND,
                TriggerCondition.ON_BANISHED_FROM_GY,
                TriggerCondition.ON_BANISHED_FROM_HAND_GY,
                TriggerCondition.ON_BANISHED_FROM_FIELD,
                TriggerCondition.ON_BANISHED_FROM_DECK,
                TriggerCondition.ON_TRIBUTED,
            })
            if effect.trigger_condition is None or effect.trigger_condition not in _departure_triggers:
                quality *= 1.15
    # P47-FIX-4: 代破scope四层复合折扣（含所有代破子类型）
    if atom.type and (atom.type.startswith("DESTROY_SUBSTITUTE") or atom.type == "DESTROY_SUBSTITUTE") and atom.scopes_groups:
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
    """来源位置乘数 — P55-ARCH-3: AND/OR复合来源 + NEGATE source_location区分(P45-GAP-NEGLOC)

    OR复合（默认·source_locations_and=False）:
        source_location_multiplier = Σ( P(source_i) × value(source_i) )
        其中 P(source_i) 从 atom.source_probabilities 获取，若空则等权=1/n

    AND复合（source_locations_and=True·"各"语义）:
        source_location_multiplier = min(各来源位置的乘数) × 0.75
        反映'必须全部满足'的额外约束

    P60: 新增 source_probabilities 非等权支持和 source_multiplier_bonus 附加修正。
    """
    if atom.source_locations:
        multipliers = [SOURCE_LOCATION.get(loc, 1.0) for loc in atom.source_locations]
        if atom.source_locations_and:
            # AND复合：取最窄来源 × 复合惩罚
            result = min(multipliers) * 0.75
        else:
            # OR复合：概率加权和
            if atom.source_probabilities:
                # 非等权：使用atom级概率权重
                prob_sum = sum(atom.source_probabilities.get(loc, 0.0) for loc in atom.source_locations)
                if prob_sum > 0:
                    weighted = 0.0
                    for loc in atom.source_locations:
                        w = atom.source_probabilities.get(loc, 0.0) / prob_sum
                        weighted += w * SOURCE_LOCATION.get(loc, 1.0)
                    result = weighted
                else:
                    result = sum(multipliers) / len(multipliers)
            else:
                # 等权默认
                result = sum(multipliers) / len(multipliers)
        # P60: source_multiplier_bonus 附加修正（如SS_RITUAL_FROM_HAND_NO_SPELL×1.10）
        result *= atom.source_multiplier_bonus
        return result
    # P45-GAP-NEGLOC: NEGATE source_location区分
    if atom.type and atom.type.startswith("NEGATE"):
        # 从文本推断negate来源位置
        if hasattr(atom, 'negate_source') and atom.negate_source:
            return SOURCE_LOCATION.get(atom.negate_source, 1.0)
        # 默认：场上发动=1.0, 手卡=0.8, 墓地=1.5
        # 此处保守取1.0（场上默认）
        return 1.0
    return 1.0


def _calculate_cost_penalty(cost: CostAtom, card: Card = None) -> float:
    """P52-ARCH-1: 成本二维修正模型
    cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate)
    """
    penalties = {
        "COST_TRIBUTE": -1.5, "COST_DISCARD": -1.0, "COST_SEND_TO_GY": -1.0,
        "COST_BANISH": -1.5, "COST_LP": -0.0005, "COST_DETACH_XYZ_MATERIAL": -0.8,
        "COST_RETURN_TO_HAND": -1.2,
        "COST_BANISH_FROM_HAND": -1.8, "COST_TRIBUTE_SELF": -1.0,
        "COST_DESTROY_OWN": -1.2, "COST_REMOVE_COUNTERS": -0.3,
        "COST_BANISH_SELF": -2.0,
        # P49-FIX-6: COST_BANISH_SELF按来源位置区分
        "COST_BANISH_SELF_FROM_FIELD": -3.0,  # 从场上除外（活跃资源损失）
        "COST_BANISH_SELF_FROM_GY": -1.5,     # 从墓地除外（死资源→机会成本低）
        # P30-GAP-3: COST_DETACH_XYZ_MATERIAL_MULTI「任意数量」期望策略估值
        "COST_DETACH_XYZ_MATERIAL_MULTI": -1.2,  # 一般取除2个超量素材
        # P52-FIX-1: 新cost类型
        "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": -2.0,
        # P53-ARCH-6: 阈值收敛cost
        "COST_TRIBUTE_THRESHOLD": -2.0,  # 每单位期望解放的基础值
        # P50-FIX-8: 从卡组除外指定卡名
        "COST_BANISH_FROM_DECK_NAMED": -3.5,
        # cost动词模式表: COST_SELF_LP_HALF / COST_SEND_SELF_TO_GY / COST_SEND_SELF_TO_GY_FROM_HAND
        "COST_SELF_LP_HALF": -4.0,             # 基本分变成一半
        "COST_SEND_SELF_TO_GY": -2.5,            # 把场上的这张卡送去墓地（spec §3.2.2）
        "COST_SEND_SELF_TO_GY_FROM_HAND": -2.0,  # 把手卡的这张卡送去墓地
        # P59新增·素材消耗成本（融合/同调/超量/链接素材）
        # 每消耗1只场上怪兽作为融合/同调/链接素材 → -1.5
        "COST_FUSION_MATERIAL_FIELD": -1.5,
        "COST_SYNCHRO_MATERIAL_FIELD": -1.5,
        "COST_LINK_MATERIAL_FIELD": -1.5,
        # 每消耗1只手上怪兽作为融合素材 → -2.0（类似丢弃但融合作战是资源转化非纯亏）
        "COST_FUSION_MATERIAL_HAND": -2.0,
        "COST_SYNCHRO_MATERIAL_HAND": -2.0,
        # 超量素材消耗 → -1.0（素材叠在下方可再利用，代价更小）
        "COST_XYZ_MATERIAL_FIELD": -1.0,
        # 从卡组取素材 → 素材消耗扣分减半
        "COST_FUSION_MATERIAL_DECK": -0.75,
    }
    base = penalties.get(cost.type, -0.5)
    if cost.type == "COST_LP":
        return base * cost.quantity  # LP cost = 每1000点扣0.5 (按spec §3.2.2)

    # P52-ARCH-1: 成本二维修正模型
    # cost_effective = base_penalty × (1 + condition_rarity_penalty) × (1 - synergy_rebate)
    # 注：availability_factor 不在此处应用，而是通过 P52-FIX-5 的 conditional_cost_penalty
    # 在 EFF 维度（eff.py）中单独处理
    effective = base * cost.quantity
    # condition_rarity_penalty反映"需前置条件"vs"手卡随时可付"的差异
    effective *= (1.0 + cost.condition_rarity_penalty)
    # synergy_rebate反映"cost可触发D中其他卡的TI价值"
    # P52-ARCH-4: cost_as_effect时cap=1.0（使synergy_rebate≥0.80~1.0完整生效）
    rebate_cap = 1.0 if cost.cost_as_effect_flag else 0.40
    effective *= (1.0 - min(cost.synergy_rebate, rebate_cap))
    # P56-FIX-1: deckbuilding_availability/gameplay_availability分层
    effective *= max(cost.deckbuilding_availability, 0.1) * max(cost.gameplay_availability, 0.05)
    # P53-ARCH-6: 阈值收敛cost
    if cost.threshold_converge is not None:
        tc = cost.threshold_converge
        effective *= tc.N_expected  # 期望解放数量倍乘
        # P53-ARCH-6-SPEC: converge_factor 收敛难度修正
        from utils import converge_factor_for_threshold
        effective *= converge_factor_for_threshold(tc.threshold_value)
    # P52-FIX-1: COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY细粒度修正
    # 表侧表示限定→额外×1.15（里侧卡不可用）
    # 永续魔法或者永续陷阱限定→额外×1.12（仅永续类型）
    if cost.type == "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY":
        for sc in cost.scope_constraints:
            if sc.scope_type == "BATTLE_POSITION" and sc.value == "FACEUP":
                effective *= 1.15
            if sc.scope_type == "CARD_TYPE" and sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                effective *= 1.12

    # P50-FIX-8: COST_BANISH_FROM_DECK_NAMED指定卡名→确定性损失
    # 若scope为指定卡名（EXACT_NAME），且D中仅1张→永久不可逆损失
    # condition_rarity_penalty=0.40已经包含在cost构建中，此处额外处理确定性损失
    if cost.type == "COST_BANISH_FROM_DECK_NAMED":
        if cost.scope and cost.scope.scope_type == "EXACT_NAME":
            # 指定卡名的除外→永久性不可逆损失（card被除外后不可再用）
            effective *= 1.25  # 额外确定性损失惩罚

    return effective


# ===== 共享资源池竞争（P30 ISSUE-1） =====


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
    if card.monster_type == MonsterType.XYZ:
        detach_effects = []
        for effect in card.effects:
            for cost in effect.costs:
                if cost.type in ("COST_DETACH_XYZ_MATERIAL", "COST_DETACH_XYZ_MATERIAL_MULTI"):
                    detach_effects.append(effect.id)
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
    for effect in card.effects:
        for cost in effect.costs:
            if cost.type == "COST_REMOVE_COUNTERS":
                counter_name = cost.counter_name
                if counter_name not in counter_effects_by_name:
                    counter_effects_by_name[counter_name] = []
                counter_effects_by_name[counter_name].append(effect.id)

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


def apply_shared_resource_penalty(icp_raw: float, card: Card, pools: List[SharedResourcePool]) -> float:
    """应用共享资源池竞争惩罚（§3.4 ISSUE-1 规范版本）

    对每个共享资源池，按效果价值排序：
    - 最优效果全额保留
    - 其余效果仅保留35%
    - 差额为总惩罚
    """
    penalty = 0.0
    for pool in pools:
        consuming_effects = [e for e in card.effects if e.id in pool.consuming_effects]
        if len(consuming_effects) < 2:
            continue
        # 按价值排序，最优效果全额，其余35%
        sorted_effects = sorted(consuming_effects,
                                key=lambda e: get_effect_icp_raw(e, card),
                                reverse=True)
        naive_sum = sum(get_effect_icp_raw(e, card) for e in sorted_effects)
        adjusted = get_effect_icp_raw(sorted_effects[0], card)
        for e in sorted_effects[1:]:
            adjusted += get_effect_icp_raw(e, card) * 0.35
        penalty += naive_sum - adjusted
    return clamp(icp_raw - penalty, 0.0, 10.0)


# ===== 设计性自毁成本（§3.4.1） =====

def _self_destruct_design_cost(card: Card) -> float:
    """自毁型卡片的净收益建模
    P50-FIX-5: conditional_negative_removability——可主动解除的负面弹性折扣
    """
    for effect in card.effects:
        tc_name = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ""
        if tc_name in ("ON_SUMMON", "ON_NORMAL_SUMMON"):
            has_self_destroy = any(
                a.type == "DESTROY" for a in effect.atoms
            ) and effect.is_mandatory and '这张卡' in effect.effect_text
            if has_self_destroy:
                base_cost = 2.5
                # 检查墓地触发效果（补偿）
                for ef2 in card.effects:
                    if ef2.trigger_condition.name in ("ON_DESTROYED", "ON_SENT_TO_GY"):
                        discount = min(0.80, abs(sum(a.base_value for a in ef2.atoms)) / 5.0)
                        return base_cost * (1.0 - discount)
                return base_cost
    # P50-FIX-5: NEGATIVE_AURA + PASSIVE_CONDITIONAL_SELF_DESTROY → 可主动解除
    has_negative_aura = any(a.type == 'NEGATIVE_AURA' for e in card.effects for a in e.atoms)
    has_conditional_destruct = any(a.type == 'PASSIVE_CONDITIONAL_SELF_DESTROY' for e in card.effects for a in e.atoms)
    if has_negative_aura and has_conditional_destruct:
        return -1.0 * 0.25  # 战术弹性折扣：75%负面减免
    return 0.0


# ===== P28: USE_RESTRICTION 惩罚 =====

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
    for effect in card.effects:
        if effect.trigger_condition != TriggerCondition.USE_RESTRICTION:
            continue
        text = effect.effect_text
        condition_text = getattr(effect, 'condition_text', '')
        full_text = condition_text + text
        # 区分条件约束型（"作为素材...必须是"）vs 禁止型（"不能作为素材"）
        # parse_effect_parts strips "的场合", so condition_text may not have it
        is_conditional_constraint = bool(re.search(
            r'作为.{0,20}(?:同调|融合|超量|链接|连接|XYZ)素材', condition_text
        )) and '必须是' in text
        is_prohibition = bool(re.search(
            r'(?:不能作为|不能当作).{0,10}(?:素材|召唤)', full_text
        ))
        if is_conditional_constraint and not is_prohibition:
            # 条件约束型: 卡牌可以用作素材，但其他素材需满足条件
            # 惩罚极低——只反映条件不便，不是禁止
            base_penalty = 0.2
        else:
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
                if other.name == card.name:
                    continue
                for o_eff in other.effects:
                    tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ''
                    if tc_name in ("SUMMON_RULE", "RITUAL_CONDITION"):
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


def _extract_costs_for_icp(effect: Effect) -> List[CostAtom]:
    """取effect的costs（兼容同名函数）"""
    return effect.costs


# ===== P57-FIX-2: 效果副作用自毁成本 =====

def _post_success_self_destruct_cost(card: Card) -> float:
    """效果成功结算后作为制衡机制的自毁
    "那之后，这张卡破坏"——不是cost/状态条件自毁
    """
    total_penalty = 0.0
    for effect in (card.effects + card.pendulum_effects):
        for atom in effect.atoms:
            if atom.self_destruct_consequence:
                is_pendulum = (card.pendulum_scale is not None
                               or (card.monster_type and card.monster_type.name == "PENDULUM"))
                if is_pendulum:
                    base = -1.5 * 0.55  # 灵摆：表侧进额外→可回收，net≈-0.83
                else:
                    base = -2.5  # 非灵摆：永久损失场上存在+墓地资源位置
                # 检查自身墓地触发效果（补偿）
                has_gy_compensation = any(
                    ef2.trigger_condition.name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_EFFECT_DESTROYED")
                    for ef2 in card.effects
                )
                if has_gy_compensation:
                    base *= 0.75  # designed_synergy_discount
                total_penalty += base
    return total_penalty


# ===== P54-ARCH-1: 元效果子系统 =====

def _meta_effect_grant_bonus(card: Card) -> float:
    """计算C通过元效果赋予D中其他卡的价值
    P54-ARCH-1: 精确公式 = Σ(被影响卡i的价值增量 × reachability_i / D_size)
    P57-FIX-3: META_COUNTER_PROTECTION特殊计算
    
    保守基线：在ICP阶段(D未传入)使用默认估值。
    SYN阶段的完整D-scan通过 _calc_meta_effect_synergy 给出精确值。
    """
    bonus = 0.0
    for effect in card.effects:
        for atom in effect.atoms:
            if atom.meta_effect_type is not None:
                mt = atom.meta_effect_type.name if hasattr(atom.meta_effect_type, 'name') else str(atom.meta_effect_type)
                base = atom.base_value if atom.base_value != 0.0 else 2.5
                
                # scope quality: 字段级=0.55, 场上连接怪兽=0.70, 墓地怪兽=0.65
                scope_q = 0.65
                if atom.meta_effect_scope:
                    for sc in atom.meta_effect_scope:
                        if sc.scope_type == "ARCHETYPE":
                            scope_q = 0.55
                        elif sc.scope_type == "SELF_ONLY":
                            scope_q = 1.0
                        elif sc.scope_type == "CARD_TYPE" and sc.value in ("LINK", "LINKED"):
                            scope_q = 0.70
                        elif sc.scope_type == "LOCATION" and sc.value == "GY":
                            scope_q = 0.65
                        elif sc.scope_type == "LOCATION" and sc.value == "FIELD":
                            scope_q = 0.70
                
                # P57-FIX-3: META_COUNTER_PROTECTION——通过反制主动保护队友
                if mt == "META_COUNTER_PROTECTION":
                    counter_rate = getattr(atom, 'counter_success_rate', 0.85)
                    # 此处使用ICP阶段保守估值：约1~3只D中卡片受益
                    expected_beneficiaries = 3
                    base = expected_beneficiaries * 0.35 * counter_rate / 1.0
                
                # condition_satisfaction概率：P(C在场且元效果活跃)
                atk = card.atk or 1500
                if atk >= 3000: P_persist = 0.90
                elif atk >= 2500: P_persist = 0.85
                elif atk >= 2000: P_persist = 0.75
                elif atk >= 1500: P_persist = 0.65
                else: P_persist = 0.50
                # PASSIVE_META_GRANT: 只要卡在场上一直适用
                if effect.trigger_condition.name == "PASSIVE_META_GRANT":
                    P_affected = P_persist  # 持续适用，但C越脆弱有效期越短
                else:
                    P_affected = 0.70
                
                # 归一化：base × scope质量 × 存活概率 × ICP缩放
                bonus += base * scope_q * P_affected * 0.6
    return bonus


# ===== P54-ARCH-1: 元效果子系统 精确公式（§2.3.2.2规范）=====

def effect_can_be_useful_in_opponent_turn(effect: Effect) -> bool:
    """判断效果在对方回合是否有用（§2.3.2.2规范）

    - 触发效果(ON_*)→在对方回合触发时天然有用（阻抗/干扰）
    - IGNITION效果→对方回合无用（只能在己方主要阶段发动）
    - CONDITIONAL_IGNITION_FROM_GY→升级SS2后在对方回合极其有用（墓地阻抗）
    """
    tc = effect.trigger_condition
    tc_name = tc.name if hasattr(tc, 'name') else str(tc)

    # 触发效果被动反应，天然在对方回合有用
    if tc_name.startswith('ON_'):
        return True

    # 起动效果→升级SS2后成为Quick Effect阻抗（§2.3.2.2规范）
    # 包含：墓地/除外/手卡的起动效果——SS2后在对方回合极有用
    if tc in (TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
              TriggerCondition.IGNITION_FROM_HAND):
        return True

    # 标准起动效果——只能在己方主要阶段发动
    if tc in (TriggerCondition.IGNITION,
              TriggerCondition.IGNITION_FROM_PENDULUM_ZONE,
              TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE):
        return False

    # PASSIVE/AUTO——持续适用，自然有用
    if tc in (TriggerCondition.RITUAL_CONDITION,
              TriggerCondition.PASSIVE, TriggerCondition.PASSIVE_SUBSTITUTE,
              TriggerCondition.PASSIVE_META_GRANT,
              TriggerCondition.PENDULUM_SCALE_PASSIVE,
              TriggerCondition.FIELD_ARCHETYPE_LIMIT,
              TriggerCondition.PASSIVE_CONDITIONAL_SELF_DESTROY,
              TriggerCondition.AUTO_APPLY_ON_SUMMON,
              TriggerCondition.SUMMON_RULE):
        return True

    # SS2/Quick效果天然对方回合可用
    if effect.spell_speed >= 2:
        return True

    return False


def calculate_reachability(C: Card, X: Card, affected_scope: List[ScopeCondition]) -> float:
    """计算卡X被C的元效果覆盖到的概率（§2.3.2.2规范）

    - 若affected_scope含FIELD→需要X在场上，reachability = X.ISD / 10.0
    - 若affected_scope含GY→需要X在墓地，使用墓地到达率
    - 考虑X的ISD（能否实际出场/进墓）
    """
    has_field_loc = any(
        sc.scope_type == "LOCATION" and sc.value in ("FIELD", "MONSTER_ZONE", "SPELL_TRAP_ZONE")
        for sc in affected_scope
    )
    has_gy_loc = any(
        sc.scope_type == "LOCATION" and sc.value == "GY"
        for sc in affected_scope
    )

    if has_field_loc:
        # 场上reachability：X越易出场越高
        atk = X.atk or 1500
        level = X.level or 4
        isd_est = min(10.0, 3.0 + atk / 500.0 + level / 2.0)
        return isd_est / 10.0
    elif has_gy_loc:
        # 墓地reachability：怪兽卡更容易进墓
        if X.card_type == CardType.MONSTER:
            return 0.65
        else:
            return 0.30
    else:
        return 0.50


def _persistence_factor(C: Card) -> float:
    """元效果持有卡C在场上的存活因子（§2.3.2.2公式第3步）"""
    atk = C.atk or 1500
    if atk >= 3000:
        return 0.90
    elif atk >= 2500:
        return 0.85
    elif atk >= 2000:
        return 0.75
    elif atk >= 1500:
        return 0.65
    else:
        return 0.50


def _scope_condition_matches_card(X: Card, sc: ScopeCondition) -> bool:
    """检查单张卡X是否匹配单个ScopeCondition（§2.3.2.2 scope_matches）

    支持scope_type:
      ARCHETYPE / ARCHETYPE_MONSTER / ARCHETYPE_CARD, RACE, ATTRIBUTE,
      EXACT_NAME, CARD_TYPE, MONSTER_CARD_TYPE / MONSTER_CARD_TYPE_SINGLE,
      ABILITY, LEVEL (with LTE/GTE/EQ), ATK_RANGE, LOCATION, SELF_ONLY, SELF_EXCLUDED,
      SUMMON_TYPE, BATTLE_POSITION, CONTROL, SPATIAL, ZONE, CHAIN_REFERENCE,
      ANY_MONSTER, ANY_CARD
    """
    st = sc.scope_type
    sv = sc.value
    if st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD"):
        # ARCHETYPE_MONSTER 额外检查必须是怪兽，ARCHETYPE_CARD 无额外限制
        if st == "ARCHETYPE_MONSTER" and X.card_type != CardType.MONSTER:
            return False
        return sv in X.archetypes
    elif st == "RACE":
        op = getattr(sc, 'operator', 'EQ')
        return (sv == X.race) != (op == "NEQ")
    elif st == "ATTRIBUTE":
        op = getattr(sc, 'operator', 'EQ')
        return (sv == X.attribute) != (op == "NEQ")
    elif st == "EXACT_NAME":
        return sv == X.name
    elif st == "CARD_TYPE":
        # spec line 9185-9197: CARD_TYPE中文值匹配
        if sv in ("LINK", "LINKED"):
            return X.link_rating is not None and X.link_rating > 0
        ct_name = X.card_type.name if hasattr(X.card_type, 'name') else str(X.card_type)
        if sv in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
            return ct_name in ("SPELL", "TRAP")
        elif sv in ("魔法卡",):
            return ct_name == "SPELL"
        elif sv in ("陷阱卡",):
            return ct_name == "TRAP"
        elif sv in ("怪兽卡", "怪兽"):
            return ct_name == "MONSTER"
        if sv in ("MONSTER", "SPELL", "TRAP"):
            return sv == ct_name
        return False
    elif st in ("MONSTER_CARD_TYPE", "MONSTER_CARD_TYPE_SINGLE"):
        # spec line 9195-9208: MONSTER_CARD_TYPE中文→枚举映射
        if X.monster_type is None:
            return False
        MONSTER_TYPE_CN_TO_ENUM = {
            "通常怪兽": "NORMAL", "效果怪兽": "EFFECT",
            "融合怪兽": "FUSION", "同调怪兽": "SYNCHRO",
            "超量怪兽": "XYZ", "链接怪兽": "LINK",
            "连接怪兽": "LINK", "仪式怪兽": "RITUAL",
            "灵摆怪兽": "PENDULUM",
        }
        enum_value = MONSTER_TYPE_CN_TO_ENUM.get(sv, sv.upper())
        return X.monster_type.name == enum_value
    elif st == "ABILITY":
        ability_map = {
            'SPIRIT': X.is_spirit or X.inferred_spirit, 'TUNER': X.is_tuner,
            'GEMINI': X.is_gemini, 'FLIP': X.is_flip,
            'TOON': X.is_toon, 'UNION': X.is_union,
        }
        return ability_map.get(sv, False)
    elif st == "LEVEL":
        # spec line 9172-9179: LEVEL with operators LTE/GTE/EQ
        lv = getattr(X, 'level', None) or 0
        try:
            val = int(sv)
        except (ValueError, TypeError):
            return False
        op = getattr(sc, 'operator', 'EQ')
        if op == 'LTE':
            return lv <= val
        elif op == 'GTE':
            return lv >= val
        else:
            return lv == val
    elif st == "LEVEL_EXACT":
        lv = getattr(X, 'level', None) or getattr(X, 'rank', None) or 0
        try:
            return lv == int(sv)
        except (ValueError, TypeError):
            return False
    elif st == "ATK_RANGE":
        atk = getattr(X, 'atk', None) or 0
        try:
            min_val = int(getattr(sc, 'min', 0) or 0)
            max_val = int(getattr(sc, 'max', 99999) or 99999)
        except (ValueError, TypeError):
            min_val, max_val = 0, 99999
        return min_val <= atk <= max_val
    elif st == "LOCATION":
        return True  # Location是可达性条件，在calculate_reachability中处理
    elif st == "SELF_ONLY":
        return sv == X.name
    elif st == "SELF_EXCLUDED":
        return True  # 调用时已排除C自身
    elif st == "SUMMON_TYPE":
        # 此类型用于 trigger_constraint，不在 isd 匹配中使用
        return True  # 默认通过，在TI匹配时由TriggerConstraint处理
    elif st == "BATTLE_POSITION":
        # 表示形式匹配（动态属性，不在静态card匹配中使用）
        return True  # 默认通过
    elif st == "CONTROL":
        # 控制者匹配："自己场上" / "对方场上"
        # 静态匹配中无法判断 → 默认通过（由 TO/TI 动态检查）
        return True
    elif st == "SPATIAL":
        # 空间关系匹配：在静态 card 匹配中无法评估——SPATIAL 依赖场上布置
        # 默认返回 True（在动态 TI/TO 匹配中由实际场面状态判定）
        return True
    elif st == "ZONE":
        # 区域约束匹配：静态 card 匹配中无法判定区域占用
        # 默认返回 True（在动态 ISD/出场路径判定中处理）
        return True
    elif st == "CHAIN_REFERENCE":
        # 链式参照（"那张卡"）：仅指代触发事件的源卡
        # 静态匹配无法判定，默认返回 True
        return True
    elif st == "ANY_MONSTER":
        return X.card_type == CardType.MONSTER
    elif st == "ANY_CARD":
        return True
    return False


# §4.2 match_single_scope 公共接口（委托给 _scope_condition_matches_card）
def match_single_scope(scope_cond: ScopeCondition, card: Card) -> bool:
    """检查卡片card是否匹配单个scope条件。

    在 §4.2 的 match_single_scope 中，ABILITY 匹配规则：
    检查卡片的对应能力属性（如 card.is_tuner 对应 TUNER，
    card.is_gemini 对应 GEMINI 等）。
    """
    return _scope_condition_matches_card(card, scope_cond)


def matches(card_in_deck: Card, scopes_groups: List[List[ScopeCondition]]) -> bool:
    """
    检查card_in_deck是否匹配scopes_groups中的任一ScopeGroup（OR语义）。

    ScopeGroup之间为OR关系，任一ScopeGroup全部满足 → 整体满足。
    空scopes_groups = 无限制 → 返回True。

    spec line 9141-9147: matches函数
    """
    if not scopes_groups:
        return True
    for group in scopes_groups:
        if matches_group(card_in_deck, group):
            return True
    return False


def matches_group(card_in_deck: Card, group: List[ScopeCondition]) -> bool:
    """
    检查card_in_deck是否满足group内所有scope条件（AND语义）。

    spec line 9149-9155: matches_group函数
    """
    if not group:
        return True
    for scope in group:
        if not match_single_scope(scope, card_in_deck):
            return False
    return True


def calculate_meta_effect_value(
    C: Card, D: List[Card],
    meta_type: MetaEffectType,
    affected_scope: List[ScopeCondition],
) -> float:
    """计算C的元效果对D中其他卡产生的总价值（§2.3.2.2精确公式）

    参数:
        C: 持有元效果的卡片
        D: 己方卡组
        meta_type: 元效果类型（如META_SPELL_SPEED_UPGRADE）
        affected_scope: 被影响卡的范围条件列表

    返回: 元效果的总ICP贡献
    """
    total_value = 0.0
    affected_cards: List[Card] = []

    # 1. 确定受影响卡集合
    for X in D:
        if X.name == C.name:
            continue  # X != C
        matches_all = True
        for sc in affected_scope:
            if not _scope_condition_matches_card(X, sc):
                matches_all = False
                break
        if matches_all:
            affected_cards.append(X)

    if not affected_cards:
        return 0.0

    # 2. 计算每张受影响卡的价值增量
    for X in affected_cards:
        reachability = calculate_reachability(C, X, affected_scope)

        if meta_type == MetaEffectType.META_SPELL_SPEED_UPGRADE:
            # spell_speed升级：X的每个SS1效果→临时变为SS2
            for effect in X.effects:
                if effect.spell_speed == 1 and effect_can_be_useful_in_opponent_turn(effect):
                    icp_before = sum(a.base_value for a in effect.atoms)
                    # SS1→SS2：speed_mult从1.0→1.3，增量=0.3×ICP_before
                    value_delta = icp_before * 0.3
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_SPELL_SPEED_DOWNGRADE:
            # 降级：X的每个SS2效果→降到SS1
            for effect in X.effects:
                if effect.spell_speed >= 2:
                    icp_before = sum(a.base_value for a in effect.atoms)
                    # SS2→SS1：speed_mult从1.3→1.0，降幅≈0.23
                    value_delta = icp_before * 0.23
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_ACTIVATION_TIMING_EXPAND:
            # 时间窗口扩展：扩展X的可用时间窗口
            for effect in X.effects:
                if effect.spell_speed == 1:
                    icp_before = sum(a.base_value for a in effect.atoms)
                    # 窗口扩展增量≈20%
                    value_delta = icp_before * 0.20
                    total_value += value_delta * reachability

        elif meta_type == MetaEffectType.META_PROTECTION_GRANT:
            # 保护赋予：X获得额外保护→VUL降低→ICP间接提升
            # §5.10 spec系数: vul_improvement × 0.5
            atk = X.atk or 1500
            level = X.level or 4
            vul_delta = min(3.5, 1.5 + atk / 2000.0 + level / 6.0)
            total_value += vul_delta * 0.5 * reachability

        elif meta_type == MetaEffectType.META_NEGATION_IMMUNITY_GRANT:
            # 效果无效化免疫
            for effect in X.effects:
                icp_total = sum(a.base_value for a in effect.atoms)
                total_value += icp_total * 0.15 * reachability

        elif meta_type == MetaEffectType.META_ATK_DEF_AURA:
            # ATK/DEF光环
            # §5.10 spec系数: combat_gain × 0.3
            atk_bonus = 500
            m = re.search(r'攻击力.{0,5}(?:上升|下降)(\d+)', C.effect_text)
            if m:
                atk_bonus = int(m.group(1))
            combat_gain = atk_bonus / 2000.0
            total_value += combat_gain * 0.3 * reachability

        elif meta_type == MetaEffectType.META_COUNTER_PROTECTION:
            # P57-FIX-3: 反制保护
            value_delta = 0.35 * 0.85 * 0.5
            total_value += value_delta * reachability

    # 3. 衰减因子：元效果依赖C在场上存活
    persistence_factor = _persistence_factor(C)
    total_value *= persistence_factor

    # 4. 归一化到大卡组
    total_value /= max(len(D), 1)

    return total_value


def _calc_meta_effect_synergy(card: Card, deck: List[Card]) -> float:
    """SYN阶段完整D-scan元效果价值（§2.3.2.2精确公式）

    遍历card的所有元效果原子，对每个元效果使用calculate_meta_effect_value
    进行完整的卡组扫描，计算被影响卡的价值增量总和。
    """
    total = 0.0
    for effect in card.effects:
        for atom in effect.atoms:
            if atom.meta_effect_type is not None:
                mt = atom.meta_effect_type
                scope = atom.meta_effect_scope
                total += calculate_meta_effect_value(card, deck, mt, scope)
    return total


def calculate_meta_effect_synergy(C: Card, D: List[Card]) -> float:
    """§5.10: 计算C的元效果对D中其他卡的协同贡献（spec公开接口）

    元效果是"赋能型"TO——C不是直接触发X的效果，
    而是让X的效果变得更有价值。这不同于传统TO的"C对X提供支援/检索/苏生"。

    §5.10 spec算法实现。遍历C的effects，对每条效果检查其是否为
    PASSIVE_META_GRANT类型，若是对D中每张X评估元效果赋能的价值增量。
    对于非PASSIVE_META_GRANT但含meta effect atom的效果，委托_comprehensive
    版本全面处理。
    """
    meta_synergy = 0.0

    # §5.10 spec精确路径：仅处理effect.trigger_condition == PASSIVE_META_GRANT
    for effect in C.effects:
        if effect.trigger_condition == TriggerCondition.PASSIVE_META_GRANT:
            meta = parse_meta_effect_grant(effect)
            if meta is None:
                continue
            for X in D:
                if X.name == C.name:
                    continue
                if scope_matches(X, meta["affected_scope"]):
                    mt = meta["meta_type"]
                    if mt == MetaEffectType.META_SPELL_SPEED_UPGRADE:
                        db_delta = estimate_db_delta_from_ss_upgrade(X)
                        meta_synergy += db_delta * calculate_reachability(C, X, meta["affected_scope"])
                    elif mt == MetaEffectType.META_PROTECTION_GRANT:
                        vul_improvement = estimate_vul_improvement(X, meta)
                        meta_synergy += vul_improvement * 0.5
                    elif mt == MetaEffectType.META_ATK_DEF_AURA:
                        combat_gain = estimate_combat_value_gain(X, meta)
                        meta_synergy += combat_gain * 0.3

    # 非PASSIVE_META_GRANT但含meta effect atom的效果 → 全面扫描兜底
    meta_synergy += _calc_meta_effect_synergy_non_passive_meta_grant(C, D)

    meta_synergy /= max(len(D), 1)
    return meta_synergy


def _calc_meta_effect_synergy_non_passive_meta_grant(card: Card, deck: List[Card]) -> float:
    """扫描非PASSIVE_META_GRANT效果中的meta_effect_type原子（兜底路径）"""
    total = 0.0
    for effect in card.effects:
        if effect.trigger_condition == TriggerCondition.PASSIVE_META_GRANT:
            continue  # 已在calculate_meta_effect_synergy主路径处理
        for atom in effect.atoms:
            if atom.meta_effect_type is not None:
                total += calculate_meta_effect_value(card, deck, atom.meta_effect_type, atom.meta_effect_scope)
    return total


def parse_meta_effect_grant(effect: Effect) -> Optional[dict]:
    """§5.10 spec: 从effect中提取元效果信息（meta.meta_type, meta.affected_scope）

    从effect的atoms中查找第一个带meta_effect_type的atom，
    返回 {"meta_type": MetaEffectType, "affected_scope": List[ScopeCondition]}。
    若无任何atom携带meta_effect_type，返回None。

    与原detect_passive_meta_grant的区别：后者从原始文本检测元效果模式
    （parser阶段），而此函数在scoring阶段从已解析的原子中提取信息。
    """
    for atom in effect.atoms:
        if atom.meta_effect_type is not None:
            return {
                "meta_type": atom.meta_effect_type,
                "affected_scope": atom.meta_effect_scope or [],
                "source_text": effect.effect_text or "",
            }
    return None


def scope_matches(X: Card, affected_scope: List[ScopeCondition]) -> bool:
    """§5.10 spec: 检查卡X是否匹配元效果的affected_scope范围

    对affected_scope中的每条ScopeCondition逐一检查，
    全部匹配才返回True（AND语义）。
    """
    if not affected_scope:
        return True
    for sc in affected_scope:
        if not _scope_condition_matches_card(X, sc):
            return False
    return True


def estimate_db_delta_from_ss_upgrade(X: Card) -> float:
    """§5.10 spec: 评估卡X因spell_speed从SS1升级到SS2产生的DB增量

    X的每个SS1效果→临时变为SS2，在DB维度上产生增量。
    增量 = Σ(效果原子base_value) × 0.3（speed_mult从1.0→1.3）。
    """
    total_delta = 0.0
    for effect in X.effects:
        if effect.spell_speed == 1 and effect_can_be_useful_in_opponent_turn(effect):
            icp_before = sum(a.base_value for a in effect.atoms)
            total_delta += icp_before * 0.3
    return total_delta


def estimate_vul_improvement(X: Card, meta: dict) -> float:
    """§5.10 spec: 评估卡X获得保护后VUL降低带来的价值提升

    VUL改善 = min(3.5, 1.5 + ATK/2000 + level/6)
    """
    atk = X.atk or 1500
    level = X.level or 4
    vul_delta = min(3.5, 1.5 + atk / 2000.0 + level / 6.0)
    return vul_delta


def estimate_combat_value_gain(X: Card, meta: dict) -> float:
    """§5.10 spec: 评估卡X因ATK/DEF光环提升的战斗价值增量

    战斗价值增量 = ATK_bonus / 2000.0
    从meta关联的C的效果文本解析ATK上升数值，默认500。
    """
    atk_bonus = 500
    # 从meta来源的effect_text中提取ATK上升数值
    # meta dict不计C的引用，暂返回默认值；若meta携带source_text字段则使用
    source_text = meta.get("source_text", "")
    if source_text:
        m = re.search(r'攻击力.{0,5}(?:上升|下降)(\d+)', source_text)
        if m:
            atk_bonus = int(m.group(1))
    return atk_bonus / 2000.0


# ===== P54-FIX-5: 共享OPT max聚合调整 =====

# ===== 共享OPT检测辅助函数（§2.5 spec对齐） =====

def detect_shared_opt_effects(card: Card) -> List[List[Effect]]:
    """检测卡片的共享OPT效果组，返回效果组列表。
    每组中所有effect共享同一次使用次数（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）。
    例：自奏之阶（Crescendo）→ ①和②共享OPT → [[eff_1, eff_2]]
    """
    shared_groups: Dict[int, List[Effect]] = {}
    for eff in card.effects:
        if eff.shared_opt_group is not None:
            gid = eff.shared_opt_group
            shared_groups.setdefault(gid, []).append(eff)
    return list(shared_groups.values())


def extract_affected_effect_numbers(card: Card) -> List[int]:
    """从卡片文本中提取共享OPT声明的受影响的编号列表。
    如"这个卡名的①②的效果1回合只能有1次使用其中任意1个" → [1, 2]
    """
    m = re.search(r'这个卡名的([\u2460-\u2473]+)的效果1回合只能有1次使用其中任意1个', card.effect_text)
    if m:
        numbers = []
        for ch in m.group(1):
            num = ord(ch) - ord('\u2460') + 1
            numbers.append(num)
        return numbers
    return []


# §2.5 spec对齐: extract_affected_numbers_from_freq_text 作为同一函数的别名
extract_affected_numbers_from_freq_text = extract_affected_effect_numbers


def _shared_opt_adjustment(card: Card, deck: Optional[List[Card]] = None) -> float:
    """共享OPT（"这个卡名的①②的效果1回合只能有1次使用其中任意1个"）
    效果组使用max聚合+flexibility_bonus而非求和。
    同时填充card.effect_group_icp[group_id] = aggregated_value。
    §2.5 spec对齐: 设置shared_opt_detected/icp_aggregation_mode/aggregation_mode。
    """
    shared_groups: Dict[int, List[Effect]] = {}
    for effect in card.effects:
        if effect.shared_opt_group is not None:
            gid = effect.shared_opt_group
            shared_groups.setdefault(gid, []).append(effect)

    if not shared_groups:
        return 0.0

    # §2.5 spec对齐: 标记共享OPT模式
    card.shared_opt_detected = True
    card.icp_aggregation_mode = 'SHARED_OPT_MAX'

    adjustment = 0.0
    card.effect_group_icp.clear()
    for gid, effects in shared_groups.items():
        values = []
        for effect in effects:
            # §2.5 spec对齐: 标记组内效果为MAX_IN_GROUP聚合模式
            effect.aggregation_mode = 'MAX_IN_GROUP'
            # 计算该effect的ICP贡献
            try:
                eff_val = calculate_effect_icp(effect, card, deck)
            except:
                eff_val = sum(a.base_value for a in effect.atoms) * 0.5
            values.append(eff_val)

        if len(values) >= 2:
            sum_val = sum(values)
            max_val = max(values)
            flexibility_bonus = 0.5  # 可选更优项
            adjusted = max_val + flexibility_bonus
            # 存储聚合值到effect_group_icp（§2.5 spec对齐）
            card.effect_group_icp[gid] = adjusted
            # 从原始sum中减去过度计分的部分
            overcount = sum_val - adjusted
            adjustment -= overcount
    return adjustment


# ===== P53-FIX-3/P53-ARCH-7: 辅助函数 =====

def _detect_stat_replacement(card: Card) -> bool:
    """检测身板替代范式：同一Effect同时含ATK_BECOME和DEF_BECOME
    此Effect本质上重写了卡的身板数据，应替代而非叠加BATTLE_STAT_VALUE
    """
    for effect in card.effects:
        has_atk_become = any(a.type == "ATK_BECOME" for a in effect.atoms)
        has_def_become = any(a.type == "DEF_BECOME" for a in effect.atoms)
        if has_atk_become and has_def_become:
            return True
    return False


def _check_post_destruct_synergy(card: Card, atom: AtomEffect) -> bool:
    """检查自毁后自身其他效果可否再利用该状态
    若有墓地效果/除外区触发等→designed_synergy
    """
    for ef2 in card.effects:
        tc_name = ef2.trigger_condition.name if hasattr(ef2.trigger_condition, 'name') else ""
        if tc_name in ("ON_DESTROYED", "ON_SENT_TO_GY", "ON_BANISHED", "ON_LEAVE_FIELD"):
            return True
        # 墓地发动效果
        if ef2.activation_source in (ActivationSource.GY,):  # GY
            return True
    return False


# ===== P56-ARCH-3: 指名卡依赖度评估 =====

# ===== §3.4.4 P56-ARCH-3: 指名卡依赖度评估 =====


def extract_exact_names(text: str) -> Set[str]:
    """从效果/成本文本中提取精确卡名引用（「XX」格式）

    排除字段引用模式：「XX」后跟怪兽/卡/魔法/陷阱等→字段引用而非精确卡名。

    Args:
        text: 效果或成本文本

    Returns:
        精确卡名集合
    """
    names = set()
    for m in re.finditer(r'「([^」]+)」', text):
        name = m.group(1)
        # 排除字段引用模式
        after = text[m.end():m.end()+5]
        if re.match(r'(?:怪兽|卡|魔法|陷阱|字段)', after):
            continue
        names.add(name)
    return names


def compute_base_ICP(card: Card, deck: Optional[List[Card]] = None) -> float:
    """计算C在不考虑任何指名卡依赖时的完整ICP

    与calculate_icp同义——ICP计算本身不内嵌指名卡依赖折扣
    （指名卡折扣在aggregator.score_card中外部调用）。

    Args:
        card: 待评估卡片
        deck: 卡组列表（可选，用于精准检测）

    Returns:
        ICP值（0~10）
    """
    return calculate_icp(card, deck)


def infer_required_location(card: Card, card_name: str) -> str:
    """推断指名卡在cost/effect中所需的区域位置

    基于启发式规则：
    1. 检查cost scope约束中的LOCATION类型
    2. 检查cost type推断位置
    3. 检查effect atom的source_locations
    4. 默认DECK

    Args:
        card: 当前被评估的卡片
        card_name: 指名卡名

    Returns:
        位置字符串: GY / FIELD / HAND / BANISH / DECK
    """
    for effect in card.effects:
        # 1. 检查cost scope指向此card_name的位置
        for cost in effect.costs:
            # 检查scope_constraints中的LOCATION
            for sc in cost.scope_constraints:
                if sc.scope_type == "LOCATION":
                    val = sc.value.upper()
                    if val in ("GY", "FIELD", "HAND", "BANISH", "DECK"):
                        return val
            # 检查cost是否指向此card_name
            is_named_cost = (
                (cost.scope and cost.scope.scope_type == "EXACT_NAME" and cost.scope.value == card_name)
                or any(sc.scope_type == "EXACT_NAME" and sc.value == card_name for sc in cost.scope_constraints)
            )
            if is_named_cost:
                if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                    return "DECK"
                elif cost.type in ("COST_BANISH", "COST_BANISH_SELF_FROM_GY",
                                   "COST_SEND_TO_GY", "COST_SEND_SELF_TO_GY",
                                   "COST_SEND_SELF_TO_GY_FROM_HAND"):
                    return "GY"
                elif cost.type in ("COST_BANISH_SELF", "COST_BANISH_SELF_FROM_FIELD",
                                   "COST_TRIBUTE_SELF", "COST_DESTROY_OWN",
                                   "COST_DESTROY_SELF", "COST_TRIBUTE"):
                    return "FIELD"
                elif cost.type == "COST_BANISH_FROM_HAND":
                    return "HAND"
                elif cost.type == "COST_DISCARD":
                    return "HAND"
                elif cost.type in ("COST_FUSION_MATERIAL_DECK", "COST_FUSION_MATERIAL_HAND",
                                   "COST_SYNCHRO_MATERIAL_FIELD", "COST_SYNCHRO_MATERIAL_HAND",
                                   "COST_XYZ_MATERIAL_FIELD", "COST_LINK_MATERIAL_FIELD"):
                    return "FIELD"
                return "GY"

        # 2. 检查effect atoms中scope指向此card_name的位置
        for atom in effect.atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME" and scope.value == card_name:
                        # 从atom的source_locations推断
                        if atom.source_locations:
                            first_loc = next(iter(atom.source_locations))
                            if first_loc in ("GY", "FIELD", "HAND", "BANISH", "DECK"):
                                return first_loc
                        # 从atom type推断位置
                        if atom.type and atom.type.startswith("SS_FROM"):
                            return "DECK"      # 特殊召唤→卡需在卡组
                        if atom.type and atom.type.startswith("SEARCH"):
                            return "DECK"      # 检索→卡需在卡组
                        if atom.type and atom.type.startswith("RECOVER"):
                            return "GY"        # 回收→卡需在墓地
                        if atom.type in ("DESTROY", "BOUNCE", "SPIN",
                                         "SEND_TO_GY", "BANISH", "TRIBUTE"):
                            return "FIELD"     # 去除→需在场上
                        if atom.type == "DRAW":
                            return "DECK"      # 抽卡→卡在卡组
                        if atom.type in ("LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK",
                                         "ATK_GAIN", "DEF_GAIN", "ATK_BECOME", "DEF_BECOME"):
                            return "FIELD"     # 数值变更→需在场上
                        break  # 使用第一个匹配的atom

    return "DECK"  # 默认


def named_card_dependency_score(card: Card, deck: List[Card]) -> List[NamedCardDependencyProfile]:
    """评估C对EXACT_NAME指定卡的依赖程度及条件ICP衰减（§3.4.4 spec）

    扫描C的全部效果文本：
    1. 从cost_text和atom scopes_groups中提取所有EXACT_NAME引用
    2. 对每个指名卡名，计算：
       - dependent_value = 引用该卡名的效果的effect_ICP之和
       - severity = dependent_value / max(base_ICP, 0.1)
       - 条件价值 = standalone + dependent_value × P(available)

    返回：NamedCardDependencyProfile列表
    """
    from probability_tables import DEFAULT_LOCATION_PROBS

    # 1. 扫描所有指名卡引用（含cost_text和scope）
    all_named_refs = set()
    for effect in card.effects:
        if effect.cost_text:
            for name in extract_exact_names(effect.cost_text):
                all_named_refs.add(name)
        for atom in effect.atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME":
                        all_named_refs.add(scope.value)

    if not all_named_refs:
        return []  # 无指名依赖→空列表

    # 计算完整ICP（不考虑指名卡依赖作为baseline）
    base_ICP = compute_base_ICP(card, deck)

    # 预计算每个effect的ICP用于dependent_value
    effect_icp_map: Dict[int, float] = {}
    for effect in card.effects:
        if effect.id >= 0:
            effect_icp_map[effect.id] = calculate_effect_icp(effect, card, deck)

    profiles = []

    for ref_name in all_named_refs:
        if ref_name == card.name:
            continue  # 跳过自身引用

        # 计算依赖严重度 = 引用此卡名的effect_ICP之和 / base_ICP
        dependent_value = 0.0
        for effect in card.effects:
            all_text = (effect.effect_text or "") + (effect.cost_text or "")
            if ref_name in extract_exact_names(all_text):
                if effect.id >= 0 and effect.id in effect_icp_map:
                    dependent_value += effect_icp_map[effect.id]
                else:
                    dependent_value += calculate_effect_icp(effect, card, deck)
        severity = dependent_value / max(base_ICP, 0.1)
        severity = min(1.0, severity)  # 夹紧到[0,1]

        # D中的可得性
        count_in_D = sum(1 for c in deck if c.name == ref_name)
        p_in_D = min(1.0, count_in_D / 3.0)

        # 所需位置的概率（从cost/effect的source_location推断）
        required_loc = infer_required_location(card, ref_name)
        p_location = DEFAULT_LOCATION_PROBS.get(required_loc, 0.5)

        # 计算条件价值
        standalone = base_ICP - dependent_value
        p_available = p_in_D * p_location
        conditional = standalone + dependent_value * p_available

        profiles.append(NamedCardDependencyProfile(
            dependent_card=card.name,
            named_card=ref_name,
            dependency_severity=severity,
            p_in_D=p_in_D,
            p_in_location_given_in_D=p_location,
            standalone_ICP=standalone,
            conditional_ICP=conditional
        ))

    return profiles


# ===== P51-ARCH-3: 跨效果约束传播 =====

def _cross_effect_constraint_penalty(card: Card) -> float:
    """Effect[i]的限制产出→封锁Effect[j]触发条件
    
    P51-ARCH-3: 三类约束传播模式
    模式1: 攻击限制→攻击宣言触发失效
    模式2: 条件性自身行为限制/不能发动效果→ON_*触发失效
    模式3: 召唤限制→召唤触发失效
    """
    penalty = 0.0
    for i, ei in enumerate(card.effects):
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
                for j, ej in enumerate(card.effects):
                    if i == j: continue
                    if ej.trigger_condition.name == 'ON_ATTACK_DECLARED':
                        penalty += 0.15
            # NEGATIVE_AURA（不能攻击）→同样封锁攻击触发
            if a.type == 'NEGATIVE_AURA':
                for j, ej in enumerate(card.effects):
                    if i == j: continue
                    if ej.trigger_condition.name == 'ON_ATTACK_DECLARED':
                        penalty += 0.2

        # ===== 模式2: 不能发动效果→ON_*触发失效 =====
        # 通过self_lock或SELF_BEHAVIOR_RESTRICTION检测
        blocked_effect_triggers = {
            'IGNITION', 'CONDITIONAL_IGNITION_FROM_HAND',
            'CONDITIONAL_IGNITION_FROM_GY', 'CONDITIONAL_IGNITION_FROM_HAND_GY',
            'CONDITIONAL_IGNITION_FROM_BANISH', 'CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE'
        }
        if has_activation_lock:
            for j, ej in enumerate(card.effects):
                if i == j: continue
                if ej.trigger_condition.name in blocked_effect_triggers:
                    penalty += 0.30
        # 额外检测: SELF_BEHAVIOR_RESTRICTION涉及'不能发动效果'变体（sub_type=SELF_CANNOT_ACTIVATE）
        for a in ei.atoms:
            if a.type == 'SELF_BEHAVIOR_RESTRICTION' and a.sub_type == 'SELF_CANNOT_ACTIVATE':
                for j, ej in enumerate(card.effects):
                    if i == j: continue
                    if ej.trigger_condition.name in blocked_effect_triggers:
                        penalty += 0.25

        # ===== 模式3: 召唤限制→召唤触发失效 =====
        blocked_summon_triggers = {
            'ON_SUMMON', 'ON_SPECIAL_SUMMON', 'ON_NORMAL_SUMMON', 'ON_FLIP_SUMMON'
        }
        if has_summon_lock:
            for j, ej in enumerate(card.effects):
                if i == j: continue
                if ej.trigger_condition.name in blocked_summon_triggers:
                    penalty += 0.40  # 召唤方式被封锁→完全无法触发
    return min(penalty, 1.0)


# ===== §3.4: self_enabling_chain_bonus（自设置链条） =====

def _self_enabling_chain_bonus(card: Card) -> float:
    """cost/effect为另一效果创造触发前提→自足性奖励"""
    bonus = 0.0
    for i, ei in enumerate(card.effects):
        for j, ej in enumerate(card.effects):
            if i == j: continue
            # cost将自身送去墓地→另一效果trigger=SELF_IN_GY
            for cost in ei.costs:
                if cost.type in ("COST_SEND_TO_GY", "COST_TRIBUTE_SELF", "COST_BANISH_SELF"):
                    if ej.trigger_constraint and ej.trigger_constraint.constraint_type == "SELF_IN_GY":
                        bonus += 0.3
                    if any(a.type == "SS_SELF_FROM_GY" for a in ej.atoms):
                        bonus += 0.3
            # effect自身破坏→触发ON_DESTROYED
            for a in ei.atoms:
                if a.type == "SELF_DESTRUCT_AS_CONSEQUENCE" or a.self_destruct_consequence:
                    tc = ej.trigger_condition.name if ej.trigger_condition else ""
                    if tc in ("ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_SENT_TO_GY"):
                        bonus += 0.35
    return min(bonus, 1.5)


# ===== §3.4: cost_reuse_bonus（cost复用效率） =====

def _cost_reuse_bonus(card: Card) -> float:
    """同一笔cost服务多个效果→每额外服务+0.3"""
    bonus = 0.0
    cost_types = {}
    for eff in card.effects:
        for cost in eff.costs:
            cost_types[cost.type] = cost_types.get(cost.type, 0) + 1
    for ct, count in cost_types.items():
        if count >= 2:
            bonus += 0.3 * (count - 1)  # 第二个起每个额外+0.3
    return min(bonus, 1.0)


# ===== P52-ARCH-4: cost_as_effect自动检测 =====

# cost事件→常见触发条件映射（用于ICP阶段的保守估算）
_COST_EVENT_TO_COMMON_TRIGGERS: Dict[str, List[str]] = {
    "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN", "ON_DESTROYED"],
    "DESTROY": ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_DESTROYED_BY_OWN"],
    "TRIBUTE": ["ON_TRIBUTED"],
    "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_GY", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_DECK"],
    "DISCARD": ["ON_DISCARD"],
    "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
    "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
    "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
}


def _detect_cost_as_effect(card: Card, deck: Optional[List[Card]] = None):
    """P52-ARCH-4: "成本即价值"型卡片检测
    检测规则：effect产出价值<0.5 且 cost动作可通过TI桥接触发≥1个D中卡
    
    标记后：(1)cost_atom的synergy_rebate=0.8~1.0(cost=主要战略产出)
            (2)TI匹配时cost权重≥effect权重
            (3)角色分类从默认R0(Generic)变更为R21(SacrificeOutlet)
    
    若deck参数提供，使用精确的D中卡匹配；否则使用保守估算（基于常见触发条件频率）
    """
    # 计算effect产出价值（不含cost）
    effect_value = 0.0
    for eff in card.effects:
        for atom in eff.atoms:
            effect_value += abs(atom.base_value) if atom.base_value != 0.0 else 0.5
    
    if effect_value >= 0.5:
        return
    
    # 收集cost产生的TI事件及其期望触发的触发条件
    cost_trigger_conditions: Set[str] = set()
    cost_event_types: Set[str] = set()
    for eff in card.effects:
        for cost in eff.costs:
            for event in cost.triggers_ti_events:
                cost_event_types.add(event.event_type)
                # 从映射表中获取常见触发条件
                for tc in _COST_EVENT_TO_COMMON_TRIGGERS.get(event.event_type, []):
                    cost_trigger_conditions.add(tc)
    
    detected = False
    if deck is not None:
        # 精确检测：统计D中有多少卡可被cost的TI事件触发
        triggered_cards: Set[int] = set()
        for other in deck:
            if other.name == card.name:
                continue
            for o_eff in other.effects:
                tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, "name") else ""
                if tc_name in cost_trigger_conditions:
                    # 额外检查scope匹配（cost_event的target_scope）
                    scope_matched = True
                    for eff in card.effects:
                        for cost in eff.costs:
                            for event in cost.triggers_ti_events:
                                if event.target_scope:
                                    # 检查被cost的卡是否符合other的scope
                                    for sc in event.target_scope:
                                        if sc.scope_type == "CARD_TYPE":
                                            if sc.value in ("MONSTER",) and other.card_type.name != "MONSTER":
                                                scope_matched = False
                                            if sc.value in ("CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP"):
                                                if other.card_type.name not in ("SPELL", "TRAP"):
                                                    scope_matched = False
                                        if sc.scope_type == "ARCHETYPE" and sc.value:
                                            if sc.value not in other.archetypes:
                                                scope_matched = False
                    if scope_matched:
                        triggered_cards.add(other.id)
        
        if len(triggered_cards) >= 1:
            detected = True
    else:
        # 保守估算（无deck时）：检查是否有≥2种不同cost事件类型
        # 使用cost_event_types（distinct event types）而非cost_trigger_conditions，
        # 因为单一cost类型可在_COST_EVENT_TO_COMMON_TRIGGERS中映射到≥3种触发条件，
        # 导致False Positive。≥2种不同事件类型意味着card确实有复合cost战略。
        if len(cost_event_types) >= 2:
            detected = True
    
    if detected:
        for eff in card.effects:
            for cost in eff.costs:
                cost.cost_as_effect_flag = True
        # 设置Card级别标记（应用层变更由apply_cost_as_effect_modifications处理）
        card.cost_as_effect_flag = True


def apply_cost_as_effect_modifications(card: Card, deck: Optional[List[Card]] = None):
    """P52-ARCH-4: 当C被标记为cost_as_effect_type时，对评分管线的多处修改。

    应在_detect_cost_as_effect之后调用。

    === 变更1：cost synergy_rebate提升至0.8~1.0 ===
        理由：cost=主要价值产出→"成本"的经济意义反转，
        cost实际是"投资"而非"损失"
    === 变更2：TI匹配时cost权重 ≥ effect权重 ===
        TI_score = effect_TI × 0.3 + cost_TI × 0.7（反转权重）
    === 变更3：角色分类优先→R21 SacrificeOutlet ===
        自动跳过R1~R20角色匹配，直接分配到R21
    === 变更4：EFF中的conditional_cost_penalty降低 ===
        理由：cost即是目的→条件性惩罚中的"无法支付=价值损失"逻辑
        变为"支付成本=兑现价值"→条件可实现性已反映在cost_TI中
    """
    if not card.cost_as_effect_flag:
        return

    # 变更1：cost synergy_rebate提升至0.8~1.0
    for eff in card.effects:
        for cost in eff.costs:
            if cost.synergy_rebate:
                cost.synergy_rebate = max(0.80, cost.synergy_rebate)

    # 变更2：TI匹配时cost权重 ≥ effect权重
    card.cost_ti_weight = 0.70
    card.effect_ti_weight = 0.30

    # 变更3：角色分类优先→R21 SacrificeOutlet
    card.primary_role = RoleType.R21_SACRIFICE_OUTLET

    # 变更4：EFF中的conditional_cost_penalty降低
    card.eff_conditional_cost_discount = 0.50


# ===== P56-FIX-4: scope_driven_named_card_requirement =====

def scope_driven_named_card_requirement(card: Card, deck: List[Card]) -> dict:
    """P56-FIX-4: 因效果scope指名特定卡名产生的隐式卡组建设成本
    
    区别于SUMMON_RULE中的显式named_card_must_include（硬出场条件），
    此类型覆盖因效果文本中用「卡名」指代了特定卡而在客观上向卡组施加的隐含投入要求。
    
    特征：(a) 效果本身是optional（不是SUMMON_RULE硬约束）
          (b) 效果文本中用「卡名」精确指代特定卡
          (c) 若这些指名卡片不在D中，该卡价值急剧下降
    
    返回: {'penalty': float, 'named_cards_missing': List[str], 'slot_cost': float}
    """
    named_card_reqs: Dict[str, float] = {}  # 卡名→依赖度
    
    # 扫描所有效果的scope中的EXACT_NAME引用
    for effect in card.effects:
        # effect scope中的指名卡
        for atom in effect.atoms:
            for scopes in atom.scopes_groups:
                for scope in scopes:
                    if scope.scope_type == "EXACT_NAME":
                        val = atom.base_value if atom.base_value != 0.0 else 0.5
                        named_card_reqs[scope.value] = named_card_reqs.get(scope.value, 0.0) + val
        # cost scope中的指名卡
        for cost in effect.costs:
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_card_reqs[cost.scope.value] = named_card_reqs.get(cost.scope.value, 0.0) + 1.0
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_card_reqs[sc.value] = named_card_reqs.get(sc.value, 0.0) + 1.0
    
    # SUMMON_RULE中的指名卡从named_references提取（已在card.named_references中）
    for ref_name in card.named_references:
        named_card_reqs[ref_name] = named_card_reqs.get(ref_name, 0.0) + 1.5
    
    if not named_card_reqs:
        return {'penalty': 0.0, 'named_cards_missing': [], 'slot_cost': 0.0}
    
    # 检查D中是否投入了这些指名卡
    penalty = 0.0
    slot_cost = 0.0
    missing = []
    
    for card_name, dependency in named_card_reqs.items():
        count_in_D = sum(1 for c in deck if c.name == card_name)
        if count_in_D == 0:
            # 完全不投入→效果贡献几乎归零
            # penalty = ICP × (1 - deckbuilding_availability) ≈ ICP × 1.0
            penalty += dependency * 0.8  # 效果贡献归零的加权惩罚
            missing.append(card_name)
        elif count_in_D < 3:
            # 投入但不全→部分折扣
            shortfall = (3 - count_in_D) / 3
            penalty += dependency * shortfall * 0.3
    
    # 卡位机会成本（P50-ARCH-2的slot_opportunity_cost概念）
    slot_cost = sum(0.5 for _ in named_card_reqs)  # 每个指名卡占用0.5卡位成本
    
    return {
        'penalty': min(penalty, 5.0),
        'named_cards_missing': missing,
        'slot_cost': min(slot_cost, 3.0),
    }


# ===== P56-FIX-5: named_card_cost_dependency =====

def named_card_cost_dependency(card: Card, deck: List[Card]) -> Dict[str, float]:
    """P56-FIX-5: cost availability对指名卡依赖的联动折扣
    
    当cost的scope约束为EXACT_NAME类型时，cost的availability因子必须同时反映：
    (a) 该指名卡是否在D中（deckbuilding层）
    (b) 该指名卡是否在所需位置（gameplay层）
    (c) 该指名卡在该位置上的数量（若仅1张且已被消耗→cost不可用）
    
    公式：P(cost_available) = P(card_in_D) × P(card_in_location | card_in_D) × P(card_not_yet_consumed | card_in_D)
    
    返回: Dict[cost_type_or_name -> P(cost_available)]
    """
    from probability_tables import NAMED_CARD_LOCATION_PROB
    
    result: Dict[str, float] = {}
    
    for effect in card.effects:
        for cost in effect.costs:
            # 收集此cost涉及的所有指名卡
            named_cards: Set[str] = set()
            target_location: str = "DECK"  # 默认所需位置
            
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards.add(sc.value)
                if sc.scope_type == "LOCATION":
                    target_location = sc.value
            
            # 推断cost所需位置
            if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                target_location = "DECK"
            elif cost.type in ("COST_BANISH", "COST_BANISH_SELF_FROM_GY"):
                target_location = "GY"
            elif cost.type in ("COST_BANISH_SELF", "COST_BANISH_SELF_FROM_FIELD"):
                target_location = "FIELD"
            elif cost.type == "COST_BANISH_FROM_HAND":
                target_location = "HAND"
            elif cost.type == "COST_DISCARD":
                target_location = "HAND"
            elif cost.type in ("COST_BANISH_SELF", "COST_TRIBUTE_SELF"):
                target_location = "FIELD"
            
            if not named_cards:
                # 非指名cost→使用通用availability（已在populate中设置）
                result[cost.type] = cost.deckbuilding_availability * cost.gameplay_availability
                continue
            
            # 对每个指名卡计算三级概率
            for card_name in named_cards:
                # (a) P(card_in_D): 该指名片是否在D中
                count_in_D = sum(1 for c in deck if c.name == card_name)
                deck_counts = {0: 0.0, 1: 0.33, 2: 0.67, 3: 1.0}
                P_in_D = deck_counts.get(min(count_in_D, 3), 1.0)
                
                # (b) P(card_in_location | card_in_D): 该指名卡在该位置上的概率
                P_in_location = NAMED_CARD_LOCATION_PROB.get(target_location, 0.60)
                
                # (c) P(card_not_yet_consumed | card_in_D): 该卡尚未被消耗
                # 若仅1张且消耗型cost→不可用；2~3张→部分可用
                if cost.type in ("COST_BANISH", "COST_DESTROY_OWN", "COST_TRIBUTE",
                                 "COST_BANISH_FROM_DECK_NAMED", "COST_SEND_TO_GY"):
                    # 消耗型cost：复数copy增加可用概率
                    P_not_consumed = min(count_in_D / 3.0, 1.0) if count_in_D > 0 else 0.0
                else:
                    P_not_consumed = 0.80  # 非消耗型cost默认高可用
                
                # 合成：P(cost_available)
                P_cost_available = P_in_D * P_in_location * P_not_consumed
                key = f"{cost.type}:{card_name}"
                result[key] = min(P_cost_available, 1.0)
    
    return result


# ===== P56-FIX-1: deckbuilding_availability recompute from D =====

def recompute_deckbuilding_availability_from_deck(card: Card, deck: List[Card]):
    """P56-FIX-1/P56-FIX-5: 当D数据可得时，重新计算CostAtom的deckbuilding_availability
    
    对于scope为EXACT_NAME的cost，基于D中实际卡数设置精确值：
      0张 → 0.0（cost完全不可用）
      1张 → 0.33
      2张 → 0.67
      3张 → 1.0
    
    对于非指名cost，保持parse-time默认值（保守估计0.67）
    """
    deck_counts_map = {0: 0.0, 1: 0.33, 2: 0.67, 3: 1.0}
    
    all_effects = list(card.effects) + list(card.pendulum_effects)
    for effect in all_effects:
        for cost in effect.costs:
            # 收集指名卡
            named_cards: Set[str] = set()
            if cost.scope and cost.scope.scope_type == "EXACT_NAME":
                named_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == "EXACT_NAME":
                    named_cards.add(sc.value)
            
            if named_cards:
                # 取所有指名卡中count的最小值（最保守估计——"最缺的那个card"决定可得性）
                min_count = 3
                for card_name in named_cards:
                    count_in_D = sum(1 for c in deck if c.name == card_name)
                    min_count = min(min_count, count_in_D)
                cost.deckbuilding_availability = deck_counts_map.get(min(min_count, 3), 0.0)
            # 非指名cost保持parse-time默认值不变


# ===== P56-FIX-5 helper: 更新CostAtom的gameplay_availability =====

def recompute_gameplay_availability_for_named_costs(card: Card):
    """P56-FIX-5: 对于指名卡cost，精细计算gameplay_availability
    
    基于cost类型和所需位置推断gameplay层动态可得性。
    
    通用cost（如"丢弃1张手卡"≈0.90）远高于指名卡特定位置cost（如"除外墓地的「融合」"≈0.44）
    """
    from probability_tables import NAMED_CARD_LOCATION_PROB
    
    all_effects = list(card.effects) + list(card.pendulum_effects)
    for effect in all_effects:
        for cost in effect.costs:
            # 检测是否有EXACT_NAME scope
            has_named = bool(cost.scope and cost.scope.scope_type == "EXACT_NAME")
            if not has_named:
                has_named = any(sc.scope_type == "EXACT_NAME" for sc in cost.scope_constraints)
            
            if has_named:
                # 推断所需位置
                target_location = "GY"  # 默认墓地（最常见的指名cost位置）
                if cost.type in ("COST_BANISH_FROM_DECK_NAMED",):
                    target_location = "DECK"
                elif cost.type in ("COST_BANISH_SELF", "COST_TRIBUTE_SELF", "COST_BANISH_SELF_FROM_FIELD"):
                    target_location = "FIELD"
                elif cost.type == "COST_DISCARD":
                    target_location = "HAND"
                elif cost.type == "COST_BANISH_FROM_HAND":
                    target_location = "HAND"
                
                # P(card_in_location | card_in_D) × P(card_not_yet_consumed)
                P_in_location = NAMED_CARD_LOCATION_PROB.get(target_location, 0.55)
                P_not_consumed = 0.80  # 默认80%未被消耗
                cost.gameplay_availability = min(P_in_location * P_not_consumed, 0.95)


# ===== 补充6: 自肃扣分独立函数 =====

def calculate_self_lock_penalty(effect: Effect) -> float:
    """补充6: 计算单个效果的自肃扣分

    spec §4.3: lock_penalty = SELF_LOCK_PENALTIES[lock.lock_type] × DURATION_PENALTY_MODIFIERS[lock.duration]
    """
    from probability_tables import SELF_LOCK_PENALTIES, DURATION_PENALTY_MODIFIERS
    penalty = 0.0
    for lock in effect.self_lock:
        base = SELF_LOCK_PENALTIES.get(lock.lock_type, -0.5)
        duration_mod = DURATION_PENALTY_MODIFIERS.get(lock.duration, 1.0)
        penalty += base * duration_mod
    return penalty
