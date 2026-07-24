"""
scoring/acc.py — D₂ 可出性 (Accessibility)
衡量卡片在己方卡组中被成功打出/召唤/发动的容易程度。

P39-7: ACC = 0.30 × ISD + 0.30 × SEARCH_ACC + 0.20 × COND + 0.20 × DDA
"""

import re
from typing import Dict, List, Optional, Set, Tuple

from model.card import Card, CardType, MonsterType, SpellType, TrapType, TriggerCondition, SummonOrigin, TriggerSubject, AmplificationConditionType, StapleCard, Lock
from utils import clamp
from scoring.isd_extensions import (
    ritual_isd_adjustment, ritual_source_restriction_multiplier, token_closed_loop_bonus,
    gemini_dual_state_isd, union_equip_state_vul, trap_monster_dual_type_icp,
    toon_isd_adjustment, toon_isd_multiplier, xyz_change_path_bonus, counter_atk_estimate,
    xyz_change_path_isd, grave_vulnerability_bonus,
    demand_driven_accessibility_bonus, find_synchro_combinations,
    summon_rule_cost_feasibility, summon_rule_cost_ease,
    tribute_accessibility, tribute_accessibility_by_atk_def,
    banished_multi_step_isd, calculate_conditional_ISD,
    event_driven_isd,
    named_card_requirement_isd_penalty,
    two_stage_gy_banish_isd,
    apply_use_restriction_with_xyz_change_exemption,
    # §4.1.2 新增：召唤方式可用性、素材可达性、综合素材可用性
    calculate_summon_method_availability,
    calculate_material_reachability,
    calculate_material_reachability_normalized,
    calculate_material_availability,
    # §4.2 EDA: 额外卡组怪兽检索/召唤可达性
    calculate_extra_deck_accessibility,
)
from probability_tables import PENDULUM_PLACEMENT_ISD, ZONE_OCCUPANCY_PROBS


def _calculate_dda(card: Card, deck: List[Card]) -> float:
    """DDA（需求驱动可达性）——P39-7新增维度。
    衡量D中其他卡对C的需求程度（作为素材、cost、效果目标等）。
    返回0~10标尺值。
    """
    # 使用现成的demand_driven_accessibility_bonus作为DDA基值
    # 该函数已覆盖素材需求、原子作用域需求、cost需求三类
    from scoring.isd_extensions import demand_driven_accessibility_bonus
    return demand_driven_accessibility_bonus(card, deck)


def calculate_acc(card: Card, deck: List[Card]) -> float:
    """计算D₂ ACC (0~10)
    spec: ACC = 0.35×ISD + 0.35×SEARCH_ACC + 0.30×COND
    """
    isd = _calculate_isd(card, deck)
    search_acc = _calculate_searchability(card, deck)
    cond = _calculate_conditions(card, deck)
    
    acc = 0.35 * isd + 0.35 * search_acc + 0.30 * cond
    return round(clamp(acc, 0, 10), 1)


def _apply_dynamic_specificity(spec: float, mat, card: Card, deck: List[Card]) -> float:
    """P56-FIX-6: 基于D中符合条件的怪兽密度对specificity做动态修正（spec §4.1.2）。
    当D可用时，对非精确卡名的素材约束做密度修正。

    公式：
    - 种族/属性/等级/ATK范围：dynamic_spec = static_spec × (1 + 0.5 × min(density, 1.0))，上限×1.5
    - 字段约束：dynamic_spec = static_spec × (1 + 0.4 × min(arch_density, 1.0))，上限×1.4
    """
    if not deck or mat is None or mat.named_material or mat.named_materials:
        return spec  # 无名精确卡名约束→不调整

    total_monsters = sum(1 for c in deck if c.card_type == CardType.MONSTER)
    if total_monsters == 0:
        return spec

    # 字段约束：按字段密度调整
    if mat.archetype_restriction:
        arch_count = sum(1 for c in deck
                         if c.card_type == CardType.MONSTER
                         and mat.archetype_restriction in c.archetypes)
        arch_density = arch_count / total_monsters
        spec *= (1.0 + 0.4 * min(arch_density, 1.0))
        spec = min(spec, 0.30 * 1.4)  # 字段静态下限0.30 → 上限×1.4=0.42
        return spec

    # 种族约束：按种族密度调整
    if mat.race_restriction:
        race_count = sum(1 for c in deck
                         if c.card_type == CardType.MONSTER
                         and c.race == mat.race_restriction)
        density = race_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.55 * 1.5)  # 种族静态下限0.55 → 上限×1.5=0.825
        return spec

    # 属性约束：按属性密度调整
    if mat.attribute_restriction:
        attr_count = sum(1 for c in deck
                         if c.card_type == CardType.MONSTER
                         and c.attribute == mat.attribute_restriction)
        density = attr_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.80 * 1.5)  # 属性静态下限0.80 → 上限×1.5=1.20
        return spec

    # 等级/ATK/DEF范围约束（按对应范围密度调整）
    # 等级约束
    if mat.level_min is not None or mat.level_max is not None:
        level_count = sum(1 for c in deck
                          if c.card_type == CardType.MONSTER
                          and c.level is not None
                          and (mat.level_min is None or c.level >= mat.level_min)
                          and (mat.level_max is None or c.level <= mat.level_max))
        density = level_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.85 * 1.5)
        return spec

    # ATK下限
    if mat.atk_min is not None:
        atk_count = sum(1 for c in deck
                        if c.card_type == CardType.MONSTER
                        and c.atk is not None
                        and c.atk >= mat.atk_min)
        density = atk_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.80 * 1.5)
        return spec

    # ATK上限
    if mat.atk_max is not None:
        atk_count = sum(1 for c in deck
                        if c.card_type == CardType.MONSTER
                        and c.atk is not None
                        and c.atk <= mat.atk_max)
        density = atk_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.90 * 1.5)
        return spec

    # DEF范围
    if mat.def_min is not None or mat.def_max is not None:
        def_count = sum(1 for c in deck
                        if c.card_type == CardType.MONSTER
                        and c.defense is not None
                        and (mat.def_min is None or c.defense >= mat.def_min)
                        and (mat.def_max is None or c.defense <= mat.def_max))
        density = def_count / total_monsters
        spec *= (1.0 + 0.5 * min(density, 1.0))
        spec = min(spec, 0.85 * 1.5)
        return spec

    return spec


def _detect_implicit_zone_condition(card: Card) -> Tuple[Optional[str], bool]:
    """
    §4.1.3.1: 检测隐式发动条件（P20修复·§4.1.3.1·spec lines 9002-9007）
    检查魔法/陷阱卡的效果文本，推断是否隐含区域条件：
    - 若效果的前段操作指定了特定区域（如"灵摆区域"、"主要怪兽区域"等）
    - 且操作是破坏/去除/弹回
    - 且无显式"才能发动"条件
    → 推断隐式条件："该区域至少需要1张卡"

    返回值: (zone_name, has_all)
        zone_name: ZONE_OCCUPANCY_PROBS中的区域键名，None表示无隐式条件
        has_all: 是否含"全部"关键词（加强隐式条件）
    """
    et = card.effect_text or ''
    # 如果已有显式条件（ON_ACTIVATION_CONDITIONAL），无需重复检测
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.ON_ACTIVATION_CONDITIONAL:
            return (None, False)
    # 检测模式：区域 + 破坏/去除/弹回
    # ordered: 更具体的模式优先（如"双方场上"在"场上"之前）
    zone_patterns: List[Tuple[str, str]] = [
        (r'灵摆区域', 'PENDULUM_ZONE'),
        (r'魔法与陷阱区域', 'SPELL_TRAP_ZONE'),
        (r'魔法陷阱区域', 'SPELL_TRAP_ZONE'),
        (r'主要怪兽区域', 'FIELD_MONSTER'),
        (r'怪兽区域', 'FIELD_MONSTER'),
        (r'双方场上', 'BOTH_FIELD_MONSTER'),
        (r'场上(?!的这张卡)', 'FIELD'),
    ]
    operation_patterns = [
        r'破坏',
        r'除外',
        r'弹回',
        r'回到手卡',
        r'回到卡组',
        r'送去墓地',
    ]
    for zone_re, zone_name in zone_patterns:
        if not re.search(zone_re, et):
            continue
        for op in operation_patterns:
            if re.search(op, et):
                # 检查是否已有"才能发动"条件覆盖
                if re.search(r'的场合才能发动|才能发动', et):
                    return (None, False)
                has_all = bool(re.search(r'全部', et))
                return (zone_name, has_all)
    return (None, False)


def calculate_isd(card: Card, deck: List[Card]) -> float:
    """
    计算一张卡的出场难度（Inherent Summoning Difficulty）。
    返回值 0~10。得分越高 = 越容易出场。
    (spec §补充 16 新增 public API)
    """
    return _calculate_isd(card, deck)


def has_self_ss(card: Card) -> bool:
    """
    检查卡是否有自身特殊召唤能力。
    返回值 True/False。
    (spec §补充 16 has_self_ss)
    """
    for eff in card.effects:
        for a in eff.atoms:
            if a.type in (
                "SS_SELF_FROM_HAND",
                "SS_SELF_FROM_GY",
                "SS_SELF_FROM_BANISH",
                "SS_SELF_FROM_HAND_GY",
                "SS_SELF_FROM_PENDULUM_ZONE",
            ):
                return True
    return False


def _has_atom_with_scope(effect, atom_type: str, scope_type_val: str) -> bool:
    """
    检查 effect 是否有指定 atom_type 的原子，且其 scopes_groups 中包含
    scope_type == scope_type_val 的 ScopeCondition。
    (spec §补充 16 has_atom_with_scope)
    """
    for a in effect.atoms:
        if a.type == atom_type:
            for sg in (a.scopes_groups or []):
                for s in sg:
                    if hasattr(s, 'scope_type') and s.scope_type == scope_type_val:
                        return True
                    if hasattr(s, 'value') and s.value == scope_type_val:
                        return True
    return False


def tribute_ease(card: Card, deck: List[Card]) -> float:
    """
    祭品供给便利性修正 (spec §补充 16 tribute_ease)。
    检查 D 中是否有能提供额外祭品/代用祭品的卡。
    返回值 clamp 到 [-1.0, 2.0]。
    """
    bonus = 0.0
    for other in deck:
        if other.name == card.name:
            continue
        for effect in other.effects:
            # Token生成（提供祭品）
            if _has_atom_with_scope(effect, "SS_TOKEN", "SELF_ONLY"):
                bonus += 0.5
            # 双重祭品（USE_FACILITATION + TRIBUTE_SUBSTITUTE_DOUBLE）
            if effect.trigger_condition == TriggerCondition.USE_FACILITATION:
                if any(cost.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for cost in effect.costs):
                    bonus += 0.8
    return clamp(bonus, -1.0, 2.0)


def _calculate_isd(card: Card, deck: List[Card]) -> float:
    """出场难度 (Inherent Summoning Difficulty)，得分越高越容易出场"""
    base = 10.0
    
    if card.card_type != CardType.MONSTER:
        # §4.1.3 魔法·陷阱卡ISD
        if card.card_type == CardType.TRAP:
            base = 7.0  # §4.1.4: 陷阱卡基础ISD=7.0（需要盖放一回合才能发动）
            # §4.1.4 情境触发式陷阱的ISD微分调整
            trap_adj = 0.0
            for eff in card.effects:
                tc = eff.trigger_condition
                # 泛用反击/无效类 → +1.5（可在对方大部分操作时发动）
                # 简化检测：卡有NEGATE原子且为非条件性
                has_broad_negate = any(
                    a.type in ('NEGATE_SUMMON', 'NEGATE_EFFECT_AND_DESTROY', 'NEGATE_EFFECT_ONLY', 'NEGATE_ACTIVATION')
                    for a in eff.atoms
                )
                if has_broad_negate:
                    trap_adj += 1.5
                # ON_ANY → +1.0
                if tc == TriggerCondition.ON_ANY:
                    trap_adj += 1.0
                # 战斗阶段触发 → -0.5
                if tc in (TriggerCondition.ON_ATTACK_DECLARED,
                          TriggerCondition.ON_BATTLE_DAMAGE,
                          TriggerCondition.ON_BATTLE_DESTROYED_OPPONENT_MONSTER):
                    trap_adj -= 0.5
                # 伤害步骤触发 → -1.0
                if tc in (TriggerCondition.ON_DAMAGE_STEP,
                          TriggerCondition.ON_DAMAGE_STEP_START,
                          TriggerCondition.ON_DAMAGE_STEP_CALC,
                          TriggerCondition.ON_DAMAGE_STEP_AFTER,
                          TriggerCondition.ON_DAMAGE_STEP_END):
                    trap_adj -= 1.0
                # 复合触发 → -1.5
                if tc == TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER:
                    trap_adj -= 1.5
                # 含额外场上条件 → -1.0
                if tc in (TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_GY,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH,
                          TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE,
                          TriggerCondition.ON_ACTIVATION_CONDITIONAL):
                    trap_adj -= 1.0
                # TriggerConstraint → 每个 -0.3（特殊类型有专用折扣）
                if eff.trigger_constraint is not None:
                    ct = eff.trigger_constraint.constraint_type
                    if ct == 'OPPONENT_TURN':
                        trap_adj -= 0.5  # 仅对方回合
                    elif ct == 'OWN_TURN':
                        trap_adj -= 0.3  # 仅自己回合
                    else:
                        trap_adj -= 0.3  # 每个其他TriggerConstraint -0.3
                # 可以从手卡发动 → ISD = 10.0（覆盖所有调整）
                if getattr(eff, 'isd_modifier', '') == "can_activate_from_hand":
                    base = 10.0
                    trap_adj = 0.0
            # 原有修正（叠加在上述情境修正之上）
            # 自肃惩罚（排除OPPONENT_ONLY正面封锁）
            has_self_lock = any(lock for eff in card.effects for lock in eff.self_lock if lock.scope != 'OPPONENT_ONLY')
            if has_self_lock:
                trap_adj -= 1.0
            # 反击陷阱 → +1.0（Spell Speed 3）
            if card.trap_type == TrapType.COUNTER:
                trap_adj += 1.0
            # 永续陷阱 → +0.5（留在场上持续影响）
            if card.trap_type == TrapType.CONTINUOUS:
                trap_adj += 0.5
            # 应用调整
            if base != 10.0:  # 手坑路径已设为10.0，不应用其他调整
                base = clamp(base + trap_adj, 3.0, 10.0)
        else:
            # §4.1.3: 魔法卡类型ISD差异化
            st = getattr(card, 'spell_type', None)
            if st == SpellType.RITUAL:
                # 仪式魔法：ISD = 6.0 + 检索卡修正
                base = 6.0
                # 若 D 中有能检索仪式魔法/仪式怪兽的卡 → +1.0 each（上限+3.0）
                ritual_search_bonus = 0.0
                for other in deck:
                    if other.name == card.name:
                        continue
                    for eff in other.effects:
                        for a in eff.atoms:
                            if a.type and 'SEARCH' in a.type:
                                for sg in (a.scopes_groups or []):
                                    for s in sg:
                                        scope_val = getattr(s, 'value', '')
                                        scope_type = getattr(s, 'scope_type', '')
                                        if scope_type == 'CARD_TYPE' and scope_val in ('RITUAL', 'RITUAL_SPELL'):
                                            ritual_search_bonus += 1.0
                                            break
                                    else:
                                        continue
                                    break
                # 也检查效果文本中的仪式检索关键词
                for other in deck:
                    if other.name == card.name:
                        continue
                    ot = other.effect_text or ''
                    if re.search(r'(?:仪式魔法|仪式怪兽).{0,10}(?:检索|加入手卡)', ot):
                        ritual_search_bonus += 1.0
                base += min(ritual_search_bonus, 3.0)
            elif st == SpellType.FIELD:
                base = 9.5  # 场地魔法：可直接发动，但会被对方场地顶掉
            elif st == SpellType.QUICKPLAY:
                base = 9.0  # 速攻魔法：通常只能在自己回合发动
            else:
                base = 10.0  # 通常·永续·装备等魔法卡：直接发动，无特殊要求
        # §4.1.3.1: 隐式发动条件修正
        # ISD_adjusted = base_ISD × (1 - 0.2 × (1 - P(区域有卡))) (spec line 9007)
        zone_info = _detect_implicit_zone_condition(card)
        if zone_info[0] is not None:
            zone_name, has_all = zone_info
            P = ZONE_OCCUPANCY_PROBS.get(zone_name, 0.5)
            isd_mult = 1.0 - 0.2 * (1.0 - P)  # = 0.8 + 0.2×P
            if has_all:
                isd_mult *= 0.85  # "全部"额外折扣
            base *= isd_mult
        # §4.1.3.2: 对手卡组类型依赖的专项评分（relevance_scope_discount）
        # spec line 9012-9028: 检测效果是否仅对特定卡组类型有效
        if zone_info[0] is not None:
            zone_name, _ = zone_info
            if zone_name == 'PENDULUM_ZONE':
                # 灵摆区操作 = 仅在灵摆卡组对局中有价值
                pendulum_count = sum(
                    1 for c in deck
                    if c.card_type == CardType.MONSTER
                    and getattr(c, 'pendulum_scale', None) is not None
                )
                monster_count = sum(1 for c in deck if c.card_type == CardType.MONSTER)
                pendulum_ratio = pendulum_count / max(monster_count, 1)
                pendulum_relevance = pendulum_ratio * 0.6 + 0.0
                relevance_scope_discount = min(1.0, 0.5 + pendulum_relevance)
                base *= relevance_scope_discount
                base = max(base, 1.0)
        return clamp(base, 1, 10)
    
    if card.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO,
                               MonsterType.XYZ, MonsterType.LINK):
        # 额外卡组怪兽 — 基于§4.1.2/§4.1.2.2 material_availability 综合公式
        # ISD_ED = 3.0 + 7.0 × material_availability
        # 其中 material_availability 由 specificity、summon_method_availability、material_reachability 三者加权
        mat = card.material_requirement
        if mat is not None:
            # P28扩展·§4.1.2: fusion使用素材段independent specificity
            if card.monster_type == MonsterType.FUSION and mat.material_specificities:
                n_seg = len(mat.material_specificities)
                spec = min(mat.material_specificities) * (0.95 ** (n_seg - 1))
                spec = _apply_dynamic_specificity(spec, mat, card, deck)
            else:
                spec = mat.material_specificity
                spec = _apply_dynamic_specificity(spec, mat, card, deck)
            # §4.1.2: 使用综合 material_availability 公式替换老旧的纯 specificity 映射
            sma = calculate_summon_method_availability(card, deck)
            ma = calculate_material_availability(card, deck, specificity=spec, summon_method_avail=sma)
            base = 3.0 + 7.0 * ma  # 映射到[3.0, 10.0]
        else:
            # 回退：从效果文本中粗略提取素材约束（原有逻辑）
            base = 5.0
            if card.monster_type == MonsterType.FUSION:
                et = card.effect_text
                exact_names = len(re.findall(r'\u300c([^\u300d]+)\u300d', et.split('\u3000')[0] if '\u3000' in et else et[:100]))
                archetype_mats = len(re.findall(r'\u300c[^\u300d]+\u300d怪兽', et))
                m_count = re.search(r'[×x](\d+)', et)
                mat_total = int(m_count.group(1)) if m_count else 2
                base -= exact_names * 1.0
                base -= min(archetype_mats * 0.5, 1.5)
                if mat_total >= 3:
                    base -= (mat_total - 2) * 0.8
                fusion_enablers = sum(1 for other in deck
                                     if other.name != card.name
                                     for eff in other.effects
                                     for a in eff.atoms
                                     if a.type in ("FUSION_SUMMON",) or 
                                        ('融合' in (eff.effect_text + eff.condition_text)))
                has_fusion_spell = any(
                    '融合' in (other.effect_text) or '融合' in other.name
                    for other in deck if other.name != card.name
                )
                if fusion_enablers > 0 or has_fusion_spell:
                    base += min(fusion_enablers * 0.3 + (0.5 if has_fusion_spell else 0), 1.5)
            elif card.monster_type == MonsterType.SYNCHRO:
                base -= 0.0
            elif card.monster_type == MonsterType.LINK:
                base += 0.5
        # 自我出场手段（绕过素材约束的限制）
        for eff in card.effects:
            if eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND:
                base = max(base, 10.0)
        for eff in card.effects:
            if getattr(eff, 'isd_modifier', '') == "can_activate_from_hand":
                base = max(base, 9.5)
        if card.monster_type == MonsterType.LINK and mat is None:
            base += 0.5
        # §4.2 EDA: 额外卡组怪兽检索/召唤可达性加成
        # spec line 9059-9072: EDA贡献值标准化后叠加到ISD
        # 标准化公式：EDA_normalized = min(10, EDA / (deck_size / 40) × 5)
        eda = calculate_extra_deck_accessibility(card, deck)
        if eda > 0:
            deck_size = max(len(deck), 1)
            eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
            base += eda_normalized
        return base
    
    # 主卡组怪兽
    level = card.level or 4
    
    # P53-ARCH-9: SUMMON_RULE_SELF ISD路径
    # 适用于"不能通常召唤。满足条件X才能特殊召唤"且非额外卡组怪兽
    # 使用SummonOrigin.SPECIAL_SUMMONED_BY_OWN_RULE标记
    is_summon_rule_self = any(
        eff.trigger_condition == TriggerCondition.SUMMON_RULE
        for eff in card.effects
    )
    # spec: 三条伴必须同时满足
    #   (1) cannot_be_normal_summoned == True
    #   (2) monster_type 非额外卡组类型
    #   (3) 效果文本含 SUMMON_RULE
    if is_summon_rule_self and card.cannot_be_normal_summoned and card.monster_type not in (
        MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK
    ):
        # P53-ARCH-9: SUMMON_RULE自身规则特召ISD (spec §4.1.1 line 8292-8301)
        # ISD_summon_rule_self = clamp(
        #     3.0 + summon_rule_cost_feasibility × 4.0 + tribute_accessibility × 3.0,
        #     1.0, 10.0
        # )
        cost_feasibility = summon_rule_cost_feasibility(card, deck)
        # SUMMON_RULE场景使用ATK+DEF分布的tribute_accessibility
        ta = tribute_accessibility_by_atk_def(card, deck)
        base = clamp(3.0 + cost_feasibility * 4.0 + ta * 3.0, 1.0, 10.0)
        # P53-FIX-4: summon_rule_cost_ease修正
        ease = summon_rule_cost_ease(card, deck)
        effective_feasibility = cost_feasibility * (1.0 + ease * 0.3)
        base = clamp(3.0 + effective_feasibility * 4.0 + ta * 3.0, 1.0, 10.0)
        # P50-FIX-10: named_card_requirement_ISD_penalty——SUMMON_RULE中指定卡名费用（加性惩罚）
        # spec §4.1.1: 若出场条件涉及从卡组除外/送墓/解放特定卡名且D中缺乏目标卡，ISD额外折扣
        base += named_card_requirement_isd_penalty(card, deck)
        base = max(base, 1.0)  # 保底不归零（但惩罚可使ISD降到1.0）
        return base
    
    # P38·G5再分析: Lv1专属路径已由SEARCH_ACC通用范围匹配覆盖，ISD中无需Lv1分支
    # Lv2保留0.5用于补偿低等级默认检索覆盖较少的场景
    if level == 2:
        level_isd_bonus = 0.5
    else:
        level_isd_bonus = 0.0
    
    # spec §4.1.1: 特殊召唤怪兽基础ISD=3.0，会被后续SS_SELF路径(max 8.5~10.0)覆盖
    if card.cannot_be_normal_summoned:
        base = 3.0
    else:
        if level <= 4:
            base = 9.5
        elif level <= 6:
            base = 7.0
        else:
            base = 5.0
    
    # P43-GAP-2: Spirit怪兽 ISD ×0.80 修正（spec §4.1.1）
    # Spirit怪兽每次出场仅持续1回合（结束阶段回手），下回合需重新消耗通召权
    # 在ISD中反映其"循环出场成本"（比普通怪兽更难维持在场）
    # 使用乘法修正而非减法，确保低ISD基数下折扣影响合理
    if card.is_spirit or card.inferred_spirit:
        base *= 0.80
    
    # P26-I3: FLIP怪兽 ISD ×0.75 修正
    # FLIP怪兽需要出场后存在至少1回合才能被翻开（除非被对手攻击翻开或效果翻开）
    # 效果价值释放需对方配合→ISD打75折
    if card.is_flip:
        base *= 0.75
    
    # P23-G8: TUNER标签ISD加成（spec §4.1.1）
    # 若C是调整且D中有≥3张同调怪兽 → ISD额外+0.5
    # 调整在同调卡组中是必需品，被主动检索和调度的目标，天然更易出场
    if card.is_tuner:
        synchro_count = sum(1 for m in deck if m.monster_type == MonsterType.SYNCHRO)
        if synchro_count >= 3:
            base += 0.5
    
    # 保存tribute路径ISD（不含SS_SELF覆盖）用于P36自毁折扣
    # spec §4.1.1 P36: 自毁折扣仅作用于通常召唤路径，SS_SELF路径不受影响
    _isd_tribute_base = base

    # §2.4.1.7: IGNITION_FROM_HAND ISD基值=10.0（不占通召权）
    # 放置在Spirit/FLIP折扣之后，以自跳路径覆盖上述折扣：
    # ISD = max(discounted_tribute_path × 折扣, ss_self_isd)
    has_ignition_from_hand = any(
        eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
        for eff in card.effects
    )
    if has_ignition_from_hand:
        base = max(base, 10.0)

    # §4.1.1 (spec §4.1.1 line 8266-8276): SS_SELF_FROM_HAND 来自手卡=最高可出性
    # 任何效果包含 SS_SELF_FROM_HAND 原子且 source_locations 含 HAND
    # → 该卡不需要通召即可从手卡特殊召唤自身上场，ISD=10.0
    has_ss_self_from_hand = any(
        a.type == "SS_SELF_FROM_HAND" and "HAND" in a.source_locations
        for eff in card.effects for a in eff.atoms
    )
    if has_ss_self_from_hand:
        base = max(base, 10.0)

    # 自跳手段覆盖（其他来源的SS_SELF）
    has_self_ss = any(
        a.type in ("SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH")
        for eff in card.effects for a in eff.atoms
    )
    if has_self_ss:
        base = max(base, 8.5)
    # §2.4.1.7: IGNITION边界——cost从手卡发动（ISD≥9.5）
    has_hand_modifier = any(
        getattr(eff, 'isd_modifier', '') == "can_activate_from_hand"
        for eff in card.effects
    )
    if has_hand_modifier:
        base = max(base, 9.5)
    
    # P39-4: tribute_ease公式（替换旧版简化tribute_support修正）
    # spec §4.1.1 P39-4修复
    import re as _re_acc
    _tribute_ease_val = 0.0  # 保存供P36自毁折扣重建tribute路径用
    if level and level >= 5 and not card.cannot_be_normal_summoned:
        # 仅对可通常召唤（上级召唤）的怪兽应用tribute_ease修正
        # 计算tribute_ease
        extra_normal_count = 0
        tribute_substitute_count = 0
        token_quantities: List[int] = []
        for other in deck:
            if other.name == card.name:
                continue
            effect_text = (getattr(other, 'desc', '') or other.effect_text or '')
            if _re_acc.search(r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(?:手续|条件)不需要)', effect_text):
                extra_normal_count += 1
            if _re_acc.search(r'(?:可以作为\d只解放的代替|当作\d只(?:的)?解放|可以(?:把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(?:数量)?(?:解放|祭品))', effect_text):
                # P24扩展·G14: 若该卡自身可特召上场，则提供2x祭品供给
                has_self_ss_tribute = any(
                    a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY")
                    for eff in other.effects for a in eff.atoms
                )
                tribute_substitute_count += 2 if has_self_ss_tribute else 1
            # 衍生物产量估算：提取SS_TOKEN原子quantity（token_count）
            for eff in other.effects:
                for a in eff.atoms:
                    if a.type == "SS_TOKEN":
                        token_quantities.append(a.quantity)
        
        # 衍生物产量中位数作为representative
        # spec §4.1.1: 对D中每张卡提取TOKEN生成效果的token_count，使用中位数
        if token_quantities:
            sorted_tq = sorted(token_quantities)
            token_representative = sorted_tq[len(sorted_tq) // 2]
        else:
            token_representative = 0.0

        tribute_ease = min(1.0,
            0.2  # P39-4: 下限从0.5降至0.2
            + 0.3 * (extra_normal_count / 40.0)
            + 0.5 * (tribute_substitute_count / 40.0)
            + 0.7 * (token_representative / 2.0)
        )
        _tribute_ease_val = tribute_ease  # 保存供P36重建tribute路径ISD用

        # P39-4新增·隐性机会成本因子（仅适用于通常怪兽或低价值怪兽）
        if card.monster_type == MonsterType.NORMAL and level >= 5:
            monster_icps = []
            for m in deck:
                if m.card_type == CardType.MONSTER:
                    icp_val = getattr(m, 'icp_raw', None) or getattr(m, 'conditional_ICP', None) or 0.0
                    monster_icps.append(icp_val)
            if monster_icps:
                sorted_icps = sorted(monster_icps)
                median_icp = sorted_icps[len(sorted_icps) // 2] if sorted_icps else 0.0
                card_icp = getattr(card, 'icp_raw', None) or getattr(card, 'conditional_ICP', None) or 0.0
                if card_icp < median_icp:
                    icp_deficit_ratio = (median_icp - card_icp) / max(median_icp, 0.1)
                    opportunity_discount = max(0.5, 1.0 - icp_deficit_ratio * 0.5)
                    tribute_ease *= opportunity_discount
                    _tribute_ease_val = tribute_ease  # 更新折扣后的值
        
        # 应用tribute_ease到base（仅影响上级召唤路径，自跳路径由后续max覆盖）
        # 按spec: ISD = base + (10.0 - base) × tribute_ease
        # 其中base为未含tribute支援的原始值（Lv5-6=7.0, Lv7+=5.0）
        base = base + (10.0 - base) * tribute_ease
    base += level_isd_bonus
    
    # ISD扩展修正
    # P41-5/P45-GAP-RITUAL: 仪式怪兽使用独立ISD公式（spec §4.1.1）
    # ISD_ritual = clamp(3.0 + ritual_spell_accessibility×4.0 + tribute_accessibility×3.0, 1.0, 10.0)
    if card.monster_type == MonsterType.RITUAL:
        base = ritual_isd_adjustment(card, deck)
        # P45-DIV-4: 仪式素材来源受限ISD乘数（×0.85 multiplicative）
        base *= ritual_source_restriction_multiplier(card)
        # P43-GAP-2: 仪式灵魂怪兽的Spirit折扣（×0.80 multiplicative）
        # 在仪式ISD上应用，因仪式怪兽的tribute路径受Spirit回手约束影响
        if card.is_spirit or card.inferred_spirit:
            base *= 0.80
        # §4.1.1: 仪式怪兽有IGNITION_FROM_HAND/SS_SELF → 绕过仪式魔法要求，ISD取max
        if has_ignition_from_hand:
            base = max(base, 10.0)
        elif has_self_ss:
            base = max(base, 8.5)
    else:
        base += 0.0  # 非仪式怪兽无调整
    base += token_closed_loop_bonus(card, deck)
    if card.is_gemini:
        base = gemini_dual_state_isd(card, deck)  # 二重怪兽使用专用ISD
    base += union_equip_state_vul(card, deck)
    base += trap_monster_dual_type_icp(card, deck)
    # P45-GAP-TOON: Toon怪兽ISD乘数（GAP-15修复）
    base *= toon_isd_multiplier(card, deck)
    # P45-GAP-XYZCHANGE: 超量叠放替代ISD路径（GAP-12修复）
    # 先应用USE_RESTRICTION豁免
    apply_use_restriction_with_xyz_change_exemption(card, deck)
    # ISD_XYZ_CHANGE = 9.5, 用max()而非加法
    xyz_isd = xyz_change_path_isd(card, deck)
    if xyz_isd > 0:
        base = max(base, xyz_isd)
    base += grave_vulnerability_bonus(card, deck)
    # P39-7: DDA从ISD中剥离为独立维度，由ACC公式直接计算
    base += counter_atk_estimate(card, deck)
    base += find_synchro_combinations(card, deck)
    # P25-ISSUE-3: 多步出场路径ISD与祭品路径取max（spec §4.1.1）
    multi_step_isd = banished_multi_step_isd(card, deck)
    if multi_step_isd > 0:
        base = max(base, multi_step_isd)
    
    # §4.1.2: 灵摆怪兽双路径ISD
    # 作为怪兽的ISD = max(主卡组怪兽ISD, 灵摆召唤的可出性)
    # 作为灵摆卡（从手卡直接放置到灵摆区）的ISD = PENDULUM_PLACEMENT_ISD
    # ISD = max(作为怪兽的ISD, PENDULUM_PLACEMENT_ISD)
    if card.pendulum_scale is not None and card.pendulum_effects:
        from scoring.isd_extensions import calculate_pendulum_summon_availability
        psa = calculate_pendulum_summon_availability(card, deck)
        # 灵摆召唤的可出性 ∈ [0.7, 1.0]，映射到ISD标尺 [7.0, 10.0]
        pendulum_summon_isd = 7.0 + 3.0 * (psa - 0.7) / 0.3  # 线性映射
        # 作为怪兽的ISD取max(主卡组BaseISD, 灵摆召唤ISD)
        if pendulum_summon_isd > base:
            base = pendulum_summon_isd
        # 作为灵摆卡（放置到灵摆区）的ISD = 9.5
        base = max(base, PENDULUM_PLACEMENT_ISD)

    # P50-FIX-7: ISD同字段出场冲突修正（spec §4.1.1 全概率公式）
    for archetype in card.archetypes:
        if archetype in card.field_slot_limits:
            limit = card.field_slot_limits[archetype]
            same_arch_in_D = [other for other in deck if other.name != card.name and archetype in other.archetypes]
            if same_arch_in_D:
                conflict_probability = min(0.6, len(same_arch_in_D) / max(len(deck), 1) * 3)
                conflict_penalty = 1.0 - conflict_probability * 0.6
                base *= conflict_penalty
                base = max(base, 1.5)  # 保底ISD

    # P51-ARCH-4: ISD条件性成本因子（使用spec §4.1.1标准函数）
    conditional_isd = calculate_conditional_ISD(card, deck)
    if conditional_isd > 0:
        base = max(base, conditional_isd)

    # P36新增·GAP修复：出场即自毁型怪兽 ISD 折扣
    # spec §4.1.1 line 8380-8420
    # 检测：ON_SUMMON/ON_NORMAL_SUMMON触发效果且含DESTROY+OWN原子
    has_self_destruct_on_summon = False
    has_grave_trigger_for_value = False
    for eff in card.effects:
        if eff.trigger_condition in (TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON):
            for atom in eff.atoms:
                if atom.type in ("DESTROY", "DESTROY_MASS") and atom.target_owner.name == "OWN":
                    has_self_destruct_on_summon = True
                    break
            if has_self_destruct_on_summon:
                break
    if has_self_destruct_on_summon:
        # 检查是否有墓地触发效果作为价值的转化出口
        for eff in card.effects:
            if eff.trigger_condition in (
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED_BY_OWN,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
            ):
                has_grave_trigger_for_value = True
                break
        
        if has_grave_trigger_for_value:
            # 有墓地效果作为"出场价值的转化出口"→ 折扣部分减轻
            self_destruct_discount = 0.80
        else:
            # 无墓地效果 → 出场完全是一次性损失，ISD 严重折扣
            self_destruct_discount = 0.65
        
        # 按spec §4.1.1 P36公式:
        # 最终 ISD = max(tribute_isd × self_destruct_discount, ss_self_isd)
        # tribute_isd = 通常召唤路径ISD（含tribute_ease）
        # ss_self_isd = 自身特召路径ISD（不受折扣影响）
        has_ss_path = (has_ignition_from_hand or has_ss_self_from_hand
                       or has_self_ss or has_hand_modifier)
        if not has_ss_path:
            # 仅有通常召唤路径 → 直接应用折扣
            base *= self_destruct_discount
        else:
            # 存在SS_SELF路径 → 重建tribute路径ISD并应用折扣，取max
            # tribute_isd = _isd_tribute_base（保存在SS_SELF覆盖前） + tribute_ease调整
            tribute_isd = _isd_tribute_base
            if level and level >= 5 and not card.cannot_be_normal_summoned:
                tribute_isd = tribute_isd + (10.0 - tribute_isd) * _tribute_ease_val
            discounted_tribute = tribute_isd * self_destruct_discount
            # base已是SS_SELF路径ISD（含可能应用的tribute_ease）
            base = max(discounted_tribute, base)

    # P37新增·出场后最小预期收益修正（通常怪兽覆盖修复）
    # spec §4.1.1: 若ICP_raw（剔除费用后）< 1.0 → ISD打折
    # ICP_raw_ex_cost通常在ICP计算后已设，此处通过eff模块获取
    try:
        from scoring.eff import _calculate_icp_raw
        icp_raw_ex_cost = _calculate_icp_raw(card, deck)
        if icp_raw_ex_cost < 1.0:
            low_value_discount = 0.5 + 0.5 * (icp_raw_ex_cost / 1.0)  # [0.5, 1.0]
            base *= low_value_discount
    except ImportError:
        pass

    # P49-FIX-3·两段式出场路径（GY/BANISH激活卡专用）
    # 当C的任一效果满足 activation_source ∈ {GY, BANISH} 时，
    # C的'可出性'需考虑'上场→进目标区域→满足触发条件'的三阶段链条
    # ISD = ISD_stage1 × gy_path_reachability
    base = two_stage_gy_banish_isd(card, deck, base)

    # P17修复·事件触发型特殊召唤 ISD 模型（Event-Driven ISD）
    # spec §4.1.1: 出场方式依赖游戏事件的怪兽使用独立公式
    event_isd = event_driven_isd(card, deck)
    if event_isd > 0.0:
        base = event_isd

    return clamp(base, 1, 10)


def _calculate_searchability(card: Card, deck: List[Card]) -> float:
    """检索可达性 — 主卡组怪兽检索逻辑 + 额外卡组怪兽EDA集成
    
    主卡组怪兽检索逻辑（spec lines 9152-9164）：
    - 精确检索上手（SEARCH原子，scope匹配C）→ raw count +1
    - 直接从卡组特殊召唤（SS_FROM_DECK原子，scope匹配C）→ raw count +1
    - 堆墓（MILL原子，scope匹配C）→ raw count +1（需后续苏生，价值打折）
    - SEARCH_ACC标准化：min(10, raw_searchability / (deck_size / 40) × 5)（spec §4.2）
    
    额外卡组怪兽（§4.2 EDA集成）：
    - 若C是额外卡组怪兽 → SEARCH_ACC = max(主卡组检索结果, EDA标准化值)
    - 例外：PENDULUM且可同时作为怪兽和灵摆刻度 → 取两者较高值
    
    P45-GAP-5: SEARCH_ACC卡片类型scope精确匹配（spec line 9047-9058）
    当某卡的检索scope限定为特定卡片类型时，SEARCH_ACC在匹配时
    需检查目标卡片C的card_type是否在scope允许的范围内。
    """
    card_type_name = card.card_type.name  # "MONSTER" / "SPELL" / "TRAP"
    CARD_TYPES = {"MONSTER", "SPELL", "TRAP"}

    def _cn_card_type_matches(scope_value: str) -> bool:
        """CARD_TYPE中文值匹配（spec match_single_scope CARD_TYPE分支）"""
        if scope_value in ("魔法·陷阱卡", "魔法卡或陷阱卡"):
            return card_type_name in ("SPELL", "TRAP")
        elif scope_value in ("魔法卡",):
            return card_type_name == "SPELL"
        elif scope_value in ("陷阱卡",):
            return card_type_name == "TRAP"
        elif scope_value in ("怪兽卡", "怪兽"):
            return card_type_name == "MONSTER"
        return False

    def _scope_allows_card_type(scopes_groups: Optional[list]) -> bool:
        """检查scope是否允许C的卡片类型

        ScopeGroup 之间为 OR 关系，任一 ScopeGroup 中的全部 CARD_TYPE 约束都匹配 → 允许
        若某个 scope group 有 CARD_TYPE 约束但与本卡类型不符 → 该 group 不匹配
        若所有 group 都不匹配 → 返回 False
        """
        if not scopes_groups:
            return True
        for sg in scopes_groups:
            group_ok = True
            has_card_type = False
            for s in sg:
                st = getattr(s, 'scope_type', '')
                sv = getattr(s, 'value', '')
                if st == 'CARD_TYPE':
                    has_card_type = True
                    if sv == 'MONSTER':
                        if card_type_name != 'MONSTER':
                            group_ok = False
                            break
                    elif sv in CARD_TYPES:
                        if sv != card_type_name:
                            group_ok = False
                            break
                    elif not _cn_card_type_matches(sv):
                        group_ok = False
                        break
            if group_ok and has_card_type:
                return True
            if group_ok and not has_card_type:
                # 该 group 无 CARD_TYPE 约束 → 不限制卡片类型，通过
                return True
        return False

    def _scope_matches_card(atom_scopes_groups: Optional[list]) -> bool:
        """检查C是否匹配atom的scope（OR-of-AND语义）"""
        if not atom_scopes_groups:
            return True
        for sg in atom_scopes_groups:
            all_match = True
            for s in sg:
                st = getattr(s, 'scope_type', '')
                sv = getattr(s, 'value', '')
                if st == 'ARCHETYPE' or st == 'ARCHETYPE_MONSTER' or st == 'ARCHETYPE_CARD':
                    if sv not in card.archetypes:
                        all_match = False
                        break
                elif st == 'EXACT_NAME':
                    if sv != card.name:
                        all_match = False
                        break
                elif st == 'RACE':
                    op = getattr(s, 'operator', 'EQ')
                    eq_hit = (sv == card.race)
                    if (eq_hit == (op == 'NEQ')):
                        all_match = False
                        break
                elif st == 'ATTRIBUTE':
                    op = getattr(s, 'operator', 'EQ')
                    eq_hit = (sv == card.attribute)
                    if (eq_hit == (op == 'NEQ')):
                        all_match = False
                        break
                elif st == 'LEVEL_EXACT':
                    lv = getattr(card, 'level', None) or getattr(card, 'rank', None) or 0
                    if str(lv) != sv:
                        all_match = False
                        break
                elif st == 'CARD_TYPE':
                    if not (sv == 'MONSTER' and card_type_name == 'MONSTER') and \
                       not (sv in CARD_TYPES and sv == card_type_name) and \
                       not _cn_card_type_matches(sv):
                        all_match = False
                        break
                elif st == 'MONSTER_CARD_TYPE' or st == 'MONSTER_CARD_TYPE_SINGLE':
                    MONSTER_TYPE_CN_TO_ENUM = {
                        "通常怪兽": "NORMAL", "效果怪兽": "EFFECT",
                        "融合怪兽": "FUSION", "同调怪兽": "SYNCHRO",
                        "超量怪兽": "XYZ", "链接怪兽": "LINK",
                        "连接怪兽": "LINK", "仪式怪兽": "RITUAL",
                        "灵摆怪兽": "PENDULUM",
                    }
                    enum_val = MONSTER_TYPE_CN_TO_ENUM.get(sv, sv.upper())
                    if card.monster_type is None or card.monster_type.name != enum_val:
                        all_match = False
                        break
                elif st == 'LEVEL':
                    op = getattr(s, 'operator', 'EQ')
                    lv = getattr(card, 'level', None) or 0
                    val = int(sv)
                    if op == 'LTE':
                        if not (lv <= val):
                            all_match = False; break
                    elif op == 'GTE':
                        if not (lv >= val):
                            all_match = False; break
                    else:
                        if lv != val:
                            all_match = False; break
                elif st == 'ATK_RANGE':
                    atk = getattr(card, 'atk', None) or 0
                    try:
                        min_val = int(getattr(s, 'min', 0) or 0)
                        max_val = int(getattr(s, 'max', 99999) or 99999)
                    except (ValueError, TypeError):
                        min_val, max_val = 0, 99999
                    if not (min_val <= atk <= max_val):
                        all_match = False; break
                elif st == 'ABILITY':
                    ability_map = {
                        'SPIRIT': getattr(card, 'is_spirit', False) or getattr(card, 'inferred_spirit', False),
                        'TUNER': getattr(card, 'is_tuner', False),
                        'GEMINI': getattr(card, 'is_gemini', False),
                        'FLIP': getattr(card, 'is_flip', False),
                        'TOON': getattr(card, 'is_toon', False),
                        'UNION': getattr(card, 'is_union', False),
                    }
                    if not ability_map.get(sv, False):
                        all_match = False
                        break
                elif st == 'ANY_MONSTER':
                    # spec: 必须为怪兽卡
                    if card_type_name != 'MONSTER':
                        all_match = False
                        break
                elif st == 'ANY_CARD':
                    # spec: 任意卡片均匹配 → 通过
                    pass
                # 其他scope类型：默认允许通过
            if all_match:
                return True
        return False

    # ===== 主卡组检索逻辑（raw counts → SEARCH_ACC标准化公式） =====
    searchability = 0
    ss_from_deck_score = 0
    mill_score = 0

    for other in deck:
        if other.name == card.name:
            continue
        for eff in other.effects:
            for atom in eff.atoms:
                if atom.type is None:
                    continue
                if not _scope_allows_card_type(atom.scopes_groups):
                    continue
                # 精确检索上手（raw count）
                if atom.type.startswith("SEARCH"):
                    if _scope_matches_card(atom.scopes_groups):
                        searchability += 1
                # 从卡组特殊召唤（raw count）
                if atom.type in ("SS_FROM_DECK", "SS_SELF_FROM_DECK"):
                    if _scope_matches_card(atom.scopes_groups):
                        ss_from_deck_score += 1
                # 从卡组送去墓地（raw count）
                if atom.type.startswith("MILL") or atom.type == "SEND_TO_GY":
                    if 'DECK' in (atom.source_locations or set()):
                        if _scope_matches_card(atom.scopes_groups):
                            mill_score += 1

    raw_searchability = searchability + ss_from_deck_score + mill_score
    deck_size = max(len(deck), 1)
    # SEARCH_ACC标准化公式：min(10, searchability / (deck_size / 40) × 5)（spec §4.2）
    main_deck_search = min(10.0, raw_searchability / (deck_size / 40.0) * 5.0)

    # ===== 额外卡组怪兽EDA集成 =====
    is_extra_monster = (
        card.card_type == CardType.MONSTER
        and card.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO,
                                   MonsterType.XYZ, MonsterType.LINK)
    )
    is_pendulum = card.monster_type == MonsterType.PENDULUM
    has_pendulum_scale = (
        is_pendulum
        and getattr(card, 'pendulum_scale', None) is not None
        and getattr(card, 'pendulum_effects', None)
    )

    if is_extra_monster:
        from scoring.isd_extensions import calculate_extra_deck_accessibility
        eda = calculate_extra_deck_accessibility(card, deck)
        deck_size = max(len(deck), 1)
        # EDA标准化公式：min(10, EDA / (deck_size / 40) × 5)
        eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
        # 额外卡组怪兽：SEARCH_ACC = max(主卡组检索结果, EDA)
        result = max(main_deck_search, eda_normalized)
    elif is_pendulum and has_pendulum_scale:
        # Pendulum例外：取怪兽路径与灵摆刻度路径较高值
        from scoring.isd_extensions import calculate_extra_deck_accessibility
        eda = calculate_extra_deck_accessibility(card, deck)
        deck_size = max(len(deck), 1)
        eda_normalized = min(10.0, eda / (deck_size / 40.0) * 5.0)
        result = max(main_deck_search, eda_normalized)
    else:
        result = main_deck_search

    # SEARCH 边际价值递减：若C在D中已出现>=3次（通常已下满），检索边际价值降低
    count_in_D = sum(1 for c in deck if c.name == card.name)
    if count_in_D >= 3:
        result *= 0.7  # 已经下满，检索的边际价值降低

    # 检索链路可行性检查（P17修复）
    chain_valid, chain_reasons = check_search_chain_feasibility(card, deck)
    if not chain_valid:
        # 循环死锁 → SEARCH_ACC 归零
        result = 0.0
    elif any('ISD' in r for r in chain_reasons):
        # 检索器自身难出 → 检索价值减半
        result *= 0.5

    # P23-G6: SEARCH_ACC增强 —— 间接检索增益
    # 若卡 searcher 能检索 C（当前卡），且 C→B 有 reference_graph 边，则 B 间接获得检索可达性
    for searcher in deck:
        if searcher.name == card.name:
            continue
        can_search_C = False
        for eff in searcher.effects:
            for atom in eff.atoms:
                if atom.type and atom.type.startswith("SEARCH"):
                    if atom.scopes_groups:
                        for sg in atom.scopes_groups:
                            for s in sg:
                                st = getattr(s, 'scope_type', '')
                                sv = getattr(s, 'value', '')
                                if st == 'EXACT_NAME' and sv == card.name:
                                    can_search_C = True
                                    break
        if can_search_C:
            # 遍历 C 的 reference_graph 边
            ref_edges = getattr(card, 'reference_graph_edges', None) or []
            for edge in ref_edges:
                if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                    target_name = edge[0]
                    target_card = next(
                        (X for X in deck if X.name == target_name),
                        None
                    )
                    if target_card is not None and target_card.name != card.name:
                        target_card.indirect_searchability += 0.5  # 间接检索增益

    # 将本卡的 indirect_searchability 加入 SEARCH_ACC
    if getattr(card, 'indirect_searchability', 0.0):
        result = min(10.0, result + card.indirect_searchability)

    return clamp(result, 0, 10)


def check_search_chain_feasibility(C: Card, D: List[Card]) -> Tuple[bool, List[str]]:
    """
    检索链路可行性检查（P17修复·spec lines 9168-9196）。
    
    SEARCH_ACC 仅检查"D 中是否有能检索 C 的卡"，但不检查检索卡本身的出场条件
    是否与 C 冲突。当检索链中存在循环依赖时（如检索卡也需要同调召唤成功才能发动
    检索效果 → C 需要同调召唤成功才能出场 → 两者互相等待），实际检索可达性为 0。
    
    Returns:
        (valid, reasons): valid=True表示链路可行，reasons为诊断信息列表
    """
    from model.card import TriggerCondition
    from scoring.isd_extensions import find_synchro_combinations
    
    valid = True
    reasons: List[str] = []
    
    for searcher in D:
        if searcher.name == C.name:
            continue
        # 检查 searcher 是否能检索 C
        can_search_C = False
        for eff in searcher.effects:
            for atom in eff.atoms:
                if atom.type and atom.type.startswith("SEARCH"):
                    if atom.scopes_groups:
                        for sg in atom.scopes_groups:
                            for s in sg:
                                st = getattr(s, 'scope_type', '')
                                sv = getattr(s, 'value', '')
                                if st == 'EXACT_NAME' and sv == C.name:
                                    can_search_C = True
                                    break
                                elif st == 'ARCHETYPE' and C.archetypes and sv in C.archetypes:
                                    can_search_C = True
                                    break
        if not can_search_C:
            continue
        
        # searcher 可以检索 C — 检查循环依赖
        # 检查 searcher 的触发条件是否与 C 的出场条件冲突
        searcher_needs_synchro = any(
            eff.trigger_condition in (
                TriggerCondition.ON_SYNCHRO_SUMMON,
            )
            and any(getattr(a, 'type', '') in ('SS_FROM_DECK', 'SS_SELF_FROM_DECK', 'SEARCH') for a in eff.atoms)
            for eff in searcher.effects
        )
        C_needs_synchro = getattr(C, 'monster_type', None) == MonsterType.SYNCHRO
        
        if searcher_needs_synchro and C_needs_synchro:
            # 循环依赖：两者都需要同调召唤成功
            # 检查 D 中是否有独立启动件
            standalone_starters = [
                x for x in D if x.name != searcher.name and x.name != C.name
                and any(
                    eff.trigger_condition in (
                        TriggerCondition.IGNITION,
                        TriggerCondition.ON_SUMMON,
                        TriggerCondition.ON_NORMAL_SUMMON,
                        TriggerCondition.ON_SPECIAL_SUMMON,
                    )
                    for eff in x.effects
                )
                and x.monster_type != MonsterType.SYNCHRO  # 不需要同调召唤
            ]
            if not standalone_starters:
                valid = False
                reasons.append(
                    f"检索链死锁: {searcher.name}检索{C.name}，"
                    f"两者都需要同调召唤出场，但D中无独立启动件"
                )
        
        # 更通用的检查：searcher的ISD是否依赖于C的出场
        # 如果 searcher 出场困难，检索价值打折
        try:
            from scoring.acc import _calculate_isd
            searcher_isd = _calculate_isd(searcher, D)
            if searcher_isd < 5.0:
                reasons.append(
                    f"检索器{searcher.name}自身ISD={searcher_isd:.1f}<5.0，检索价值打折"
                )
        except (ImportError, AttributeError):
            pass  # 避免循环导入
    
    return valid, reasons


def _count_cards_by_type(deck: List[Card], types: set) -> int:
    """统计D中指定卡片类型的卡数量（内部辅助函数）"""
    count = 0
    for c in deck:
        if c.card_type.name == 'SPELL' and hasattr(c, 'spell_type') and c.spell_type:
            if c.spell_type.name in types:
                count += 1
        elif c.card_type.name == 'TRAP' and hasattr(c, 'trap_type') and c.trap_type:
            if c.trap_type.name in types:
                count += 1
    return count


def _estimate_scope_density_in_D(scope_constraints: list, deck: List[Card]) -> float:
    """估算scope约束在D中的匹配密度（内部辅助函数）"""
    if not scope_constraints or not deck:
        return 1.0
    matches = 0
    for other in deck:
        for sc in scope_constraints:
            st = getattr(sc, 'scope_type', '')
            sv = getattr(sc, 'value', '')
            if st == 'ARCHETYPE' and sv in other.archetypes:
                matches += 1
                break
            elif st == 'CARD_TYPE':
                if sv == 'MONSTER' and other.card_type.name == 'MONSTER':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_SPELL', 'CONTINUOUS_ST', 'SPELL') and other.card_type.name == 'SPELL':
                    matches += 1
                    break
                elif sv in ('CONTINUOUS_TRAP', 'TRAP') and other.card_type.name == 'TRAP':
                    matches += 1
                    break
            elif st == 'RACE' and sv == other.race:
                matches += 1
                break
            elif st == 'LEVEL_EXACT' and sv == str(getattr(other, 'level', 0) or 0):
                matches += 1
                break
    return matches / max(len(deck), 1)


def detect_cost_precondition(card: Card, deck: List[Card]) -> float:
    """
    P52新增·FIX-7: 从C的cost原子中提取隐式前置条件（需场上存在特定卡才能支付cost），
    将cost的可实现性转化为ACC conditions折扣。

    spec §4 (ACC) P52-FIX-7 完整算法实现：
    - COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY: 按永续魔陷绝对数量分档
    - COST_TRIBUTE + scope: 按scope密度分档
    - COST_DESTROY_OWN + scope: 按scope密度分档
    - COST_TRIBUTE_THRESHOLD + scope: 同COST_TRIBUTE处理

    返回: condition_discount ∈ [0.50, 1.0]，越小表示条件越苛刻。
    """
    precondition_penalty = 0.0

    for eff in card.effects:
        for cost in eff.costs:
            if not cost.scope_constraints:
                continue

            # 模式1：COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY
            if cost.type == 'COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY':
                continuous_count = _count_cards_by_type(deck, {'CONTINUOUS_SPELL', 'CONTINUOUS_TRAP'})
                if continuous_count < 2:
                    precondition_penalty += 0.30
                elif continuous_count <= 5:
                    precondition_penalty += 0.15
                else:
                    precondition_penalty += 0.05

            # 模式2：COST_TRIBUTE + scope（需要场上存在特定怪兽）
            elif cost.type == 'COST_TRIBUTE':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10

            # 模式3：COST_DESTROY_OWN + scope
            elif cost.type == 'COST_DESTROY_OWN':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.20

            # 模式4：COST_TRIBUTE_THRESHOLD + scope（阈值型解放）
            elif cost.type == 'COST_TRIBUTE_THRESHOLD':
                target_density = _estimate_scope_density_in_D(cost.scope_constraints, deck)
                if target_density < 0.05:
                    precondition_penalty += 0.25
                elif target_density < 0.15:
                    precondition_penalty += 0.10

    condition_discount = max(0.50, 1.0 - precondition_penalty)
    return condition_discount


def detect_cross_card_prerequisites(C: Card, D: List[Card]) -> Tuple[float, List[dict]]:
    """
    P44新增·GAP-5修复 — 跨卡前提依赖检测（cross_card_prerequisite_check）
    返回 (total_prereq_penalty, prerequisites)
    
    检测C的发动条件是否依赖D中存在特定类型的卡，返回prerequisites列表和总惩罚值。
    三类跨卡前提依赖：
    (1) GY_HAS_ARCHETYPE_CARDTYPE constraint → D中需有该字段+类型的卡
    (2) cost中的EXACT_NAME要求 → D中需有特定卡名的卡在场
    (3) event trigger dependency → D中需有能产生该事件的卡
    """
    prerequisites = []

    for effect in C.effects:
        # 类型1：检测GY_HAS_ARCHETYPE_CARDTYPE约束
        if effect.trigger_constraint:
            tc = effect.trigger_constraint
            if tc.constraint_type == 'GY_HAS_ARCHETYPE_CARDTYPE':
                if tc.scope:
                    archetype = getattr(tc.scope, 'value', '')
                    card_type = getattr(tc.scope, 'scope_type', '')
                    matching_cards = [
                        c for c in D
                        if archetype in c.archetypes
                        and matches_card_type_str(c, card_type)
                    ]
                    if not matching_cards:
                        prerequisites.append({
                            'type': 'MISSING_PREREQUISITE_CARD',
                            'archetype': archetype,
                            'card_type': card_type,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0  # 完全不可用
                        })
                    else:
                        # 粗略估算P(已送墓)
                        p_sent_to_gy = 0.5
                        min_isd = min(
                            (getattr(c, 'ISD', None) or getattr(c, '_calculated_isd', 5.0))
                            for c in matching_cards
                        ) if matching_cards else 0.0
                        if min_isd > 7.0:
                            p_sent_to_gy = 0.7
                        elif min_isd > 5.0:
                            p_sent_to_gy = 0.5
                        else:
                            p_sent_to_gy = 0.3
                        prerequisites.append({
                            'type': 'PREREQUISITE_CARD_IN_ZONE',
                            'archetype': archetype,
                            'card_type': card_type,
                            'matching_count': len(matching_cards),
                            'p_sent_to_gy': p_sent_to_gy,
                            'is_satisfiable': p_sent_to_gy > 0.1,
                            'acc_penalty': -(1.5 + (1.0 - p_sent_to_gy) * 2.5)
                        })

        # 类型2：检测cost中的EXACT_NAME要求（对方需要特定卡在场）
        for cost_atom in effect.costs:
            if hasattr(cost_atom, 'exact_name_targets'):
                for target_name in cost_atom.exact_name_targets:
                    matching = [c for c in D if c.name == target_name]
                    if not matching:
                        prerequisites.append({
                            'type': 'MISSING_COST_TARGET',
                            'card_name': target_name,
                            'is_satisfiable': False,
                            'acc_penalty': -5.0
                        })
                    else:
                        prerequisites.append({
                            'type': 'COST_TARGET_EXISTS',
                            'card_name': target_name,
                            'matching_count': len(matching),
                            'is_satisfiable': True,
                            'acc_penalty': 0.0
                        })

        # 类型3：事件触发依赖 - 效果依赖于某事件，检查D中是否有对应能力
        event_dependency_map = {
            TriggerCondition.ON_SYNCHRO_SUMMON: ('SYNCHRO_SUMMON', '同调'),
            TriggerCondition.ON_FUSION_SUMMON: ('FUSION_SUMMON', '融合'),
            TriggerCondition.ON_XYZ_SUMMON: ('XYZ_SUMMON', '超量'),
            TriggerCondition.ON_LINK_SUMMON: ('LINK_SUMMON', '链接'),
            TriggerCondition.ON_RITUAL_SUMMON: ('RITUAL_SUMMON', '仪式'),
            TriggerCondition.ON_PENDULUM_SUMMON: ('PENDULUM_SUMMON', '灵摆'),
        }
        if effect.trigger_condition in event_dependency_map:
            atom_keyword, _label = event_dependency_map[effect.trigger_condition]
            producers = 0
            for c in D:
                if c.name == C.name:
                    continue
                for eff2 in c.effects:
                    for a in eff2.atoms:
                        if a.type and atom_keyword in a.type:
                            producers += 1
                            break
                    if producers:
                        break
            if producers == 0:
                prerequisites.append({
                    'type': 'MISSING_EVENT_PRODUCER',
                    'event_type': atom_keyword,
                    'is_satisfiable': False,
                    'acc_penalty': -3.0
                })

    # 跨卡依赖对ACC的修正
    total_prereq_penalty = float(sum(p['acc_penalty'] for p in prerequisites))
    # 此惩罚直接作用于COND扣分（与单卡自身的发动条件扣分叠加）
    return total_prereq_penalty, prerequisites


def matches_card_type_str(c: Card, card_type_str: str) -> bool:
    """检查卡片c是否匹配card_type_str描述"""
    ct = c.card_type
    if card_type_str in ('魔法', 'SPELL', '魔法卡'):
        return ct.name == 'SPELL'
    elif card_type_str in ('陷阱', 'TRAP', '陷阱卡'):
        return ct.name == 'TRAP'
    elif card_type_str in ('怪兽', 'MONSTER', '怪兽卡'):
        return ct.name == 'MONSTER'
    elif card_type_str in ('魔法·陷阱', '魔法·陷阱卡', '魔法或陷阱卡'):
        return ct.name in ('SPELL', 'TRAP')
    elif card_type_str in ('仪式魔法', '仪式魔法卡', 'RITUAL'):
        return ct.name == 'SPELL' and getattr(c, 'spell_type', None) is not None and 'RITUAL' in str(c.spell_type)
    return True  # 未知类型默认匹配


def _calculate_cond_table_penalty(card: Card, deck: List[Card]) -> float:
    """
    §4.3 COND扣分表 — 从效果文本中检测各类发动条件并计算扣分总和。
    
    COND = 10 - Σ(条件扣分)，此处返回 Σ(条件扣分)。
    与 trigger_condition 扣分（-1.5/-2.0）和 implicit_zone_condition 扣分无关不重叠。
    """
    total = 0.0
    combined_text = card.effect_text
    # 追加各效果的 condition_text
    for eff in card.effects:
        if eff.condition_text:
            combined_text += ' ' + eff.condition_text

    def _density(scope_type: str, scope_value: str) -> float:
        """估算 D 中满足 scope 的卡占比"""
        if not deck:
            return 0.0
        count = 0
        for c in deck:
            if scope_type == 'ARCHETYPE' and scope_value in c.archetypes:
                count += 1
            elif scope_type == 'RACE' and c.race == scope_value:
                count += 1
            elif scope_type == 'ATTRIBUTE' and c.attribute == scope_value:
                count += 1
        return count / len(deck)

    # 1. 自己场上没有怪兽存在的场合才能发动 → -1.0
    if re.search(r'自己场上没有怪兽存在的场合才能发动', combined_text):
        total += 1.0

    # 2. 自己场上有[N字段]怪兽存在的场合才能发动 → -2.0 + D中N字段怪兽占比×2.0
    m = re.search(r'自己场上有「([^」]+)」怪兽存在的场合才能发动', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        total += 2.0 - d * 2.0

    # 3. 自己场上有[N]星以上的[种族]族怪兽存在的场合才能发动
    m = re.search(r'自己场上有(\d+)星以上的([一-鿟]+族)怪兽存在的场合才能发动', combined_text)
    if m:
        level_threshold = int(m.group(1))
        race = m.group(2)
        penalty = 1.5
        if level_threshold >= 7:
            penalty += 0.5  # 等级门槛
        d = _density('RACE', race)
        total += penalty - d * 2.0

    # 4. 自己场上有[种族]族怪兽存在的场合才能发动 → -1.5 + D中该种族怪兽占比×2.0
    m = re.search(r'自己场上有([一-鿟]+族)怪兽存在的场合才能发动', combined_text)
    if m:
        race = m.group(1)
        d = _density('RACE', race)
        total += 1.5 - d * 2.0

    # 5. 自己场上有[属性]属性怪兽存在的场合才能发动 → -1.5 + D中该属性怪兽占比×2.0
    m = re.search(r'自己场上有([光暗地水炎风神])属性怪兽存在的场合才能发动', combined_text)
    if m:
        attr = m.group(1)
        d = _density('ATTRIBUTE', attr)
        total += 1.5 - d * 2.0

    # 6. 自己场上有[卡片类型]存在的场合才能发动 → -1.0
    if re.search(r'自己场上有(?:魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡)存在的场合才能发动', combined_text):
        total += 1.0

    # 7. 自己手卡是0张的场合才能发动 → -3.0
    if re.search(r'自己手卡[是]?0张的场合才能发动', combined_text):
        total += 3.0

    # 8. 自己基本分比对方少的场合才能发动 → -1.5
    if re.search(r'自己基本分比对方少的场合才能发动', combined_text):
        total += 1.5

    # 9. 自己基本分是1000以下的场合才能发动 → -3.0
    if re.search(r'自己基本分[是]?1000以下的场合才能发动', combined_text):
        total += 3.0

    # 10. 自己墓地有[N]张以上卡的场合才能发动 → -1.0
    if re.search(r'自己墓地(?:有|有\d+张以上).{0,5}卡的场合才能发动', combined_text):
        total += 1.0

    # 11. 自己墓地有「字段」仪式魔法卡存在的场合（P44新增·DIV-1修复）→ -2.5 + D密度×2.0
    m = re.search(r'自己墓地有「([^」]+)」(.{0,15})卡存在的场合', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        # P44·DIV-1: 字段+卡片类型+区域的三维复合条件扣分
        # 若D中无该字段的仪式魔法卡→扣分达-4.5（完全不可满足）
        card_desc = m.group(2).strip()
        if '仪式魔法' in card_desc:
            # 检查D中是否有该字段的仪式魔法卡
            arch_ritual_count = sum(1 for c in deck
                                    if arch in c.archetypes
                                    and c.card_type == CardType.SPELL
                                    and c.spell_type == SpellType.RITUAL)
            if arch_ritual_count == 0:
                penalty = 4.5  # 完全不可满足
            else:
                penalty = 2.5 - d * 2.0
            total += penalty
        else:
            # 泛用墓地字段条件
            total += 1.0

    # 12. 取对象要求墓地≥N张卡（隐式条件）→ -1.0 × sqrt(N/5) (N≥3时)
    # spec §4.3.2: 隐式发动条件检测
    for eff in card.effects:
        if eff.targets_how and 'OBJECT' in str(eff.targets_how):
            # 检查条件文本中是否已含显式条件 → 避免双重扣分
            condition_text = ' '.join(filter(None, [eff.condition_text, card.effect_text or '']))
            if re.search(r'自己墓地(?:有|有\d+张以上).{0,5}卡的场合才能发动', condition_text):
                continue
            for atom in eff.atoms:
                if atom.scopes_groups:
                    for sg in atom.scopes_groups:
                        for s in sg:
                            st = getattr(s, 'scope_type', '')
                            if st == 'LOCATION' and getattr(s, 'value', '') in ('GY', 'GRAVE'):
                                n = int(atom.quantity) if atom.quantity >= 1 else 1
                                if n >= 3:
                                    # 扣分 = -1.0 × sqrt(N/5)
                                    penalty = 1.0 * (n / 5.0) ** 0.5
                                    total += penalty
                                else:
                                    # N<3 条件过松，象征性扣分
                                    total += 0.5
                                break

    # 14. 从游戏中除外的自己的卡是[N]张以上的场合 → -2.0
    if re.search(r'从游戏中除外的自己的卡.{0,10}(?:\d+张以上|存在的场合)', combined_text):
        total += 2.0

    # 15. 对方场上有怪兽存在，自己场上没有怪兽存在的场合 → -1.5
    if re.search(r'对方场上有怪兽存在[，,].{0,10}自己场上没有怪兽存在的场合', combined_text):
        total += 1.5

    # 16. 将手卡全部丢弃才能发动 → -4.0
    if re.search(r'将手卡全部丢弃才能发动|把手卡全部丢弃才能发动', combined_text):
        total += 4.0

    # 17. 将自己场上怪兽全部解放才能发动 → -3.5
    if re.search(r'将自己场上怪兽全部解放才能发动|把自己场上怪兽全部解放才能发动', combined_text):
        total += 3.5

    # 18. 这张卡不能通常召唤。从自己墓地把[X]除外可以特殊召唤 → -1.0
    if re.search(r'不能通常召唤[。，].{0,30}从自己墓地把.{0,10}除外[可]?[以]?特殊召唤', combined_text):
        total += 1.0

    # 19. 我方的准备阶段/结束阶段 → -2.0（窗口窄）
    if re.search(r'(?:我方的|自己的)?(?:准备阶段|结束阶段).{0,20}才能发动', combined_text):
        total += 2.0

    # 20. 这张卡在手卡存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动
    m = re.search(r'这张卡在手卡存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.5
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        # N只以上的额外惩罚
        if n >= 2:
            total += (n - 1) * 0.3

    # 21. 这张卡在墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动
    m = re.search(r'这张卡在墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.0
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2

    # 22. 这张卡在手卡·墓地存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动
    #     spec: -1.0 + D中该种族占比×1.5 # 双区域更灵活
    m = re.search(r'这张卡在手卡·墓地存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        penalty = 1.0
        d = _density(scope_type, clean_val)
        total += penalty - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2

    # 23. 只使用仪式怪兽作仪式召唤的这张卡（summon_material_condition）→ -2.0
    if re.search(r'只使用仪式怪兽作仪式召唤的这张卡', combined_text):
        total += 2.0

    # 24. 只使用通常怪兽作仪式召唤的这张卡 → -1.5
    if re.search(r'只使用通常怪兽作仪式召唤的这张卡', combined_text):
        total += 1.5

    # 25. 素材条件增强（MATERIAL_CONDITION）→ -1.0 + (1-P)*3.0
    for eff in card.effects:
        if (eff.conditional_enhancement is not None
                and eff.conditional_enhancement.amplification_condition.condition_type == AmplificationConditionType.MATERIAL_CONDITION):
            P = eff.conditional_enhancement.P_amplification_condition_met
            if P <= 0:
                P = 0.30  # 默认值
            total += 1.0 + (1.0 - P) * 3.0

    # 26. 这张卡在灵摆区存在，自己场上有[种族/字段]怪兽[N]只以上的场合才能发动 → -1.0 + D密度×1.5
    m = re.search(r'这张卡在灵摆区存在[，,].*?自己场上有([一-鿟]+族|「[^」]+」)怪兽(\d+)只以上', combined_text)
    if m:
        scope_val = m.group(1)
        n = int(m.group(2))
        scope_type = 'ARCHETYPE' if '「' in scope_val else 'RACE'
        clean_val = scope_val.strip('「」')
        d = _density(scope_type, clean_val)
        total += 1.0 - d * 1.5
        if n >= 2:
            total += (n - 1) * 0.2

    # 27. 自己场上有[字段]怪兽存在的场合，这张卡从灵摆区特殊召唤 → -2.0 + D密度×2.0
    m = re.search(r'自己场上有「([^」]+)」怪兽存在的场合[，,].{0,20}这张卡从灵摆区特殊召唤', combined_text)
    if m:
        arch = m.group(1)
        d = _density('ARCHETYPE', arch)
        total += 2.0 - d * 2.0

    return total


def _calculate_conditions(card: Card, deck: List[Card]) -> float:
    """条件约束扣分 — 效果发动所需的场上/墓地/手卡条件
    P52-FIX-7: cost_precondition_detection——cost隐式前置条件
    """
    base = 10.0

    # spec §4.3.1: 状态触发式发动条件的特殊处理 — 自身存在区域判定
    # 当trigger_condition属于CONDITIONAL_IGNITION_FROM_*系列时,
    # 按区域差异化扣分（取代旧的统一-1.5）
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND:
            pass  # 手卡存在 → 基础分无扣减（手卡是天然资源池）
        elif eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_GY:
            base -= 0.5  # 墓地存在 → 需要先有办法把该卡送去墓地
        elif eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_HAND_GY:
            pass  # 手卡·墓地均可 → 取最优区域（手卡=0，无扣减）
        elif eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_BANISH:
            base -= 0.8  # 除外状态 → 需要先被除外，比墓地更难达成
        elif eff.trigger_condition == TriggerCondition.CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE:
            base -= 0.2  # 灵摆区存在 → 消耗一次灵摆放置机会但成本较低
        elif eff.trigger_condition == TriggerCondition.ON_ACTIVATION_CONDITIONAL:
            base -= 1.5  # 魔陷带条件发动 — 非CONDITIONAL_IGNITION_FROM_*系列，保持原值

    # ===== PASSIVE/AUTO_APPLY效果前置出场方式条件扣分 =====
    # spec: "仪式召唤的这张卡在怪兽区域存在" → -1.0
    for eff in card.effects:
        if eff.summon_origin_requirement not in (SummonOrigin.ANY, None):
            base -= 1.0

    # ===== 事件触发型COND扣分（P17修复） =====
    # spec items 10-12: 自己对同调/融合/超量/链接/仪式/灵摆召唤成功时
    #                   对方把怪兽特殊召唤成功时
    _COND_EVENT_P_MAP = {
        TriggerCondition.ON_SYNCHRO_SUMMON: 0.40,
        TriggerCondition.ON_FUSION_SUMMON: 0.35,
        TriggerCondition.ON_XYZ_SUMMON: 0.45,
        TriggerCondition.ON_LINK_SUMMON: 0.55,
        TriggerCondition.ON_RITUAL_SUMMON: 0.25,
        TriggerCondition.ON_PENDULUM_SUMMON: 0.30,
    }
    _EVENT_TRIGGER_CONDITIONS = set(_COND_EVENT_P_MAP.keys())
    for eff in card.effects:
        if eff.trigger_condition in _EVENT_TRIGGER_CONDITIONS:
            p_event = _COND_EVENT_P_MAP.get(eff.trigger_condition, 0.50)
            # 扣分 = -(1.5 + (1-P)*3) → 正向penalty = 1.5 + (1-P)*3
            cond_penalty = 1.5 + (1.0 - p_event) * 3.0
            base -= cond_penalty
        # 对方把怪兽特殊召唤成功时 → -2.0 + P(对手特召)
        if (eff.trigger_condition == TriggerCondition.ON_SPECIAL_SUMMON
                and getattr(eff, 'trigger_subject', None) is not None
                and 'OPPONENT' in str(eff.trigger_subject)):
            p_opponent_ss = 0.7  # 默认
            cond_penalty = 2.0 - p_opponent_ss
            base -= cond_penalty

    # P52-FIX-7: cost隐式前置条件检测
    condition_discount = detect_cost_precondition(card, deck)
    if condition_discount < 1.0:
        base *= condition_discount

    # §4.1.3.1: COND隐式条件扣分 (spec line 9010)
    zone_info = _detect_implicit_zone_condition(card)
    if zone_info[0] is not None:
        zone_name, has_all = zone_info
        P = ZONE_OCCUPANCY_PROBS.get(zone_name, 0.5)
        cond_penalty = 1.5 - P * 1.5
        if has_all:
            cond_penalty *= 1.2
        base -= cond_penalty

    # §4.3 COND扣分表
    base -= _calculate_cond_table_penalty(card, deck)

    # P44-GAP-5: 跨卡前提依赖检测（cross_card_prerequisite_check）
    total_prereq_penalty, prereqs = detect_cross_card_prerequisites(card, deck)
    for pr in prereqs:
        if pr.get('is_satisfiable', True) is False:
            base += pr.get('acc_penalty', 0.0)  # acc_penalty 为负值，+= 实现扣分
        else:
            # 可满足的前提：按概率折扣
            p_sent_to_gy = pr.get('p_sent_to_gy', 1.0)
            penalty = pr.get('acc_penalty', 0.0) * (1.0 - p_sent_to_gy)  # 负值×(1-p)→仍为负
            base += penalty

    # 自肃扣分（排除OPPONENT_ONLY正面封锁）
    for eff in card.effects:
        for lock in eff.self_lock:
            if lock.scope == 'OPPONENT_ONLY':
                continue
            base -= 0.5

    # P54-FIX-1: self_lock_opportunity_cost
    base -= _calculate_lock_opportunity_cost(card, deck)

    # P23-G6: COND修正 —— 若 C 的出场/发动依赖卡 B，且 B 可出性高 → COND 扣分减轻
    # 遍历 C 的 reference_graph 边，edge_type == "TI" 表示 C 依赖目标卡
    ref_edges = getattr(card, 'reference_graph_edges', None) or []
    if ref_edges:
        for edge in ref_edges:
            if isinstance(edge, (list, tuple)) and len(edge) >= 2:
                target_name = edge[0]
                edge_type = edge[1] if len(edge) >= 3 else "TO"
                if edge_type != "TI":
                    continue
                target_card = next(
                    (X for X in deck if X.name == target_name),
                    None
                )
                if target_card is not None:
                    target_isd = _calculate_isd(target_card, deck)
                    if target_isd >= 7.0:
                        # B 容易出场 → C 的触发条件更易满足
                        card.COND_penalty_relief += 0.5  # 减轻 COND 扣分
                        base = min(10.0, base + 0.5)

    return clamp(base, 0, 10)


def get_excluded_staples(lock_type: str, lock_value: str) -> List[StapleCard]:
    """P54-FIX-1（spec §4.3.0.1）: 根据自肃类型返回被排斥的泛用卡列表。

    此数据来源：(1) 环境统计数据库；(2) 默认硬编码列表（无环境数据时）。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', attribute='光', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', attribute='地', play_rate=0.30, icp=5.5),
            StapleCard('幽鬼兔', attribute='光', play_rate=0.25, icp=5.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_ARCHETYPE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', attribute='光', play_rate=0.55, icp=6.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_RACE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
        ]
    elif lock_type == 'LOCK_SS_ONLY_TYPE':
        return [
            StapleCard('灰流丽', attribute='炎', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', attribute='地', play_rate=0.90, icp=8.0),
        ]
    elif lock_type == 'LOCK_NO_MONSTER_EFFECT':
        return [
            StapleCard('灰流丽', play_rate=0.95, icp=7.5),
            StapleCard('增殖的G', play_rate=0.90, icp=8.0),
            StapleCard('原始生命态尼比鲁', play_rate=0.55, icp=6.0),
            StapleCard('效果遮蒙者', play_rate=0.45, icp=6.5),
            StapleCard('屋敷童', play_rate=0.30, icp=5.5),
        ]
    elif lock_type == 'LOCK_NO_SPELL_TRAP':
        return [
            StapleCard('墓穴的指名者', play_rate=0.75, icp=4.0),
            StapleCard('无限泡影', play_rate=0.60, icp=3.5),
        ]
    return []


def get_exclusion_degree(staple: StapleCard, lock_type: str, lock_value: str) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 泛用卡被自肃排斥的程度。

    若与自肃完全冲突→1.0；可部分使用→0.5；不冲突→0.0。
    """
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE' and lock_value:
        if staple.attribute and staple.attribute != lock_value:
            return 1.0
        elif staple.attribute and staple.attribute == lock_value:
            return 0.0
        return 0.5
    elif lock_type in ('LOCK_SS_ONLY_ARCHETYPE', 'LOCK_SS_ONLY_RACE', 'LOCK_SS_ONLY_TYPE'):
        if staple.card_type in ('SPELL', 'TRAP'):
            return 0.3
        return 1.0
    elif lock_type == 'LOCK_NO_MONSTER_EFFECT':
        if staple.attribute:
            return 1.0
        return 0.0
    elif lock_type == 'LOCK_NO_SPELL_TRAP':
        if staple.card_type in ('SPELL', 'TRAP'):
            return 1.0
        return 0.0
    return 1.0


def calculate_archetype_purity(deck: List[Card]) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 计算卡组的字段纯度。

    返回D中最大同字段卡占比（0.0~1.0）。
    """
    if not deck or len(deck) < 2:
        return 0.0
    archetype_counts: Dict[frozenset, int] = {}
    for c in deck:
        key = frozenset(c.archetypes) if c.archetypes else frozenset(['__no_archetype__'])
        archetype_counts[key] = archetype_counts.get(key, 0) + 1
    if not archetype_counts:
        return 0.0
    max_count = max(archetype_counts.values())
    return max_count / len(deck)


def calculate_self_lock_opportunity_cost(
    C: Optional[Card],
    D: List[Card],
    lock_type: str,
    lock_attribute: str = '',
) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 自肃构筑机会成本计算。

    公式（spec §4.3.0.1）:
    lock_penalty = conflict_ratio × 2.0 + opportunity_cost_normalized

    其中:
    - conflict_ratio: D内与自肃冲突的卡占比
    - opportunity_cost: D外被排斥泛用卡的价值总和
    - opportunity_cost_normalized = opportunity_cost / 10.0（映射到0~1范围）

    参数：
        C: 包含自肃的卡（可为None，此时仅使用lock_type/lock_attribute）
        D: 卡组列表
        lock_type: 自肃类型（如LOCK_SS_ONLY_ATTRIBUTE）
        lock_attribute: 自肃的取值（如"暗"、"自奏圣乐"）

    返回：归一化的总机会成本值（0~1范围×purity_discount后）
    """
    # 1. D内冲突
    conflict_ratio = calculate_conflict_ratio(C, D, lock_type, lock_attribute)

    # 2. D外机会成本
    excluded_pool = get_excluded_staples(lock_type, lock_attribute)
    opportunity_cost = 0.0
    for staple in excluded_pool:
        exclusion_degree = get_exclusion_degree(staple, lock_type, lock_attribute)
        opportunity_cost += staple.play_rate * staple.icp * exclusion_degree

    # 3. archetype_purity_discount
    archetype_purity = calculate_archetype_purity(D)
    if archetype_purity >= 0.8:
        purity_discount = 0.3
    elif archetype_purity >= 0.5:
        purity_discount = 0.6
    else:
        purity_discount = 0.9

    opportunity_cost *= purity_discount

    # 4. 归一化（映射到0~1范围）
    opportunity_cost_normalized = opportunity_cost / 10.0

    # 注意：D内冲突惩罚（conflict_ratio）由§4.3现有自肃模型处理（在_calculate_conditions中已扣减-0.5/lock），
    # 此函数仅返回D外机会成本部分，避免重复扣减。
    # spec §4.3.0.1: return opportunity_cost_normalized
    return opportunity_cost_normalized


def calculate_conflict_ratio(C: Optional[Card], D: List[Card], lock_type: str, lock_attribute: str) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 计算自肃与D中卡的冲突程度。

    对于LOCK_SS_ONLY_ATTRIBUTE(暗)类型的自肃：
    conflict_ratio = D中非lock_attribute属性的怪兽占比
    """
    if not D:
        return 0.0
    if lock_type == 'LOCK_SS_ONLY_ATTRIBUTE' and lock_attribute:
        non_matching = sum(
            1 for c in D
            if c.attribute and c.attribute != lock_attribute
        )
        return non_matching / len(D)
    if lock_type == 'LOCK_SS_ONLY_ARCHETYPE' and lock_attribute:
        non_matching = sum(
            1 for c in D
            if not c.archetypes or lock_attribute not in c.archetypes
        )
        return non_matching / len(D)
    if lock_type in ('LOCK_SS_ONLY_RACE', 'LOCK_SS_ONLY_TYPE'):
        return 0.5
    return 0.0


def _calculate_lock_opportunity_cost(card: Card, deck: List[Card]) -> float:
    """P54-FIX-1（spec §4.3.0.1）: 自肃构筑机会成本（内部调用入口）。
    对card所有自肃分别计算机会成本后累加。
    """
    total_cost = 0.0
    for eff in card.effects:
        for lock in eff.self_lock:
            if lock.scope == 'OPPONENT_ONLY':
                continue
            total_cost += calculate_self_lock_opportunity_cost(
                C=card, D=deck,
                lock_type=lock.lock_type,
                lock_attribute=lock.lock_value,
            )
    return clamp(total_cost, 0.0, 10.0)


# ====================================================================
# P50-ARCH-2: evaluate_deckbuilding_constraint（卡组建设约束综合评估）
# ====================================================================

def evaluate_deckbuilding_constraint(card: Card, deck: List[Card]) -> tuple:
    """
    P50-ARCH-2: 评估C的所有卡组建设层面约束，返回(综合成本, 可行性评级)。

    综合成本用于EFF分母和ACC修正。
    可行性评级来自DeckbuildingFeasibility枚举。

    返回: (constraint_cost: float, deckbuilding_feasibility: str)
    """
    from model.card import DeckbuildingFeasibility
    from scoring.icp import scope_driven_named_card_requirement

    constraint_cost = 0.0

    # 1. 提取SUMMON_RULE中需要的指定卡名
    required_cards: Set[str] = set()
    for eff in card.effects:
        if eff.trigger_condition != TriggerCondition.SUMMON_RULE:
            continue
        sr_text = eff.cost_text or ''
        # 从「」中提取卡名
        for name in re.findall(r'「([^」]+)」', sr_text):
            if name != card.name:
                required_cards.add(name)
        # 从cost scope中提取EXACT_NAME
        for cost in eff.costs:
            if cost.scope and cost.scope.scope_type == 'EXACT_NAME':
                if cost.scope.value != card.name:
                    required_cards.add(cost.scope.value)
            for sc in cost.scope_constraints:
                if sc.scope_type == 'EXACT_NAME' and sc.value != card.name:
                    required_cards.add(sc.value)

    # 2. 从named_references中提取效果依赖的指名卡
    for ref_name in card.named_references:
        if ref_name != card.name:
            required_cards.add(ref_name)

    # 3. 对每个必须投入的卡名评估
    for card_name in required_cards:
        count_in_D = sum(1 for c in deck if c.name == card_name)

        if count_in_D == 0:
            # 致命：D中无此卡→C完全不可用
            constraint_cost += 8.0
            continue

        # 卡位机会成本
        slot_cost = count_in_D * 0.5

        # 出场后永久损失风险：检查SUMMON_RULE成本中是否涉及"除外"该卡名
        for eff in card.effects:
            if eff.trigger_condition != TriggerCondition.SUMMON_RULE:
                continue
            if not eff.cost_text:
                continue
            if '除外' in eff.cost_text and card_name in eff.cost_text:
                if count_in_D == 1:
                    slot_cost += 1.5
                elif count_in_D == 2:
                    slot_cost += 0.5
                break

        constraint_cost += slot_cost

    # 4. 加上scope_driven_named_card_requirement的slot_cost
    scope_req = scope_driven_named_card_requirement(card, deck)
    constraint_cost += scope_req.get('slot_cost', 0.0)

    # 5. 加上自肃机会成本
    constraint_cost += _calculate_lock_opportunity_cost(card, deck) * 0.5

    # 6. 评级转换
    if constraint_cost >= 8.0:
        feasibility = DeckbuildingFeasibility.IMPOSSIBLE
    elif constraint_cost >= 3.0:
        feasibility = DeckbuildingFeasibility.HEAVILY_CONSTRAINED
    elif constraint_cost >= 1.0:
        feasibility = DeckbuildingFeasibility.MODERATELY_CONSTRAINED
    else:
        feasibility = DeckbuildingFeasibility.UNCONSTRAINED

    return constraint_cost, feasibility


# ====================================================================
# P50-ARCH-2: 卡组建设约束对ACC的修正
# ====================================================================

def apply_deckbuilding_constraint_to_ACC(card: Card, deck: List[Card], acc_base: float) -> float:
    """
    将卡组建设约束修正应用于ACC。

    spec:
    - ISD_slot_penalty = constraint_cost × 0.3（最高扣2.4分）
    - 若deckbuilding_feasibility == IMPOSSIBLE → ACC = 0（完全不可用）
    - 在EFF分母中：raw_cost += constraint_cost × 0.5（在EFF模块中处理）
    """
    constraint_cost, feasibility = evaluate_deckbuilding_constraint(card, deck)

    if feasibility == DeckbuildingFeasibility.IMPOSSIBLE:
        return 0.0

    isd_penalty = min(constraint_cost * 0.3, 2.4)
    return max(acc_base - isd_penalty, 0.0)
