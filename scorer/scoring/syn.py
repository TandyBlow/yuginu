"""
scoring/syn.py 角色分类 —— §5.5 精确实现
每个角色的判定条件、role_score 均严格对应框架文档。
"""

from model.card import Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect, CostAtom, CostEvent, ScopeCondition, TriggerConstraint, TargetType, TimingWord
from typing import Dict, List, Optional, Set, Tuple
from utils import clamp
import re


def classify_roles_full(card: Card, deck: List[Card]) -> List[str]:
    """R1~R22 精确角色分类 —— 逐条对应 §5.5"""
    roles: List[str] = []
    
    # 收集原子统计
    all_atoms = [a for e in card.effects for a in e.atoms]
    all_costs = [c for e in card.effects for c in e.costs]
    atom_types = {a.type for a in all_atoms if a.type}
    cost_types = {c.type for c in all_costs}
    
    has_negate = any(t and t.startswith("NEGATE") for t in atom_types)
    has_removal = any(t in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS") for t in atom_types)
    has_lock = any(t and t.startswith("LOCK") for t in atom_types)
    has_search = any(t and (t.startswith("SEARCH") or t == "SELECT_ADD_TO_HAND") for t in atom_types)
    has_recover = any(t and t.startswith("RECOVER") for t in atom_types)
    has_ss_self = any(t in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_PENDULUM_ZONE") for t in atom_types)
    has_ss_deck = any(t == "SS_FROM_DECK" for t in atom_types)
    has_atk_gain = any(t and t.startswith("ATK_GAIN") for t in atom_types)
    has_def_gain = any(t and t.startswith("DEF_GAIN") for t in atom_types)
    has_protect = any(t and ("IMMUNE" in t or t.startswith("DESTROY_SUBSTITUTE") or "UNAFFECTED" in t) for t in atom_types)
    has_destroy_sub = any(t and t.startswith("DESTROY_SUBSTITUTE") for t in atom_types)
    
    # Quick Effect / SS2检测
    has_quick = any(e.spell_speed >= 2 for e in card.effects)
    has_quick_effect = any(e.is_quick_effect for e in card.effects)
    is_trap = card.card_type == CardType.TRAP
    
    # ICP估算（用于Garnet判定）
    icp_raw = sum(abs(a.base_value) for a in all_atoms if a.type and a.base_value != 0.0)
    
    # ============ R1: Starter ============
    # §5.5 R1: SS_FROM_DECK ≥ 1, OR (SEARCH ≥ 1 AND SS_SELF ≥ 1)
    if has_ss_deck:
        roles.append("Starter")
    elif has_search and has_ss_self:
        roles.append("Starter")
    # 魔法/陷阱卡能特召怪兽也是Starter
    elif card.card_type.name in ("SPELL", "TRAP") and any(t and t.startswith("SS_") for t in atom_types):
        roles.append("Starter")
    
    # ============ R2: Extender ============
    # §5.5 R2: SS_SELF_FROM_HAND/GY/BANISH/PENDULUM_ZONE/HAND_GY
    if has_ss_self:
        roles.append("Extender")
    
    # ============ R3: Searcher ============
    # §5.5 R3: SEARCH_DECK ≥ 1 (any type)
    if has_search:
        roles.append("Searcher")
    
    # ============ R4: EndBoard ============
    # §5.5 R4: (Quick Effect OR spell_speed ≥ 2 OR trap) AND (NEGATE ≥ 1 OR REMOVAL ≥ 1 OR LOCK ≥ 1)
    # OR passive protection covering others
    # OR PASSIVE + LOCK = Floodgate
    is_endboard = False
    if (has_quick or has_quick_effect or is_trap) and (has_negate or has_removal or has_lock):
        is_endboard = True
    # PASSIVE + LOCK = Floodgate → EndBoard（软终端判定移至_calc_role_score）
    for e in card.effects:
        if e.trigger_condition == TriggerCondition.PASSIVE:
            for a in e.atoms:
                if a.type and a.type.startswith("LOCK"):
                    is_endboard = True
    # 陷阱卡天然对方回合可用
    if is_trap and (has_negate or has_removal):
        is_endboard = True
    if is_endboard:
        roles.append("EndBoard")
    
    # ============ R5: Handtrap ============
    # §5.5 R5: spell_speed ≥ 2 AND condition_text/cost_text含"从手卡" AND (NEGATE ≥ 1 OR REMOVAL ≥ 1)
    is_handtrap = False
    for e in card.effects:
        if e.spell_speed >= 2:
            full_cond = e.condition_text + e.cost_text  # cost_text中常含"从手卡把这张卡丢弃"
            if "从手卡" in full_cond:
                if has_negate or has_removal:
                    is_handtrap = True
    if is_handtrap and card.card_type == CardType.MONSTER:
        roles.append("Handtrap")
    
    # ============ R6: Recovery ============
    # §5.5 R6: RECOVER ≥ 1 or SS_SELF_FROM_GY/BANISH ≥ 1
    has_gy_ss = any(t in ("SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH", "SS_SELF_FROM_HAND_GY") for t in atom_types)
    if has_recover or has_gy_ss:
        roles.append("Recovery")
    
    # ============ R7: BoardBreaker ============
    # §5.5 R7: REMOVAL ≥ 2, OR (REMOVAL ≥ 1 AND non-targeting AND "全部"), OR (REMOVAL ≥ 1 AND scope泛用单点)
    removal_count = sum(a.quantity for a in all_atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"))
    has_mass = any(a.type in ("DESTROY_MASS", "BOUNCE_MASS") for a in all_atoms)
    has_non_target = any(hasattr(e, 'targets_how') and e.targets_how.name == "NON_OBJECT" for e in card.effects)
    # 检查 scope 中是否包含 ANY_CARD（场上任意1张，泛用单点去除）
    has_any_card_scope = any(
        any(s.scope_type in ("ANY_CARD", "ANY_MONSTER") for s in sg)
        for e in card.effects for a in e.atoms if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY")
        for sg in (a.scopes_groups or [])
    )
    if removal_count >= 2 or has_mass:
        roles.append("BoardBreaker")
    elif has_removal and has_non_target and has_mass:
        roles.append("BoardBreaker")
    elif has_removal and has_any_card_scope:
        roles.append("BoardBreaker")
    
    # ============ R8: Garnet ============
    # §5.5 R8: D中≥2张其他卡精确卡名引用 AND ICP < 2.0 AND 无自跳
    named_ref_count = sum(1 for other in deck if other.name != card.name and card.name in other.named_references)
    if named_ref_count >= 2 and icp_raw < 2.0 and not has_ss_self:
        roles.append("Garnet")
    
    # ============ R9: Buffer ============
    # §5.5 R9: ATK_GAIN ≥ 1 OR DEF_GAIN ≥ 1
    # 注意：若C已被归类为其他角色（R1~R8）→优先保留已有角色，Buffer仅用于未被R1~R8覆盖的卡
    if (has_atk_gain or has_def_gain) and not any(r in roles for r in ("Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker", "Garnet")):
        roles.append("Buffer")
    
    # ============ R10: Utility ============
    # §5.5 R10: 有正面原子但不在R1-R9中
    if not roles and any(a.base_value > 0 for a in all_atoms):
        roles.append("Utility")
    
    # ============ R11: Beatstick ============
    # §5.5 R11: ATK ≥ 2500 AND no NEGATE AND no SS≥2 REMOVAL AND R1-R8 false
    if card.card_type == CardType.MONSTER and card.atk and card.atk >= 2500:
        if not has_negate and not (has_removal and has_quick):
            if not any(r in roles for r in ("Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker", "Garnet")):
                roles.append("Beatstick")
    
    # ============ R12: GrudgeFloater ============
    # §5.5 R12: trigger ∈ {ON_SENT_TO_GY, FLOAT_SENT_TO_GY, AUTO_APPLY_FLAG_THEN_TRIGGER}
    #           AND has SEARCH/SS/RECOVER (非自身特召) AND not R5(Handtrap) or R4(EndBoard)
    for e in card.effects:
        tc = e.trigger_condition
        if tc in (TriggerCondition.ON_SENT_TO_GY, TriggerCondition.FLOAT_SENT_TO_GY, TriggerCondition.AUTO_APPLY_FLAG_THEN_TRIGGER):
            # 非自身特召：排除 SS_SELF_* 类型原子
            has_resource = any(
                a.type and (
                    a.type.startswith("SEARCH") or
                    a.type.startswith("RECOVER") or
                    (a.type.startswith("SS_") and "SELF" not in a.type)
                )
                for a in e.atoms
            )
            if has_resource and "Handtrap" not in roles and "EndBoard" not in roles:
                roles.append("GrudgeFloater")
                break

    
    # ============ R13: ScaleProvider ============
    # §5.5 R13: PENDULUM AND (scale ≤ 2 OR scale ≥ 7)
    if card.pendulum_scale is not None:
        if card.pendulum_scale <= 2 or card.pendulum_scale >= 7:
            roles.append("ScaleProvider")
    
    # ============ R14: TunerProvider ============
    # §5.5 R14: is_tuner AND level can combo with D（能凑出至少1个合法同调等级）
    if card.is_tuner and card.level is not None:
        # 检查 D 中非调整怪兽的等级能否与 C.level 凑出合法同调等级
        can_synchro = False
        for other in deck:
            if other.name == card.name:
                continue
            if other.card_type == CardType.MONSTER and not other.is_tuner and other.level is not None:
                # 同调召唤要求：调整 + 非调整 × N，总星级 = 同调怪兽星级
                # 只要调整 + 非调整的级数 ≤ 12（同调怪兽最大星级）即可认为可凑出
                if card.level + other.level <= 12:
                    can_synchro = True
                    break
        if can_synchro:
            roles.append("TunerProvider")
    
    # ============ R15: MillTrigger ============
    # §5.5 R15: MILL atom (source_locations含DECK) AND can trigger D中ON_SENT_TO_GY/ON_DESTROYED
    has_mill = any(
        a.type and a.type.startswith("MILL")
        and ("DECK" in {loc.upper() for loc in a.source_locations} if a.source_locations else True)
        for a in all_atoms
    )
    if has_mill:
        # 检查该 MILL 可触发 D 中 ≥ 1 张卡的 ON_SENT_TO_GY 或 ON_DESTROYED 效果
        can_trigger_D = False
        for other in deck:
            if other.name == card.name:
                continue
            for o_eff in other.effects:
                if o_eff.trigger_condition in (
                    TriggerCondition.ON_SENT_TO_GY,
                    TriggerCondition.ON_DESTROYED,
                    TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                    TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                    TriggerCondition.ON_SENT_TO_GY_BY_OWN,
                ):
                    can_trigger_D = True
                    break
            if can_trigger_D:
                break
        if can_trigger_D:
            roles.append("MillTrigger")
    
    # ============ R16: BattlePositionChanger ============
    # §5.5 R16: BATTLE_POSITION_CHANGE atom（任何子类型）且价值 ≥ 0.8
    has_pos_change = any(
        a.type in ("CHANGE_BATTLE_POSITION", "BATTLE_POSITION_CHANGE") and abs(a.base_value) >= 0.8
        for a in all_atoms
    )
    if has_pos_change:
        roles.append("BattlePositionChanger")
    
    # ============ R17: FusionPayout ============
    # §5.5 R17: FUSION + ON_FUSION_SUMMON + 2+ types of output
    if card.monster_type and card.monster_type.name == "FUSION":
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.ON_FUSION_SUMMON:
                payout_types = set()
                for a in e.atoms:
                    at = a.type or ""
                    if at.startswith("LP_DAMAGE"): payout_types.add("burn")
                    if at in ("DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY"): payout_types.add("removal")
                    if at.startswith("SEARCH") or at.startswith("DRAW"): payout_types.add("search")
                    if at.startswith("SS_"): payout_types.add("summon")
                    if at.startswith("RECOVER"): payout_types.add("recover")
                if len(payout_types) >= 2:
                    roles.append("FusionPayout")
                    break
    
    # ============ R18: LinkClimber ============
    # §5.5 R18: LINK + link_rating ≤ 3 + (ON_LINK_SUMMON + REMOVAL/SEARCH)
    # 两种并列条件：
    #   a. 素材转化+去除：ON_LINK_SUMMON + REMOVAL ≥ 1 + specificity ≥ 0.4（素材要求不苛刻）
    #   b. 素材转化+资源：ON_LINK_SUMMON + DRAW/SEARCH/RECOVER ≥ 1
    _lc_removal_types = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"}
    if card.monster_type and card.monster_type.name == "LINK" and card.link_rating and card.link_rating <= 3:
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.ON_LINK_SUMMON:
                # 条件a：去除 + 素材要求不苛刻（specificity ≥ 0.4）
                has_removal_lc = any(a.type in _lc_removal_types for a in e.atoms)
                spec_ok = False
                try:
                    spec_ok = card.material_specificity >= 0.4
                except Exception:
                    spec_ok = True  # 无法获取specificity时不阻断
                cond_a = has_removal_lc and spec_ok
                # 条件b：DRAW/SEARCH/RECOVER ≥ 1
                cond_b = any(a.type and (a.type.startswith("SEARCH") or a.type.startswith("DRAW") or a.type.startswith("RECOVER")) for a in e.atoms)
                if cond_a or cond_b:
                    roles.append("LinkClimber")
                    break
    
    # ============ R19: TributeFodder ============
    # §5.5 祭品提供件：TRIBUTE_SUBSTITUTE_DOUBLE
    if any(a.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for a in all_atoms):
        roles.append("TributeFodder")
    
    # ============ R20: GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）============
    # §5.5 R20: 核心价值在于无特殊效果但等级/种族/属性适合作为D中其他怪兽的素材
    # 判定条件（spec §5.5 R20）：
    # 1. C 无任何正面效果原子（或仅 BATTLE_STAT_VALUE）
    # 2. C.card_type == MONSTER
    # 3. C 的等级/种族/属性组合在 D 中有至少1张卡可将C用作素材（scoring层check）
    if card.card_type.name == "MONSTER":
        # 条件1：仅BATTLE_STAT_VALUE原子或无正面效果原子
        has_only_battle_stat_or_empty = True
        for a in all_atoms:
            if a.type and a.type != "BATTLE_STAT_VALUE":
                has_only_battle_stat_or_empty = False
                break
        if has_only_battle_stat_or_empty:
            # 条件2已满足（card_type == MONSTER）
            # 排除已被core角色覆盖的卡（Starter/Extender/Searcher等已有atomic处理）
            if "Starter" not in roles and "Extender" not in roles and "Searcher" not in roles:
                roles.append("GenericMaterialFodder")
    
    # ============ 原有补充角色 (P22之前已存在的) ============
    if card.trap_type and card.trap_type.name == "COUNTER":
        roles.append("CounterTrap")
    if has_removal and card.card_type.name == "SPELL":
        roles.append("SpellRemoval")
    
    # ============ R21: SacrificeOutlet (P52-FIX-6) ============
    has_sacrifice_cost = any(c.type in ("COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY", "COST_DESTROY_OWN", "COST_TRIBUTE") for c in all_costs)
    if has_sacrifice_cost and icp_raw < 1.0:
        # D中≥2张卡可被cost事件触发
        cost_events = {"ON_SENT_TO_GY", "ON_DESTROYED", "ON_TRIBUTED", "ON_BANISHED"}
        triggerable_count = sum(1 for other in deck if other.name != card.name
                               for o_eff in other.effects
                               if o_eff.trigger_condition.name in cost_events)
        if triggerable_count >= 2:
            roles.append("SacrificeOutlet")
    
    # ============ R22: SelfSacrificingProtector (P57-FIX-4) ============
    has_protect_others = any(
        a.type and ("NEGATE" in a.type or a.type.startswith("DESTROY_SUBSTITUTE")) and a.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL")
        for a in all_atoms
    )
    has_self_sacrifice = any(
        a.self_destruct_consequence for a in all_atoms
    ) or any(c.type in ("COST_DESTROY_SELF", "COST_TRIBUTE_SELF") for c in all_costs)
    if has_protect_others and has_self_sacrifice:
        roles.append("SelfSacrificingProtector")
    
    # ============ 去重 ============
    return list(set(roles))

# ===== 以下为 syn.py 原有函数（保留） =====

def calculate_syn(card, deck, icp_scores=None, combo_paths=None, card_db=None):
    """计算D3 SYN (0~10)"""
    if icp_scores is None:
        icp_scores = {}

    ti = _calc_ti(card, deck)
    to = _calc_to(card, deck)
    ns = _calc_ns(card, deck)
    role_score = _calc_role_score(card, deck)
    raw_trait_syn = _calc_trait_synergy(card, deck, card_db=card_db)
    # P51-ARCH-5: 字段协同不对称修正
    asymmetry_mult = calculate_synergy_asymmetry(card, deck)
    trait_synergy = raw_trait_syn * asymmetry_mult
    cost_bonus = _calc_cost_synergy_bonus(card, deck)
    pendulum_scale_bonus = _calc_pendulum_scale_synergy(card, deck)

    # P54-ARCH-1: 元效果协同（§2.3.2.5→§5.10 meta_effect_synergy）
    # C的元效果赋予X属性→X的价值提升反映为C→X的TO（触发出）贡献
    from scoring.icp import _calc_meta_effect_synergy
    meta_synergy_bonus = _calc_meta_effect_synergy(card, deck)

    from synergy.causal_chain import calculate_chain_bonus
    chain_bonus = calculate_chain_bonus(card, deck, max_depth=3)

    combo_bonus = 0.0
    if combo_paths:
        from synergy.combo_search import combo_bonus_for_card
        # combo_paths is a ComboSearchResult object
        combo_bonus = combo_bonus_for_card(card.name, combo_paths)

    # P28-ISSUE-5: 链接箭头自我利用自协同 bonus（§5.7 SYN聚合公式）
    # 若 card 是链接怪兽且有 link_arrows，且某个 Effect 使用了 SPATIAL=LINKED_ZONE
    # → 该效果利用了 card 自己创造的链接区域，形成"自协同"（self synergy）
    self_link_zone_synergy = 0.0
    if card.monster_type == MonsterType.LINK and card.link_arrows:
        for eff in card.effects:
            # 每效果最多 +0.2（§5.7 spec：上限 0.2，避免多效果重复叠加过高）
            eff_bonus = 0.0
            for atom in eff.atoms:
                if atom.scopes_groups:
                    has_linked_zone = any(
                        sc.scope_type == "SPATIAL" and sc.value == "LINKED_ZONE"
                        for sg in atom.scopes_groups
                        for sc in sg
                    )
                    if has_linked_zone:
                        arrow_count = len(card.link_arrows)
                        eff_bonus += 0.2 * min(arrow_count / 3.0, 1.0)
            self_link_zone_synergy += min(eff_bonus, 0.2)  # per-effect cap at 0.2

    # === §5.7 SYN聚合公式：TI/TO/NS归一化到[0,3] ===
    from utils import normalize_to_range
    all_ti_scores = [_calc_ti(c, deck) for c in deck if c.name != card.name]
    all_to_scores = [_calc_to(c, deck) for c in deck if c.name != card.name]
    all_ns_scores = [_calc_ns(c, deck) for c in deck if c.name != card.name]
    ti_norm = normalize_to_range(ti, all_ti_scores, 0, 3)
    to_norm = normalize_to_range(to, all_to_scores, 0, 3)
    ns_norm = normalize_to_range(ns, all_ns_scores, 0, 3)

    # TI/TO 是真正的效果级协同（不依赖字段标签），应占主导权重
    # trait_synergy 降权——字段相同≠能配合，字段不同≠不能配合
    syn = (
        ti_norm * 2.5 + to_norm * 2.5 - ns_norm       # TI/TO主导 (曾为1.0x)
        + role_score * 0.3
        + trait_synergy * 0.8                             # 字段匹配置信度降权 (曾为2.0x)
        + cost_bonus
        + chain_bonus
        + combo_bonus
        + pendulum_scale_bonus
        + meta_synergy_bonus
        + self_link_zone_synergy
    )
    syn = _sigmoid_scale(syn)
    return round(clamp(syn, 0, 10), 1)


def _sigmoid_scale(x):
    import math
    # raw SYN 实测范围 ~7–20，均值 ~13
    # mid=11, k=0.3: x=7→2.3, x=11→5.0, x=15→7.7, x=20→9.4
    mid, k = 11.0, 0.3
    return 10.0 / (1.0 + math.exp(-k * (x - mid)))


def _calc_ti(card, deck):
    """TI_score：C的效果产出触发D中其他卡的触发条件（spec §2.4.2 公式）

    TI_score = Σ trigger_value × trigger_prob × timing_modifier × discount
    遍历D中每张X（X≠C）的每个触发条件，检查C的原子效果是否能触发X的条件。
    使用 atom_matches_trigger、get_effect_value、get_trigger_probability、TI_TIMING_MODIFIER。
    """
    from probability_tables import TI_TIMING_MODIFIER

    score = 0.0
    for other in deck:
        if other.name == card.name:
            continue
        for x_eff in other.effects:
            # §2.4.3: AlternativeTrigger各子选项分别作为独立事件入口
            if x_eff.alternative_trigger:
                tc_names = [opt.trigger_condition for opt in x_eff.alternative_trigger.triggers]
            else:
                tc_name = x_eff.trigger_condition.name if hasattr(x_eff.trigger_condition, 'name') else ""
                tc_names = [tc_name]
            for tc_name in tc_names:
                if not tc_name:
                    continue
                # 跳过非触发类型条件（主动效果、永续效果、召唤规则等不被其他卡触发）
                # ON_SUMMON 是合法的被动触发——任何召唤行为都能触发→不应跳过
                # ON_ANY 也是合法触发——COUNTER_PLACE等通用事件→不应跳过
                if tc_name in {"IGNITION", "IGNITION_FROM_HAND", "IGNITION_FROM_PENDULUM_ZONE",
                               "PASSIVE", "PASSIVE_SUBSTITUTE", "PENDULUM_SCALE_PASSIVE",
                               "UNKNOWN", "SUMMON_RULE",
                               "ON_ACTIVATION_CONDITIONAL",
                               "CONDITIONAL_IGNITION_FROM_HAND",
                               "CONDITIONAL_IGNITION_FROM_GY", "CONDITIONAL_IGNITION_FROM_HAND_GY",
                               "CONDITIONAL_IGNITION_FROM_BANISH",
                               "CONDITIONAL_IGNITION_FROM_PENDULUM_ZONE"}:
                    continue
                for c_eff in card.effects:
                    for atom in c_eff.atoms:
                        if not atom.type:
                            continue
                        is_match, discount = atom_matches_trigger(
                            atom.type,
                            tc_name,
                            atom_scopes=atom.scopes_groups,
                            trigger_scopes=x_eff.trigger_constraint if hasattr(x_eff, 'trigger_constraint') else None,
                            destroyed_card_type=getattr(atom, 'destroyed_card_type', ''),
                            atom_source_locations=getattr(atom, 'source_locations', None)
                        )
                        if not is_match:
                            continue
                        # §2.4.2 TRIGGER_SOURCE_SCOPE: X的触发条件限定触发源scope→C须满足
                        tc = getattr(x_eff, 'trigger_constraint', None)
                        if tc and getattr(tc, 'constraint_type', '') == 'TRIGGER_SOURCE_SCOPE' and tc.scope:
                            if not _trigger_source_scope_matches(card, tc.scope):
                                continue
                        # trigger_value = 该触发效果的ICP价值（spec：get_effect_value(X, matched_effect)）
                        trigger_value = get_effect_value(other, x_eff)
                        # trigger_prob = 触发概率（基于C的效果性质）
                        trigger_prob = get_trigger_probability(atom.type, c_eff)
                        # timing_modifier: 场合→1.0, 时→0.6
                        tw = x_eff.timing_word.name if hasattr(x_eff.timing_word, 'name') else ''
                        timing_mod = TI_TIMING_MODIFIER.get(tw, 0.8)
                        # spec公式：TI_score += trigger_value × trigger_prob × timing_modifier
                        score += trigger_value * trigger_prob * timing_mod * discount
    # 按卡组大小归一化：每张其他卡的平均 TI 贡献 × 10
    n_others = max(len(deck) - 1, 1)
    return min(score / n_others * 8.0, 15.0)


def _calc_to(card, deck):
    score = 0.0
    from registry.atom_catalog import ATOM_TO_EVENTS
    for eff in card.effects:
        for atom in eff.atoms:
            at = atom.type or ""
            # §2.6 is_mandatory 对 TI 匹配的影响：
            # is_mandatory=True 的原子触发概率 = 1.0；False = 0.8
            trigger_prob = 1.0 if eff.is_mandatory else 0.8
            for other in deck:
                if other.name == card.name: continue
                for o_eff in other.effects:
                    # §2.4.3: AlternativeTrigger各子选项分别作为独立事件入口
                    if o_eff.alternative_trigger:
                        tc_names = [opt.trigger_condition for opt in o_eff.alternative_trigger.triggers]
                    else:
                        tc_names = [o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""]
                    for tc_name in tc_names:
                        if _atom_produces_event(at, tc_name):
                            if _card_in_atom_scope(other, atom):
                                spec = _get_atom_scope_specificity(atom)
                                score += 0.3 * spec * trigger_prob
                                if card.archetypes & other.archetypes: score += 0.2
                                if _get_atom_scope_specificity(atom) < 0.3:
                                    score = min(score, score - 0.35 + min(0.35, 0.35 * 3))
                                break
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.PASSIVE:
            for atom in eff.atoms:
                at = atom.type or ""
                if ("IMMUNE" in at or at.startswith("DESTROY_SUBSTITUTE")) and atom.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    beneficiaries = sum(1 for other in deck if other.name != card.name and _card_in_atom_scope(other, atom))
                    prot_value = 0.35 if "IMMUNE" in at else 0.25
                    score += min(beneficiaries * prot_value, 2.0)
                    field_count = sum(1 for other in deck if other.name != card.name and card.archetypes & other.archetypes and _card_in_atom_scope(other, atom))
                    score += min(field_count * 0.15, 0.6)

    # === 双向检测：X 的装备操作能否触发 C 的 ON_EQUIPPED ===
    # 反向TO：X的效果包含装备原子（EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER），
    # 且C有ON_EQUIPPED触发条件时，C可从X的装备操作中受益
    for other in deck:
        if other.name == card.name:
            continue
        for x_eff in other.effects:
            for x_atom in x_eff.atoms:
                if x_atom.type in ("EQUIP_FROM_FIELD_TO_SELF", "EQUIP_TRANSFER"):
                    for c_eff in card.effects:
                        tc_name = c_eff.trigger_condition.name if hasattr(c_eff.trigger_condition, 'name') else ""
                        if tc_name == "ON_EQUIPPED":
                            score += 0.5
                            break

    # === 自我检索闭环检测（P20修复） ===
    # 若C有效果检索自身同名卡（SEARCH + is_self_search=True），
    # 且D中C的数量≥2，则形成自维持闭环
    for c_eff in card.effects:
        for atom in c_eff.atoms:
            if atom.type and atom.type.startswith("SEARCH") and atom.is_self_search:
                copies_in_D = sum(1 for c2 in deck if c2.name == card.name)
                if copies_in_D >= 2:
                    loop_value = atom.base_value * (copies_in_D - 1) * 0.15
                    score += min(loop_value, atom.base_value)

    # === §5.3 P-新: X 特召覆盖到 C → C 被省下的出场成本 ===
    # 设计 §5.3：X 的 atom 是"召唤别卡"的 SS（排除 SS_SELF_* / SS_TOKEN，它们不是把 C 召出来），
    # 且其 scope 命中 C → C 被 X 召出来替 C 省下了 C 自己的出场成本。
    # 量化代理：C 的出场难度 = max(0, 10 − C.ISD)。ISD 是"出场易度"语义（越高越易出场），
    # 取反义得到"被特召省下的成本"（通常怪兽≈0、难出终端≈6+），承载"同来源不同目标价值不同"的差异。
    # source 位置仅作二级修正（来源可达性），主值交给 C 的出场难度。
    _SS_OTHER_TYPES = ("SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_BANISH",
                       "SS_FROM_HAND", "SS_FROM_EXTRA_DECK")
    _SOURCE_RARITY = {"DECK": 1.0, "HAND": 1.0, "EXTRA_DECK": 0.9,
                      "GY": 0.7, "BANISH": 0.7, "FIELD": 0.5}
    if card.card_type and card.card_type.name == "MONSTER":
        try:
            from scoring.acc import _calculate_isd
            c_isd = _calculate_isd(card, deck)
        except Exception:
            c_isd = 10.0
        c_difficulty = max(0.0, 10.0 - c_isd)
        if c_difficulty > 0.0:
            for other in deck:
                if other.name == card.name:
                    continue
                for x_eff in other.effects:
                    for x_atom in x_eff.atoms:
                        if x_atom.type not in _SS_OTHER_TYPES:
                            continue
                        if not _card_in_atom_scope(card, x_atom):
                            continue
                        locs = x_atom.source_locations
                        if locs:
                            loc_rarity = max(_SOURCE_RARITY.get(str(l).upper(), 0.5) for l in locs)
                        else:
                            loc_rarity = 0.5
                        score += c_difficulty * loc_rarity * 1.0

    # === X清除对手场面为C创造安全出场环境 ===
    removal_types = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"}
    for other in deck:
        if other.name == card.name:
            continue
        for x_eff in other.effects:
            has_removal = any(a.type in removal_types for a in x_eff.atoms)
            if not has_removal:
                continue
            # X清除阻抗后，C的通召更安全
            if card.requires_normal_summon:
                score += 0.5
                break
        else:
            continue
        # 已处理过此X，跳出外层
        continue
    # 额外卡组怪兽 + ISD < 6 → 素材更安全出场加权
    ed_types = {"FUSION", "SYNCHRO", "XYZ", "LINK"}
    if card.monster_type and card.monster_type.name in ed_types:
        from scoring.acc import _calculate_isd
        card_isd = _calculate_isd(card, deck)
        if card_isd < 6.0:
            for other in deck:
                if other.name == card.name:
                    continue
                for x_eff in other.effects:
                    if any(a.type in removal_types for a in x_eff.atoms):
                        score += 0.3
                        break

    # === 间接资源路径（二层递推） ===
    # X回收魔陷 → 魔陷帮助其他怪兽 → 其他怪兽帮助C
    for other in deck:
        if other.name == card.name:
            continue
        for x_eff in other.effects:
            for x_atom in x_eff.atoms:
                if x_atom.type and x_atom.type.startswith("RECOVER"):
                    # 检查scope是否匹配魔陷
                    scope_matches_st = False
                    scope_matches_tuner = False
                    if x_atom.scopes_groups:
                        for scopes in x_atom.scopes_groups:
                            for scope in scopes:
                                if scope.scope_type == "CARD_TYPE" and scope.value in ("SPELL", "TRAP", "魔法·陷阱卡"):
                                    scope_matches_st = True
                                if scope.scope_type == "ABILITY" and scope.value == "TUNER":
                                    scope_matches_tuner = True
                    # RECOVER 魔法·陷阱卡 → 第一层Y检查
                    if scope_matches_st:
                        for Y in deck:
                            if Y.name in (card.name, other.name):
                                continue
                            if Y.effects:
                                score += 0.3  # 第一层间接路径
                                # 第二层Z
                                for Z in deck:
                                    if Z.name in (card.name, other.name, Y.name):
                                        continue
                                    if Z.effects:
                                        score += 0.1  # 二层间接路径
                                        break
                    # RECOVER 调整怪兽 → 调谐价值
                    if scope_matches_tuner:
                        score += 0.3  # 第一层：回收调整帮助同调召唤
                        # 第二层：统计D中可被此调整参与召唤的同调怪兽
                        for synchro in deck:
                            if synchro.name == card.name:
                                continue
                            if synchro.monster_type and synchro.monster_type.name == "SYNCHRO":
                                synchro_icp = sum(
                                    abs(a.base_value)
                                    for syn_eff in synchro.effects
                                    for a in syn_eff.atoms
                                    if a.type and a.base_value != 0.0
                                )
                                score += min(synchro_icp, 5.0) * 0.05

    # P28: USE_RESTRICTION TO折扣——限制素材路径降级素材中转价值
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.USE_RESTRICTION:
            text = eff.effect_text
            if any(kw in text for kw in ['同调素材', '融合素材', '超量素材', '链接素材', 'XYZ素材',
                                          '同调召唤', '融合召唤', '超量召唤', '链接召唤', '连接召唤']):
                score *= 0.7  # TO贡献降低30%
                break
    n_others = max(len(deck) - 1, 1)
    return min(score / n_others * 8.0, 15.0)


def _atom_produces_event(atom_type, trigger_name):
    from registry.atom_catalog import ATOM_TO_EVENTS
    events = ATOM_TO_EVENTS.get(atom_type, [])
    return trigger_name in events


def _scope_matches(atom, target_card):
    if not atom.scopes_groups: return True
    for scopes in atom.scopes_groups:
        for scope in scopes:
            if _scope_condition_matches_card(scope, target_card):
                return True
    return False


def _scope_condition_matches_card(scope, target_card):
    """单个 ScopeCondition 是否匹配 target_card（§2.4.2 TRIGGER_SOURCE_SCOPE 复用）。"""
    st = scope.scope_type if hasattr(scope, 'scope_type') else ""
    sv = scope.value if hasattr(scope, 'value') else ""
    op = getattr(scope, 'operator', 'EQ')
    if st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD"):
        hit = sv in target_card.archetypes
    elif st == "RACE":
        hit = sv == target_card.race
    elif st == "ATTRIBUTE":
        if not sv:  # P69522668-FIX: empty value = dynamic attribute qualifier (e.g. "相同属性"), match any
            hit = True
        else:
            hit = sv == target_card.attribute
    elif st == "EXACT_NAME":
        hit = sv == target_card.name
    elif st == "MONSTER_CARD_TYPE_SINGLE" and target_card.monster_type:
        tm = {'RITUAL':'RITUAL','FUSION':'FUSION','SYNCHRO':'SYNCHRO','XYZ':'XYZ','LINK':'LINK','PENDULUM':'PENDULUM','NORMAL':'NORMAL'}
        hit = sv == tm.get(target_card.monster_type.name, '')
    elif st == "ABILITY":
        am = {'SPIRIT':target_card.is_spirit or target_card.inferred_spirit,'TUNER':target_card.is_tuner,'GEMINI':target_card.is_gemini,'FLIP':target_card.is_flip,'TOON':target_card.is_toon,'UNION':target_card.is_union}
        hit = bool(am.get(sv, False))
    elif st == "SELF_ONLY":
        hit = sv == target_card.name
    else:
        return False
    return (not hit) if op == "NEQ" else hit


def _trigger_source_scope_matches(card, scope):
    """§2.4.2 TRIGGER_SOURCE_SCOPE：触发源scope是否匹配C自身属性。"""
    return _scope_condition_matches_card(scope, card)


def _card_in_atom_scope(card, atom):
    if not atom.scopes_groups: return True
    return _scope_matches(atom, card)


def _get_atom_scope_specificity(atom):
    if not atom.scopes_groups: return 0.15
    best = 0.3
    for scopes in atom.scopes_groups:
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else ""
            if st == "EXACT_NAME": best = max(best, 1.5)
            elif st in ("ARCHETYPE", "ARCHETYPE_MONSTER", "ARCHETYPE_CARD"): best = max(best, 1.0)
            elif st in ("RACE", "ATTRIBUTE", "MONSTER_CARD_TYPE_SINGLE", "ABILITY"): best = max(best, 0.8)
            elif st == "SELF_ONLY": best = max(best, 0.7)
    return best


def _calc_ns(card, deck):
    """§5.4 负协同（Negative Synergy, NS）
    精确对应spec公式：
      - 通召权冲突：+1.0（两者争夺同一次通召权）
      - 自肃冲突：+2.0（C的自肃封锁了X的核心效果）
      - 资源冲突：+1.5（C和X竞争同一类资源）
    """
    ns = 0.0
    # 检查C是否需要通常召唤
    c_needs_ns = getattr(card, 'requires_normal_summon', True)
    # 收集C的自肃（LOCK原子）
    c_locks = []
    for eff in card.effects:
        for atom in eff.atoms:
            if atom.type and atom.type.startswith("LOCK"):
                c_locks.append(atom.type)

    for other in deck:
        if other.name == card.name:
            continue

        # 通召权冲突
        other_needs_ns = getattr(other, 'requires_normal_summon', True)
        if c_needs_ns and other_needs_ns:
            ns += 1.0  # 两者争夺同一次通召权

        # 自肃冲突：C的LOCK封锁了X的核心效果
        if c_locks:
            for o_eff in other.effects:
                for o_atom in o_eff.atoms:
                    if o_atom.type and o_atom.type.startswith("SS_") and any(
                        lock_type in ("LOCK_SS_FROM_DECK", "LOCK_SS_FROM_EXTRA", "LOCK_SS_FROM_GY", "LOCK_NO_SS_AT_ALL", "LOCK_SEARCH_DECK")
                        for lock_type in c_locks
                    ):
                        ns += 2.0  # C的自肃封锁了X的核心效果
                        break
                else:
                    continue
                break

        # 资源冲突：C和X竞争同一类资源
        # （简化检测：双方都需要除外/送墓/丢弃同类资源）
        c_resources = set()
        for eff in card.effects:
            for cost in eff.costs:
                if "BANISH" in cost.type:
                    c_resources.add("BANISH")
                if "SEND_TO_GY" in cost.type or "DISCARD" in cost.type:
                    c_resources.add("GY")
                if "TRIBUTE" in cost.type:
                    c_resources.add("TRIBUTE")
        o_resources = set()
        for eff in other.effects:
            for cost in eff.costs:
                if "BANISH" in cost.type:
                    o_resources.add("BANISH")
                if "SEND_TO_GY" in cost.type or "DISCARD" in cost.type:
                    o_resources.add("GY")
                if "TRIBUTE" in cost.type:
                    o_resources.add("TRIBUTE")
        if c_resources & o_resources:
            ns += 1.5  # 资源竞争

    return ns


# ===== 角色质量评估函数（§5.5 P20修复） =====
# 当角色计数溢出时，仍保留最低质量保底，防止独特能力被完全忽略
# 每个角色的"溢出"分支不再返回 0，而是返回 quality_bonus（最低 0.15 × base_bonus）

def _count_cards_with_role(deck: List[Card], role: str, exclude_name: str = "") -> int:
    """统计 D 中（不含排除卡）拥有指定角色的卡数"""
    count = 0
    for c in deck:
        if c.name == exclude_name:
            continue
        c_roles = classify_roles_full(c, deck)
        if role in c_roles:
            count += 1
    return count


def count_cards_with_role(deck: List[Card], role: str, exclude_name: str = "") -> int:
    """统计 D 中（不含排除卡）拥有指定角色的卡数（公开别名）"""
    return _count_cards_with_role(deck, role, exclude_name)


def count_synchro_in_D(deck: List[Card]) -> int:
    """§5.5 R14: 统计 D 中同调怪兽的数量"""
    return sum(1 for c in deck if c.monster_type and c.monster_type.name == "SYNCHRO")


def count_cards_triggered_by_mill(deck: List[Card], mill_card: Card) -> int:
    """§5.5 R15: 统计 D 中可以被 mill_card 的堆墓（MILL）效果触发的卡的数量"""
    has_mill = any(
        a.type and a.type.startswith("MILL")
        for e in mill_card.effects
        for a in e.atoms
    )
    if not has_mill:
        return 0
    count = 0
    for other in deck:
        if other.name == mill_card.name:
            continue
        for o_eff in other.effects:
            if o_eff.trigger_condition in (
                TriggerCondition.ON_SENT_TO_GY,
                TriggerCondition.ON_DESTROYED,
                TriggerCondition.ON_DESTROYED_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OPPONENT,
                TriggerCondition.ON_SENT_TO_GY_BY_OWN,
            ):
                count += 1
                break
    return count


def _assess_searcher_quality(card: Card) -> float:
    """评估检索件的质量（精确度+自指溢价+范围广度）"""
    # §5.5 spec: SEARCH_ARCHETYPE=1.8, SEARCH_EXACT_NAME=1.5, SEARCH_BY_MONSTER_CARD_TYPE=1.55, SEARCH_ANY_MONSTER=1.5, SEARCH_RACE=1.3
    SEARCH_PRECISION_MAP = {
        "SEARCH_ARCHETYPE": 1.8,
        "SEARCH_EXACT_NAME": 1.5,
        "SEARCH_BY_MONSTER_CARD_TYPE": 1.55,
        "SEARCH_ANY_MONSTER": 1.5,
        "SEARCH_RACE": 1.3,
        "SEARCH_ATTRIBUTE": 1.3,
    }
    quality = 0.0
    atom_count = 0
    for e in card.effects:
        for a in e.atoms:
            if a.type and a.type.startswith("SEARCH"):
                atom_count += 1
                precision_score = SEARCH_PRECISION_MAP.get(a.sub_type, 1.0)
                self_search_bonus = 0.3 if (a.sub_type == "SEARCH_EXACT_NAME" and a.is_self_search) else 0.0
                or_bonus = 0.2 if len(a.scopes_groups) > 1 else 0.0
                quality += precision_score + self_search_bonus + or_bonus
    return quality / max(1, atom_count)


def _assess_endboard_quality(card: Card) -> float:
    """评估终端的质量（阻抗覆盖面+原子价值总和）"""
    # counter_coverage 见 §5.5 R4 覆盖面评估
    coverage = 0.0
    all_atom_types = {a.type for e in card.effects for a in e.atoms if a.type}
    has_ss2 = any(e.spell_speed >= 2 for e in card.effects)
    is_trap = card.card_type == CardType.TRAP
    can_activate_opponent_turn = has_ss2 or is_trap
    if can_activate_opponent_turn:
        has_negate_activation = any(t in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY", "NEGATE_EFFECT_AND_DESTROY") for t in all_atom_types)
        has_negate_any = any(t and t.startswith("NEGATE") for t in all_atom_types)
        has_removal_ss2 = any(
            a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS")
            for e in card.effects if e.spell_speed >= 2 or (is_trap and e.spell_speed >= 1)
            for a in e.atoms if a.type
        )
        has_lock = any(t and t.startswith("LOCK") for t in all_atom_types)
        if has_negate_any or has_removal_ss2:
            coverage += 1.0
        if has_negate_activation or has_negate_any:
            coverage += 0.8
        if has_negate_activation or has_negate_any:
            coverage += 0.6
        has_summon_response = any(t == "NEGATE_SUMMON" for t in all_atom_types) or (
            has_removal_ss2 and any(
                e.trigger_condition in (
                    TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON,
                    TriggerCondition.ON_SPECIAL_SUMMON, TriggerCondition.ON_SYNCHRO_SUMMON,
                    TriggerCondition.ON_FUSION_SUMMON, TriggerCondition.ON_XYZ_SUMMON,
                    TriggerCondition.ON_LINK_SUMMON, TriggerCondition.ON_PENDULUM_SUMMON,
                    TriggerCondition.ON_FLIP_SUMMON, TriggerCondition.ON_ANY,
                )
                for e in card.effects
            )
        )
        if has_summon_response:
            coverage += 1.0
        has_attack_response = any(
            e.trigger_condition == TriggerCondition.ON_ATTACK_DECLARED
            for e in card.effects
        ) or any(t in ("NEGATE_ATTACK", "DESTROY_ATTACKING") for t in all_atom_types)
        if has_attack_response:
            coverage += 0.5
        if has_lock:
            coverage += 1.5
        coverage = min(coverage, 5.4)
    negation_value = sum(a.base_value for e in card.effects for a in e.atoms if a.type and a.type.startswith("NEGATE"))
    removal_value = sum(a.base_value for e in card.effects for a in e.atoms if a.type and a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"))
    lock_value = sum(a.base_value for e in card.effects for a in e.atoms if a.type and a.type.startswith("LOCK"))
    return (coverage / 5.4) * 3.0 + (negation_value + removal_value + lock_value) * 0.5


def _assess_breaker_quality(card: Card) -> float:
    """评估解场件的质量（去除原子价值+非取对象+scope广度）"""
    quality = 0.0
    for e in card.effects:
        for a in e.atoms:
            if a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"):
                quality += a.base_value
                if not a.is_targeting:
                    quality += 1.0  # 非取对象加成
                for sg in a.scopes_groups:
                    for s in sg:
                        if s.scope_type == "ANY" or s.value == "全部":
                            quality += 0.5  # 全场去除加成
                            break
                    else:
                        continue
                    break
    return quality


def _assess_generic_role_quality(card: Card, role: str) -> float:
    """评估卡在指定角色上的通用质量（P20修复）"""
    if role == "Searcher":
        return _assess_searcher_quality(card)
    elif role == "EndBoard":
        return _assess_endboard_quality(card)
    elif role == "BoardBreaker":
        return _assess_breaker_quality(card)
    elif role == "Starter":
        # Starter质量：自跳原子价值总和
        return float(sum(a.base_value for e in card.effects for a in e.atoms if a.type and a.type.startswith("SS_SELF")))
    elif role == "Extender":
        # Extender质量：SS类原子价值总和
        return float(sum(a.base_value for e in card.effects for a in e.atoms if a.type and a.type.startswith("SS_")))
    elif role == "Handtrap":
        # Handtrap质量：手坑阻抗原子价值
        return float(sum(a.base_value for e in card.effects for a in e.atoms if a.type and (a.type.startswith("NEGATE") or a.type in ("DESTROY", "BANISH", "BOUNCE", "SPIN", "SEND_TO_GY"))))
    elif role == "Recovery":
        # Recovery质量：RECOVER/SS_FROM_GY原子价值
        return float(sum(a.base_value for e in card.effects for a in e.atoms if a.type and (a.type.startswith("RECOVER") or a.type == "SS_FROM_GY")))
    return 1.0


def _has_self_constraint_trigger(card: Card, target_tc: TriggerCondition) -> bool:
    """检查卡是否包含指定触发条件的自身约束版本（文本含"这张卡"）"""
    for e in card.effects:
        if e.trigger_condition == target_tc:
            # 检查替代触发中的has_self_constraint
            if e.alternative_trigger:
                for opt in e.alternative_trigger.triggers:
                    if opt.has_self_constraint:
                        return True
            # 检查效果/条件文本中是否含"这张卡"（自身约束的近似判定）
            if "这张卡" in e.condition_text or "这张卡" in e.effect_text:
                return True
    return False


# ===== §5.5 角色匹配得分（含P20修复：溢出分支加入质量保底） =====

def _calc_role_score(card, deck):
    roles = classify_roles_full(card, deck)
    
    # R1~R8 核心角色列表（P20修复：溢出分支加入质量保底）
    core_roles = ["Starter", "Extender", "Searcher", "EndBoard", "Handtrap", "Recovery", "BoardBreaker"]
    base = 0.0
    
    # === R1~R8 角色匹配：count-based scoring with overflow quality floor ===
    for role in core_roles:
        if role in roles:
            role_count_in_D = _count_cards_with_role(deck, role, exclude_name=card.name)
            if role_count_in_D == 0:
                base += 3.0   # 填补空白
            elif role_count_in_D <= 2:
                base += 1.5   # 增强薄弱环节
            elif role_count_in_D <= 5:
                base += 0.5   # 常规补充
            else:
                # P20修复：溢出时不再返回0，而是质量保底 + 质量加成
                quality_scores_D = []
                for X in deck:
                    if X.name == card.name:
                        continue
                    X_roles = classify_roles_full(X, deck)
                    if role in X_roles:
                        quality_scores_D.append(_assess_generic_role_quality(X, role))
                quality_scores_D.sort()
                median_quality = quality_scores_D[len(quality_scores_D) // 2] if quality_scores_D else 0.0
                C_quality = _assess_generic_role_quality(card, role)
                quality_bonus = max(0.0, C_quality - median_quality) * 0.5
                base += max(0.15, quality_bonus)  # 最少15%保底
    
    # === R9~R16 角色匹配：spec §5.5 精确count-based scoring + P20溢出质量保底 ===
    # R9 Buffer（ATK/DEF提升件）
    if "Buffer" in roles:
        # P41-10: Buffer策略权重修饰（spec策略权重表Buffer列）
        buf_strategy = classify_deck_strategy(deck)
        buf_strategy_multipliers = {
            "COMBO": 0.8, "CONTROL": 1.0, "AGGRO": 1.5, "BURN": 1.2, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 2.0 * buf_strategy_multipliers.get(buf_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Buffer", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus   # 填补ATK提升空白
        elif role_count_in_D <= 2:
            base += base_bonus * 0.5
        elif role_count_in_D <= 5:
            base += base_bonus * 0.15
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R10 Utility（功能性件）
    if "Utility" in roles:
        # P41-10: Utility策略权重修饰（spec策略权重表Utility列）
        util_strategy = classify_deck_strategy(deck)
        util_strategy_multipliers = {
            "COMBO": 0.6, "CONTROL": 1.0, "AGGRO": 0.8, "BURN": 1.0, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 1.5 * util_strategy_multipliers.get(util_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Utility", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus   # 提供独特功能性
        elif role_count_in_D <= 3:
            base += base_bonus * 0.53
        elif role_count_in_D <= 6:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R11 Beatstick（打手型终端）
    bs_component = 0.0
    if "Beatstick" in roles:
        # P41-10: Beatstick策略权重修饰（spec策略权重表Beatstick列）
        bs_strategy = classify_deck_strategy(deck)
        bs_strategy_multipliers = {
            "COMBO": 0.5, "CONTROL": 0.9, "AGGRO": 1.5, "BURN": 0.7, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        bs_mult = bs_strategy_multipliers.get(bs_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "Beatstick", exclude_name=card.name)
        if role_count_in_D == 0:
            bs_component = 2.0 * bs_mult  # 场面打手
        elif role_count_in_D <= 2:
            bs_component = 1.0 * bs_mult
        elif role_count_in_D <= 4:
            bs_component = 0.5 * bs_mult
        else:
            bs_component = 0.10 * 2.0 * bs_mult  # P20修复：溢出时最低10%保底
        base += bs_component

    # R12 GrudgeFloater（遗言型资源补充）
    if "GrudgeFloater" in roles:
        # P41-10: GrudgeFloater策略权重修饰（spec策略权重表GrudgeFloater列）
        gf_strategy = classify_deck_strategy(deck)
        gf_strategy_multipliers = {
            "COMBO": 0.7, "CONTROL": 1.2, "AGGRO": 0.8, "BURN": 0.8, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus = 2.5 * gf_strategy_multipliers.get(gf_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "GrudgeFloater", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus   # 遗言续航填补卡组韧性
        elif role_count_in_D <= 1:
            base += base_bonus * 0.6  # 遗言角色通常每卡组1~2个足够
        elif role_count_in_D <= 3:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R13 ScaleProvider（刻度提供者）
    if "ScaleProvider" in roles:
        # P41-10: ScaleProvider策略权重修饰（spec策略权重表ScaleProvider列）
        sp_strategy = classify_deck_strategy(deck)
        sp_strategy_multipliers = {
            "COMBO": 1.3, "CONTROL": 0.8, "AGGRO": 0.6, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus_raw = 3.0 if (card.pendulum_scale is not None and (card.pendulum_scale <= 1 or card.pendulum_scale >= 8)) else 2.5
        base_bonus = base_bonus_raw * sp_strategy_multipliers.get(sp_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "ScaleProvider", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 2:
            base += base_bonus * 0.6
        elif role_count_in_D <= 4:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R14 TunerProvider（调整提供者）
    if "TunerProvider" in roles:
        # P41-10: TunerProvider策略权重修饰（spec策略权重表TunerProvider列）
        tp_strategy = classify_deck_strategy(deck)
        tp_strategy_multipliers = {
            "COMBO": 1.5, "CONTROL": 0.8, "AGGRO": 0.7, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        synchro_count = count_synchro_in_D(deck)
        base_bonus_raw = 2.0 + (0.5 if synchro_count >= 5 else 0)
        base_bonus = base_bonus_raw * tp_strategy_multipliers.get(tp_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "TunerProvider", exclude_name=card.name)
        if role_count_in_D <= 2:
            base += base_bonus
        elif role_count_in_D <= 4:
            base += base_bonus * 0.5
        elif role_count_in_D <= 6:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # R15 MillTrigger（堆墓触发件）
    if "MillTrigger" in roles:
        # P41-10: MillTrigger策略权重修饰（spec策略权重表MillTrigger列）
        mt_strategy = classify_deck_strategy(deck)
        mt_strategy_multipliers = {
            "COMBO": 2.0, "CONTROL": 0.8, "AGGRO": 0.6, "BURN": 0.5, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 2.0,
        }
        triggered_cards_in_D = count_cards_triggered_by_mill(deck, card)
        base_bonus_raw = 2.5 + (1.0 if triggered_cards_in_D >= 3 else 0)  # 多线触发额外加分
        base_bonus = base_bonus_raw * mt_strategy_multipliers.get(mt_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "MillTrigger", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus  # 核心引擎，价值最高
        elif role_count_in_D <= 1:
            base += base_bonus * 0.6
        elif role_count_in_D <= 3:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # Garnet（废件）
    if "Garnet" in roles:
        base -= 3.0  # 废件是负资产

    # R16 BattlePositionChanger（表示形式干扰件）
    if "BattlePositionChanger" in roles:
        # P41-10: BattlePositionChanger策略权重修饰（spec策略权重表BattlePositionChanger列）
        bpc_strategy = classify_deck_strategy(deck)
        bpc_strategy_multipliers = {
            "COMBO": 0.5, "CONTROL": 1.3, "AGGRO": 1.0, "BURN": 1.0, "MIDRANGE": 1.0,
            "MILL_STRATEGY": 1.0,
        }
        base_bonus_raw = 1.5  # 表示形式变更是辅助性干扰，不如直接去除
        # TO_DEFENSE_OPPONENT_ALL → 群体表示形式变更有战术价值（全体封锁攻击）
        has_to_defense_all = any(
            a.type in ("CHANGE_BATTLE_POSITION", "BATTLE_POSITION_CHANGE")
            and a.sub_type and "TO_DEFENSE_OPPONENT_ALL" in a.sub_type.upper()
            for e in card.effects for a in e.atoms
        )
        if has_to_defense_all:
            base_bonus_raw = 2.5
        base_bonus = base_bonus_raw * bpc_strategy_multipliers.get(bpc_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "BattlePositionChanger", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 2:
            base += base_bonus * 0.5
        elif role_count_in_D <= 4:
            base += base_bonus * 0.2
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    # === R20: GenericMaterialFodder（泛用素材件·P37新增·通常怪兽覆盖修复）===
    # §5.5 R20: 核心价值在于无特殊效果但等级/种族/属性适合作为D中其他怪兽的素材
    if "GenericMaterialFodder" in roles:
        material_adaptability = 0.0
        for M in deck:
            if M.name == card.name:
                continue
            mr = M.material_requirement
            if mr is None:
                continue
            # 精确指名材料：如果M指名了唯一特定卡且不是C，则跳过
            if mr.named_material and mr.named_material != card.name:
                continue
            # 按spec顺序检查约束类型（RACE→ATTRIBUTE→LEVEL→ARCHETYPE→宽松素材）
            if mr.race_restriction and card.race and card.race == mr.race_restriction:
                material_adaptability += 0.3
            elif mr.attribute_restriction and card.attribute and card.attribute == mr.attribute_restriction:
                material_adaptability += 0.3
            elif ((mr.level_min is not None or mr.level_max is not None or mr.rank is not None)
                  and card.level is not None):
                level_ok = True
                if mr.level_min is not None and card.level < mr.level_min:
                    level_ok = False
                if mr.level_max is not None and card.level > mr.level_max:
                    level_ok = False
                if mr.rank is not None and card.level != mr.rank:
                    level_ok = False
                if level_ok:
                    material_adaptability += 0.3
            elif mr.archetype_restriction and card.archetypes and mr.archetype_restriction in card.archetypes:
                material_adaptability += 0.5
            elif mr.material_specificity >= 0.5:
                material_adaptability += 0.2
        base_bonus = min(2.0, material_adaptability * 1.5)

        # === P38增强·G3/G4：通常怪兽专用支援卡的分层协同价值 ===
        if card.monster_type == MonsterType.NORMAL:
            normal_fodder_bonus = 0.0
            for X in deck:
                if X.name == card.name:
                    continue
                eff_text = X.effect_text or ""
                if "通常怪兽" not in eff_text:
                    continue
                # 按上下文分类（spec P38: 丢弃通常怪兽抽2→0.8, 加攻/仅对象→0.5, 检索/特召→0.6, 素材收益→0.4）
                if re.search(r'(丢弃|破坏).{0,20}通常怪兽.{0,20}(抽|draw)', eff_text, re.I):
                    normal_fodder_bonus += 0.8
                elif re.search(r'(仅以通常怪兽为对象|只能选择通常怪兽|通常怪兽才能攻击)', eff_text):
                    normal_fodder_bonus += 0.5
                elif re.search(r'(检索|加入手卡|特殊召唤|特召).{0,20}通常怪兽', eff_text, re.I):
                    normal_fodder_bonus += 0.6
                elif re.search(r'通常怪兽.{0,20}(素材|祭品|解放).{0,20}(场合|时|可以)', eff_text):
                    normal_fodder_bonus += 0.4
                else:
                    normal_fodder_bonus += 0.2  # 低价值：泛用提及"通常怪兽"
            normal_fodder_bonus = min(2.0, normal_fodder_bonus)

            # === P38新增·G4：通常怪兽作为"不可替代专用目标"的额外溢价 ===
            dedicated_target_bonus = 0.0
            for X in deck:
                if X.name == card.name:
                    continue
                eff_text = X.effect_text or ""
                if re.search(r'(以通常怪兽为对象|选通常怪兽|选择通常怪兽)', eff_text):
                    dedicated_target_bonus += 0.7
            dedicated_target_bonus = min(1.5, dedicated_target_bonus)
            base_bonus += normal_fodder_bonus + dedicated_target_bonus

        # count-based scoring（spec §5.5 R20: 数量竞争→边际价值递减）
        role_count_in_D = _count_cards_with_role(deck, "GenericMaterialFodder", exclude_name=card.name)
        if role_count_in_D == 0:
            base += base_bonus
        elif role_count_in_D <= 3:
            base += base_bonus * 0.6
        elif role_count_in_D <= 6:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus

    # === R21: SacrificeOutlet（牺牲引擎件·P52-FIX-6）===
    # 角色价值 = 传导效率（chain_efficiency基于cost事件→TI触发）
    if "SacrificeOutlet" in roles:
        chain_efficiency = calculate_cost_ti_score(card, deck)
        # P41-10: SacrificeOutlet策略权重修饰（spec策略权重表SacrificeOutlet列）
        so_strategy = classify_deck_strategy(deck)
        so_strategy_multipliers = {
            "COMBO": 1.8,
            "CONTROL": 1.5,
            "AGGRO": 0.8,
            "BURN": 2.0,
            "MILL_STRATEGY": 1.4,
            "MIDRANGE": 1.4,
        }
        chain_efficiency *= so_strategy_multipliers.get(so_strategy, 1.0)
        role_count_in_D = _count_cards_with_role(deck, "SacrificeOutlet", exclude_name=card.name)
        if role_count_in_D == 0:
            base += chain_efficiency * 1.0  # 唯一引擎件
        elif role_count_in_D <= 3:
            base += chain_efficiency * 0.6
        else:
            base += chain_efficiency * 0.3  # 引擎件过多→边际价值递减

    # === 其余角色（R17+ 及非spec角色）：flat sum ===
    other_role_scores = {
        "Floater": 0.8,
        "FusionPayout": 2.0, "LinkClimber": 2.0,
        "TributeFodder": 1.2,
        "SelfSacrificingProtector": 1.6,
        "CounterTrap": 1.5, "SpellRemoval": 1.0, "NegateBait": 0.5,
        "DrawEngine": 1.0, "Floodgate": 1.5, "RateLimiter": 0.8,
        "SpellTrapRemoval": 1.0,
    }
    for role in roles:
        if role not in core_roles and role not in ("Buffer", "Utility", "Beatstick", "GrudgeFloater", "ScaleProvider", "TunerProvider", "MillTrigger", "Garnet", "BattlePositionChanger", "GenericMaterialFodder", "SacrificeOutlet"):
            base += other_role_scores.get(role, 0.0)

    # §5.5 R4软终端：PASSIVE保护效果覆盖其他怪兽时的附加role_score
    # spec: 每个保护性PASSIVE效果+0.5，上限+1.5
    # 仅在真正的EndBoard角色（NEGATE/REMOVAL/LOCK）不匹配时生效
    # "其他怪兽"判定：scope != SELF_ONLY 或 scopes_groups 中包含 ARCHETYPE/RACE/MONSTER_CARD_TYPE
    def _covers_other_monsters(atom: AtomEffect) -> bool:
        """其他怪兽判定（spec §5.5 R4）"""
        if atom.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
            return True
        # fallback: 直接检查 scope 条件
        if atom.scopes_groups:
            for sg in atom.scopes_groups:
                for s in sg:
                    st = s.scope_type if hasattr(s, 'scope_type') else ''
                    if st in ("ARCHETYPE", "RACE", "MONSTER_CARD_TYPE", "MONSTER_CARD_TYPE_SINGLE",
                              "ATTRIBUTE", "LEVEL_RANGE", "ATK_RANGE", "ANY_MONSTER", "ANY_CARD"):
                        return True
                    if st != "SELF_ONLY":
                        return True
        return False

    if "EndBoard" not in roles:
        soft_bonus = 0.0
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.PASSIVE:
                for a in e.atoms:
                    if a.type and ("IMMUNE" in a.type or "UNAFFECTED" in a.type or a.type.startswith("DESTROY_SUBSTITUTE")) \
                            and _covers_other_monsters(a):
                        soft_bonus += 0.5
                        break  # 每个效果只计一次
        soft_bonus = min(soft_bonus, 1.5)
        base += soft_bonus

    # --- PASSIVE 型封锁（Floodgate）+ LOCK 原子：+0.5 / 每个 LOCK 原子 ---
    # 当 Card 有 PASSIVE + LOCK 原子时（已在 classify_roles_full 中被标记为 EndBoard）
    # role_score 贡献 +0.5 per LOCK 原子
    for e in card.effects:
        if e.trigger_condition == TriggerCondition.PASSIVE:
            for a in e.atoms:
                if a.type and a.type.startswith("LOCK"):
                    base += 0.5

    # --- 代破效果（DESTROY_SUBSTITUTE 及其子类型）：+0.5 / 每个代破原子 ---
    # spec: 每个代破原子视为"软阻抗"，role_score 附加 +0.5
    for e in card.effects:
        for a in e.atoms:
            if a.type and a.type.startswith("DESTROY_SUBSTITUTE"):
                base += 0.5

    # --- 事件触发型出场卡的 EndBoard 隐性贡献（P17修复）：+0.3 ---
    # 若 C 的出场是事件触发型（ON_SYNCHRO_SUMMON / ON_FUSION_SUMMON /
    # ON_XYZ_SUMMON / ON_LINK_SUMMON 等），其出场本身不产生阻抗但出场后的
    # 存在可成为对手需要处理的"场面威胁" → role_score 附加 +0.3
    # 在 D 中存在同调/融合/超量/链接等展开手段时生效
    event_summon_tcs_map = {
        TriggerCondition.ON_SYNCHRO_SUMMON: MonsterType.SYNCHRO,
        TriggerCondition.ON_FUSION_SUMMON: MonsterType.FUSION,
        TriggerCondition.ON_XYZ_SUMMON: MonsterType.XYZ,
        TriggerCondition.ON_LINK_SUMMON: MonsterType.LINK,
        TriggerCondition.ON_RITUAL_SUMMON: MonsterType.RITUAL,
        TriggerCondition.ON_PENDULUM_SUMMON: None,  # special: check any ED monster
    }
    eff_tcs = {e.trigger_condition for e in card.effects}
    matched_event_tc = next((tc for tc in event_summon_tcs_map if tc in eff_tcs), None)
    if matched_event_tc is not None:
        expected_mt = event_summon_tcs_map[matched_event_tc]
        if expected_mt is None:
            # 灵摆/仪式召唤：检查 D 中有任意额外卡组怪兽
            d_has_summon_means = any(
                c.monster_type in (MonsterType.FUSION, MonsterType.SYNCHRO, MonsterType.XYZ, MonsterType.LINK)
                for c in deck
            )
        else:
            d_has_summon_means = any(c.monster_type == expected_mt for c in deck)
        if d_has_summon_means:
            base += 0.3

    # --- 覆盖面评估（Coverage Spectrum，P0修复）---
    # EndBoard 角色的阻抗覆盖面决定其作为终端的实际价值。
    # counter_coverage 统计 C 的阻抗能响应哪些对方操作类型
    if "EndBoard" in roles:
        has_ss2 = any(e.spell_speed >= 2 for e in card.effects)
        is_trap = card.card_type == CardType.TRAP
        can_activate_opponent_turn = has_ss2 or is_trap

        counter_coverage = 0.0

        if can_activate_opponent_turn:
            all_atom_types = {a.type for e in card.effects for a in e.atoms if a.type}
            has_negate_activation = any(t in ("NEGATE_ACTIVATION", "NEGATE_ACTIVATION_AND_DESTROY", "NEGATE_EFFECT_AND_DESTROY") for t in all_atom_types)
            has_negate_any = any(t and t.startswith("NEGATE") for t in all_atom_types)
            has_removal = any(
                a.type in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS")
                for e in card.effects if e.spell_speed >= 2 or (is_trap and e.spell_speed >= 1)
                for a in e.atoms if a.type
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
                    e.trigger_condition in (
                        TriggerCondition.ON_SUMMON, TriggerCondition.ON_NORMAL_SUMMON,
                        TriggerCondition.ON_SPECIAL_SUMMON, TriggerCondition.ON_SYNCHRO_SUMMON,
                        TriggerCondition.ON_FUSION_SUMMON, TriggerCondition.ON_XYZ_SUMMON,
                        TriggerCondition.ON_LINK_SUMMON, TriggerCondition.ON_PENDULUM_SUMMON,
                        TriggerCondition.ON_FLIP_SUMMON, TriggerCondition.ON_ANY,
                    )
                    for e in card.effects
                )
            )
            if has_summon_response:
                counter_coverage += 1.0
            # 能响应攻击宣言 → +0.5
            has_attack_response = any(
                e.trigger_condition == TriggerCondition.ON_ATTACK_DECLARED
                for e in card.effects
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
        endboard_component = other_role_scores.get("EndBoard", 2.5)
        non_endboard = base - endboard_component
        adjusted_endboard = endboard_component * (0.25 + 0.75 * coverage_multiplier)
        base = non_endboard + adjusted_endboard

    # ===== R11/R17 附加调整 =====

    # --- R11 Beatstick: 若同时匹配 R9 (Buffer) 且 ATK ≥ 3000 → +0.5 ---
    if "Beatstick" in roles and "Buffer" in roles and card.atk and card.atk >= 3000:
        base += 0.5

    # --- R17 FusionPayout: 按产出类型数分级 ---
    # spec：具体值由产出原子总数决定：2类→2.0, 3类→2.5, 4类以上→3.0（替换基础2.0）
    fp_component = 0.0
    fp_contribution = 0.0
    if "FusionPayout" in roles:
        # 先移除R9+阶段已加的flat值（2.0），后续以精确计算替换
        base -= other_role_scores.get("FusionPayout", 2.0)
        payout_type_count = 0
        for e in card.effects:
            if e.trigger_condition == TriggerCondition.ON_FUSION_SUMMON:
                payout_types = set()
                for a in e.atoms:
                    at = a.type or ""
                    if at.startswith("LP_DAMAGE"): payout_types.add("burn")
                    if at in ("DESTROY", "BANISH", "BOUNCE", "SEND_TO_GY"): payout_types.add("removal")
                    if at.startswith("SEARCH") or at.startswith("DRAW"): payout_types.add("search")
                    if at.startswith("SS_"): payout_types.add("summon")
                    if at.startswith("RECOVER"): payout_types.add("recover")
                payout_type_count = len(payout_types)
                break
        fp_component = 2.0
        if payout_type_count == 2:
            fp_component = 2.0
        elif payout_type_count == 3:
            fp_component = 2.5
        elif payout_type_count >= 4:
            fp_component = 3.0

        # --- FusionPayout自身约束折扣 ---
        # spec: 若融合召唤的触发是"自身约束"（文本含"这张卡融合召唤成功时"）→ role_score ×0.85
        # 仅作用于FusionPayout组件，不影响其他角色贡献
        if _has_self_constraint_trigger(card, TriggerCondition.ON_FUSION_SUMMON):
            fp_component *= 0.85
        
        # --- FusionPayout count-based scoring（ISSUE-8修复·新增）---
        fp_role_count = _count_cards_with_role(deck, "FusionPayout", exclude_name=card.name)
        if fp_role_count == 0:
            fp_contribution = fp_component
        elif fp_role_count <= 2:
            fp_contribution = fp_component * 0.6
        elif fp_role_count <= 4:
            fp_contribution = fp_component * 0.3
        else:
            fp_contribution = 0.10 * fp_component  # P20修复：溢出时最低10%保底
        base += fp_contribution

    # --- FusionPayout与Beatstick非叠加规则（取最高role_score，避免重复计分）---
    # spec §5.5 R17: 若同时满足FusionPayout和Beatstick → 取两者最高role_score（非叠加）
    if "FusionPayout" in roles and "Beatstick" in roles:
        if bs_component > fp_contribution:
            base -= fp_contribution  # keep Beatstick, remove FusionPayout
        else:
            base -= bs_component  # keep FusionPayout, remove Beatstick

    # ===== R18: LinkClimber 链接攀爬中转件 =====
    # spec §5.5 R18: 具体值由素材阀值决定：C.link_rating == 1 → +2.5, == 2 → +2.0, == 3 → +1.5
    if "LinkClimber" in roles:
        # 先移除R9+阶段已加的flat值（2.0），后续以精确计算替换
        base -= other_role_scores.get("LinkClimber", 2.0)
        lr = card.link_rating or 2
        lc_component = 2.0
        if lr == 1:
            lc_component = 2.5
        elif lr == 3:
            lc_component = 1.5
        
        # --- LinkClimber自身约束折扣 ---
        # spec: 若触发条件为"自身约束"（文本含"这张卡连接召唤成功时"）→ role_score ×0.85
        if _has_self_constraint_trigger(card, TriggerCondition.ON_LINK_SUMMON):
            lc_component *= 0.85
        
        # --- LinkClimber泛用素材溢价 ---
        # spec: 若素材要求宽松（任意怪兽×N，specificity ≥ 0.7）→ role_score ×1.1
        material_req = getattr(card, 'material_requirement', None)
        if material_req is not None:
            try:
                spec = card.material_specificity
                if spec >= 0.7:
                    lc_component *= 1.1
            except Exception:
                pass
        
        # --- LinkClimber vs BoardBreaker 非叠加规则 ---
        # spec: 若同时满足LinkClimber和BoardBreaker → 取两者最高role_score
        if "BoardBreaker" in roles:
            bb_contribution = 0.0
            if "BoardBreaker" in core_roles:
                bb_count = _count_cards_with_role(deck, "BoardBreaker", exclude_name=card.name)
                if bb_count == 0:
                    bb_contribution = 3.0
                elif bb_count <= 2:
                    bb_contribution = 1.5
                elif bb_count <= 5:
                    bb_contribution = 0.5
                else:
                    bb_contribution = 0.15
            else:
                bb_contribution = other_role_scores.get("BoardBreaker", 1.5)
            if bb_contribution > lc_component:
                lc_component = 0.0  # keep BoardBreaker, remove LinkClimber
            else:
                base -= bb_contribution  # keep LinkClimber, remove BoardBreaker
        
        # ===== LinkClimber 策略权重修饰（spec §5.5 R18策略权重表）=====
        # 仅作用于 LinkClimber 自身的贡献部分，不影响其他角色
        strategy = classify_deck_strategy(deck)
        strategy_multipliers = {
            "COMBO": 1.5,
            "CONTROL": 0.8,
            "AGGRO": 1.0,
            "BURN": 0.7,
            "MILL_STRATEGY": 1.0,
            "MIDRANGE": 1.2,
        }
        multiplier = strategy_multipliers.get(strategy, 1.0)
        lc_component *= multiplier
        
        # --- LinkClimber count-based scoring ---
        lc_role_count = _count_cards_with_role(deck, "LinkClimber", exclude_name=card.name)
        if lc_role_count == 0:
            base += lc_component
        elif lc_role_count <= 2:
            base += lc_component * 0.6
        elif lc_role_count <= 4:
            base += lc_component * 0.3
        else:
            base += 0.10 * lc_component  # P20修复：溢出时最低10%保底

    # ===== R19: TributeFodder（祭品提供件）角色匹配（ISSUE-8修复·新增）=====
    if "TributeFodder" in roles:
        # 先移除R9+阶段已加的flat值（1.2），后续以精确计算替换
        base -= other_role_scores.get("TributeFodder", 1.2)

        # 提取TRIBUTE_SUBSTITUTE_DOUBLE原子的倍率（默认2）
        tf_all_atoms = [a for e in card.effects for a in e.atoms]
        tribute_count = 2
        for a in tf_all_atoms:
            if a.type == "TRIBUTE_SUBSTITUTE_DOUBLE":
                try:
                    tribute_count = int(a.quantity) if a.quantity else 2
                except (ValueError, TypeError):
                    tribute_count = 2
                break

        # 基础加成（由"可作为N只解放"决定）
        if tribute_count >= 3:
            base_bonus = 2.0
        else:
            base_bonus = 1.5

        # 自身特召可用性：若该卡可从手卡自跳（SS_SELF_FROM_HAND）→ 无需消耗通召即可成为祭品
        has_self_ss_fodder = any(
            a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "IGNITION_FROM_HAND")
            for a in tf_all_atoms
        ) or any(
            e.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
            for e in card.effects
        )
        if has_self_ss_fodder:
            base_bonus *= 1.5  # 自跳后立即充当祭品，战略价值倍增

        # D中上级怪兽密度：无"被服务对象"则此角色价值缩水
        lv5plus_count = sum(1 for c in deck if c.card_type == CardType.MONSTER and c.level is not None and c.level >= 5)
        if lv5plus_count < 2:
            base_bonus *= 0.3  # 几乎无人利用此属性
        elif lv5plus_count < 4:
            base_bonus *= 0.7

        # Count-based scoring
        tf_role_count = _count_cards_with_role(deck, "TributeFodder", exclude_name=card.name)
        if tf_role_count == 0:
            base += base_bonus
        elif tf_role_count <= 2:
            base += base_bonus * 0.6
        elif tf_role_count <= 4:
            base += base_bonus * 0.3
        else:
            base += 0.10 * base_bonus  # P20修复：溢出时最低10%保底

    return base


def _calc_trait_synergy(card, deck, card_db=None):
    """§5.6 trait_synergy 计算（精确对应 spec 第 11201-11301 行）

    trait_synergy = Σ_overlap / max(len(D)-1, 1) + archetype_synergy_bonus / max(len(D)-1, 1) + trait_scarcity_bonus
    
    每个 X ∈ D (X ≠ C)：
      - 字段匹配：每共享一个字段 +1.0
      - 卡名级别协同（treated_as_name）：如卡名被当作特定卡名使用，检查X的效果文本或名称
      - 基本属性匹配：种族/属性/等级/阶级
      - 调整兼容性
      - 等级变更协同（LEVEL_CHANGE_SELF / LEVEL_CHANGE_OTHER）
    """
    from model.card import MonsterType

    D_size = len(deck)
    if D_size <= 1:
        return 0.0

    # === P50-FIX-3: field_slot_conflict_discount（字段互斥对trait_synergy的负向修正）===
    # 当C.field_slot_limits非空时，同字段卡之间的trait_synergy不能线性加和
    # 因为共字段怪兽彼此竞争同一出场槽位，投入越多冲突越严重，边际协同递减
    _arch_conflict_discounts: Dict[str, float] = {}
    if card.field_slot_limits and card.archetypes:
        for arch in card.archetypes:
            if arch in card.field_slot_limits:
                limit = card.field_slot_limits[arch]
                if limit == 1:
                    discount = 0.40   # 最严重：同字段卡几乎互斥
                elif limit == 2:
                    discount = 0.60   # 中等冲突
                elif limit == 3:
                    discount = 0.75   # 轻微冲突
                else:
                    discount = 0.85   # limit≥4，轻度折扣
                _arch_conflict_discounts[arch] = discount

    # === P41-12: Spirit矛盾检测 ===
    is_spirit_eff = card.is_spirit or card.inferred_spirit
    spirit_penalty = -0.35 if is_spirit_eff else 0.0

    # 收集C的所有原子类型（用于LEVEL_CHANGE路径）
    all_atom_types = set()
    for eff in card.effects:
        for atom in eff.atoms:
            if atom.type:
                all_atom_types.add(atom.type)
    
    has_level_change_self = "LEVEL_CHANGE_SELF" in all_atom_types
    has_level_change_other = "LEVEL_CHANGE_OTHER" in all_atom_types

    # 提取等级变化量
    def _extract_delta_level(card_obj):
        """从LEVEL_CHANGE_SELF原子中提取等级变化量（上升为正，下降为负）"""
        for eff in card_obj.effects:
            for atom in eff.atoms:
                if atom.type == "LEVEL_CHANGE_SELF":
                    if hasattr(atom, 'quantity') and atom.quantity:
                        return int(atom.quantity)
                    if hasattr(atom, 'base_value') and atom.base_value:
                        return int(atom.base_value)
        return 0

    delta_level = _extract_delta_level(card) if has_level_change_self else 0

    # 收集D中的调整怪兽和非调整怪兽（用于LEVEL_CHANGE_SELF路径）
    d_tuners = [X for X in deck if X.name != card.name and X.is_tuner and X.level is not None]
    d_synchros = [X for X in deck if X.name != card.name
                  and X.monster_type is not None
                  and X.monster_type.name == "SYNCHRO"
                  and X.level is not None]

    # ==================== 主循环 ====================
    total_overlap = 0.0
    tuner_overlap = 0.0      # P17: 记录能力标签相关overlap
    archetype_overlap_total = 0.0  # P17-fix: 记录字段匹配overlap（用于循环依赖惩罚）

    for X in deck:
        if X.name == card.name:
            continue

        overlap = 0.0

        # 1. 字段匹配（共字段）——含P50-FIX-3 field_slot_conflict_discount
        for arch in card.archetypes:
            if arch in X.archetypes:
                _discount = _arch_conflict_discounts.get(arch, 1.0)
                overlap += 1.0 * _discount
                archetype_overlap_total += 1.0 * _discount

        # 2. 卡名级别协同（NAME_TREATED_AS_SPECIFIC_CARD 的协同路径）
        if card.treated_as_name:
            # 2a. C的卡名被当作treated_as_name使用，检查X的效果文本是否涉及treated_as_name
            x_effect_text = (X.effect_text or "")
            if card.treated_as_name in x_effect_text or X.name == card.treated_as_name:
                overlap += 0.6  # 卡名级别的间接协同
            # 2b. 若X能检索treated_as_name（精确卡名检索），则X也能检索C
            for x_eff in X.effects:
                for x_atom in x_eff.atoms:
                    if x_atom.type and x_atom.type.startswith("SEARCH"):
                        for sg in (x_atom.scopes_groups or []):
                            for sc in sg:
                                if getattr(sc, 'scope_type', None) == "EXACT_NAME" \
                                        and getattr(sc, 'value', None) == card.treated_as_name:
                                    overlap += 1.2  # 精确卡名检索的协同价值
            # 2c. 若X能检索treated_as_name所属字段，则间接覆盖C
            if card.treated_as_archetypes:
                for arch in card.treated_as_archetypes:
                    if arch in X.archetypes:
                        overlap += 0.3  # 间接字段协同

        # 3. 基本属性匹配
        if card.race and X.race and card.race == X.race:
            overlap += 0.5  # 共种族
        if card.attribute and X.attribute and card.attribute == X.attribute:
            overlap += 0.5  # 共属性
        # 等级/阶级交叉匹配
        if card.level is not None and X.level is not None and card.level == X.level:
            overlap += 0.8  # 共等级（同调素材兼容、仪式解放兼容）
        if card.rank is not None and X.level is not None and card.rank == X.level:
            overlap += 0.8  # 超量怪兽阶级=主卡组怪兽等级（超量素材兼容）
        if card.level is not None and X.rank is not None and card.level == X.rank:
            overlap += 0.8  # 主卡组怪兽等级=超量怪兽阶级（反向素材兼容）
        if card.rank is not None and X.rank is not None and card.rank == X.rank:
            overlap += 0.6  # 同阶级超量怪兽（可叠放升阶）

        # 4. 调整兼容性
        if card.is_tuner and not X.is_tuner:
            c_lv = card.level
            x_lv = X.level
            if c_lv is not None and x_lv is not None and c_lv + x_lv <= 12:
                overlap += 0.5  # 同调兼容
                tuner_overlap += 0.5  # P17: 计入能力标签overlap

        # 5. 等级变更协同（LEVEL_CHANGE_SELF）
        if has_level_change_self and delta_level != 0:
            c_lv = card.level
            if c_lv is not None:
                for synchro_card in d_synchros:
                    target_level = synchro_card.level
                    if target_level is None:
                        continue
                    for tuner_card in d_tuners:
                        t_lv = tuner_card.level
                        if t_lv is None:
                            continue
                        base_sum = c_lv + t_lv  # 自然等级和
                        adjusted_sum = (c_lv + delta_level) + t_lv  # 变更后等级和
                        # 若自然等级无法凑出目标，但变更后等级可以→关键等级对齐协同
                        if base_sum != target_level and adjusted_sum == target_level:
                            overlap += 0.6
                        # 若自然等级可以凑出目标，变更后也可以→冗余但保留等级灵活性
                        elif base_sum == target_level and adjusted_sum == target_level:
                            overlap += 0.2

        # 6. 等级变更协同（LEVEL_CHANGE_OTHER）
        if has_level_change_other:
            for X2 in deck:
                if X2.name == card.name:
                    continue
                if X2.is_tuner or (
                    X2.monster_type is not None
                    and X2.monster_type.name in {"SYNCHRO", "XYZ"}
                ):
                    overlap += 0.3  # 等级操作支援协同（spec: X2 ≠ C 仅排除C，含当前X自身）

        total_overlap += overlap

    # ==================== 归一化 ====================
    trait_synergy = total_overlap / max(D_size - 1, 1)

    # ==================== P38新增·archetype_synergy_bonus ====================
    # 字段归属赋予该卡可被字段检索卡触及、可作为字段限定素材使用的潜在价值
    archetype_synergy_bonus = 0.0
    if len(card.archetypes) > 0:
        for arch in card.archetypes:
            # 检查D中是否有卡能从卡组检索该字段的卡
            searcher_count = 0
            user_count = 0
            for X in deck:
                if X.name == card.name:
                    continue
                for eff in X.effects:
                    for atom in eff.atoms:
                        if atom.type and atom.type.startswith("SEARCH"):
                            for sg in (atom.scopes_groups or []):
                                for sc in sg:
                                    if getattr(sc, 'scope_type', None) == "ARCHETYPE" \
                                            and getattr(sc, 'value', None) == arch:
                                        searcher_count += 1
                                        break
                                else:
                                    continue
                                break
                        # 检查D中是否有卡的效果以该字段怪兽为对象/素材
                        if atom.type and atom.type in ("SS_FROM_DECK", "SS_FROM_GY", "RECOVER_TO_FIELD",
                                                       "RECOVER_TO_HAND", "DESTROY", "BOUNCE", "BANISH"):
                            for sg in (atom.scopes_groups or []):
                                for sc in sg:
                                    if getattr(sc, 'scope_type', None) == "ARCHETYPE" \
                                            and getattr(sc, 'value', None) == arch:
                                        user_count += 1
                                        break
                                else:
                                    continue
                                break
            if searcher_count + user_count > 0:
                archetype_synergy_bonus += 0.5  # 字段在D中确实有协同价值
            else:
                archetype_synergy_bonus += 0.15  # 字段存在于D外也有潜在价值（备牌/跨系列）
        archetype_synergy_bonus = min(1.5, archetype_synergy_bonus)

    trait_synergy += archetype_synergy_bonus / max(D_size - 1, 1)

    # ==================== P38新增·trait_scarcity_bonus ====================
    if hasattr(card, 'monster_type') and card.monster_type is not None \
            and card.monster_type.name == "NORMAL":
        trait_scarcity_bonus = 0.0
        rarity_count = 999  # fallback: 不稀缺

        # 尝试从 card_db 查询稀有度（若可用）
        if card_db is not None:
            try:
                from database.card_search import CardSearchCriteria
                criteria = CardSearchCriteria(
                    race=card.race,
                    attribute=card.attribute,
                    level=card.level,
                    monster_type="NORMAL",
                )
                results = card_db.search_ids(criteria)
                rarity_count = len(results)
            except Exception:
                rarity_count = 999
        else:
            # 无可用的 card_db，根据deck估计
            rarity_count = sum(
                1 for c in deck
                if c.name != card.name
                and c.monster_type is not None
                and c.monster_type.name == "NORMAL"
                and c.race == card.race
                and c.attribute == card.attribute
                and c.level == card.level
            )
            rarity_count = max(rarity_count, 1)

        if rarity_count == 1:
            trait_scarcity_bonus = 1.0  # 唯一组合——无可替代的素材身份
        elif rarity_count <= 3:
            trait_scarcity_bonus = 0.5  # 稀缺组合——替代品极少
        elif rarity_count <= 10:
            trait_scarcity_bonus = 0.2  # 较常见但仍有局限性
        else:
            trait_scarcity_bonus = 0.0

        # 此bonus还需乘以D中对该组合的需求度
        demand_factor = count_cards_in_D_needing_combo(
            deck,
            race=card.race,
            attribute=card.attribute,
            level=card.level,
            archetypes=card.archetypes,
            card_name=card.name
        ) / max(len(deck), 1)
        trait_synergy += trait_scarcity_bonus * demand_factor

    # ==================== 能力标签矛盾惩罚（P17修复） ====================
    ability_tag_penalty = calc_ability_tag_contradiction_penalty(card, deck)
    if ability_tag_penalty < 1.0:
        tuner_part = tuner_overlap / max(D_size - 1, 1)
        ability_contribution = tuner_part
        trait_synergy = ability_contribution * ability_tag_penalty + (trait_synergy - ability_contribution)

    # ==================== 字段内循环依赖检测（P17修复） ====================
    # 当C的出场依赖事件触发，且D中同字段的其他卡的发动条件也需要同一事件先发生，
    # 则形成循环依赖死锁。此检测扩展现有的SEARCH_ACC链路可行性检查到SYN维度。
    field_cycle_penalty = 1.0
    if card.archetypes and hasattr(card, 'effects') and card.effects:
        # 收集C的所有触发条件
        C_trigger_conditions = {
            eff.trigger_condition
            for eff in card.effects
            if eff.trigger_condition is not None
        }
        if C_trigger_conditions:
            for arch in card.archetypes:
                same_arch_cards = [
                    X for X in deck
                    if X.name != card.name and arch in X.archetypes
                ]
                if not same_arch_cards:
                    continue
                dependent_cards = []
                for X in same_arch_cards:
                    for x_eff in X.effects:
                        if x_eff.trigger_condition in C_trigger_conditions:
                            dependent_cards.append(X)
                            break
                if not dependent_cards:
                    continue
                # 检查D中是否有独立于此循环之外的启动件
                independent_starters = [
                    X for X in deck
                    if X.name != card.name
                    and X not in same_arch_cards
                    and (
                        any(a.type in ("SS_FROM_EXTRA", "SS_FROM_DECK", "SS_SYNCHRO")
                            for eff in X.effects for a in eff.atoms)
                        or any(a.type.startswith("SEARCH")
                               for eff in X.effects for a in eff.atoms)
                    )
                    and not any(
                        eff.trigger_condition in C_trigger_conditions
                        for eff in X.effects
                    )
                ]
                if not independent_starters:
                    field_cycle_penalty = min(field_cycle_penalty, 0.3)
                elif len(independent_starters) < 3:
                    field_cycle_penalty = min(field_cycle_penalty, 0.7)
    if field_cycle_penalty < 1.0:
        # 计算C.archetypes对应的overlap贡献（字段重叠部分 + 字段协同bonus）
        trait_synergy_arch_part = (
            archetype_overlap_total + archetype_synergy_bonus
        ) / max(D_size - 1, 1)
        trait_synergy = (
            trait_synergy_arch_part * field_cycle_penalty
            + (trait_synergy - trait_synergy_arch_part)
        )

    # ==================== P50-FIX-6: lone_attacker_discount（ATK价值的上下文折扣） ====================
    # 当C有NEGATIVE_AURA限制其他怪兽攻击时（如"其他的自己怪兽不能攻击宣言"），
    # C的ATK从"额外打点"变为"唯一打点"——在场时牺牲了其他怪兽的战斗输出。
    has_attack_restriction_aura = any(
        eff.trigger_condition is not None
        and eff.trigger_condition.name == "PASSIVE"
        and any(
            a.type == "NEGATIVE_AURA"
            and (a.aura_type == "CANNOT_ATTACK" if hasattr(a, 'aura_type') and a.aura_type else True)
            for a in eff.atoms
        )
        for eff in card.effects
    )
    if has_attack_restriction_aura:
        lone_attacker_discount = 0.75
        if card.atk and card.atk >= 3000:
            lone_attacker_discount = 0.85
        elif card.atk and card.atk >= 2500:
            lone_attacker_discount = 0.80
        # 折扣应用于trait_synergy中代表"多怪兽协同"的字段匹配部分
        arch_match_part = archetype_overlap_total / max(D_size - 1, 1)
        trait_synergy = (
            arch_match_part * lone_attacker_discount
            + (trait_synergy - arch_match_part)
        )

    # ==================== 叠加Spirit折扣 ====================
    trait_synergy += spirit_penalty

    # ==================== P23-G6: Named Reference Graph（指名关联参考图） ====================
    # 若reference_graph_edges未填充，从C的已解析效果中构建TO/TI/NAMED_REF三方向边
    if not getattr(card, 'reference_graph_edges', None):
        _populate_reference_graph_edges(card)
    # 对D中每张与C有指名关联的卡，计算named_reference_synergy
    named_reference_synergy = 0.0
    if hasattr(card, 'reference_graph_edges') and card.reference_graph_edges:
        for edge in card.reference_graph_edges:
            # edge: (target_name, edge_type, weight)
            if isinstance(edge, (list, tuple)) and len(edge) >= 3:
                target_name, edge_type, weight = edge[0], edge[1], edge[2]
            elif isinstance(edge, (list, tuple)) and len(edge) == 2:
                target_name, weight = edge[0], edge[1]
                edge_type = "TO"
            else:
                continue
            target_card = next(
                (X for X in deck if X.name == target_name),
                None
            )
            if target_card is not None and target_card.name != card.name:
                named_reference_synergy += weight * 0.5  # 直接指名关联
                # P23-G6: 间接字段协同 —— A 间接获得 target_card 所属字段的协同通路
                for arch in target_card.archetypes:
                    for X in deck:
                        if arch in X.archetypes and X.name != card.name:
                            named_reference_synergy += weight * 0.3  # 间接字段协同
    else:
        # 极端回退：从named_references字段（仅覆盖NAMED_REF）
        for ref_name in card.named_references:
            target_card = next(
                (X for X in deck if X.name == ref_name),
                None
            )
            if target_card is not None:
                named_reference_synergy += 0.6 * 0.5  # 默认weight=0.6
    # 归一化
    if D_size > 1:
        named_reference_synergy = named_reference_synergy / (D_size - 1)
    trait_synergy += named_reference_synergy

    return max(trait_synergy, 0.0)


def _populate_reference_graph_edges(card):
    """P23-G6: 从卡C的已解析效果中构建reference_graph_edges（TO/TI/NAMED_REF三方向）

    spec §5.6.1:
    - TO方向：从C的效果atom中指向其他卡精确卡名的引用（weight=1.0）
    - TI方向：C的trigger condition中指向精确卡名的引用（weight=0.8）
    - NAMED_REF方向：从「」包围的卡名文本引用（weight=0.6）
    """
    edges = []
    seen_targets: Set[Tuple[str, str]] = set()  # (target_name, edge_type)

    # 1. TO 方向：遍历所有effect的atom，寻找SEARCH/SS/RECOVER/PLACE/MILL类atom中的EXACT_NAME scope
    for eff in card.effects:
        for atom in eff.atoms:
            _is_ref_type = (
                atom.type.startswith("SEARCH")
                or atom.type.startswith("SS_")
                or atom.type.startswith("RECOVER")
                or atom.type.startswith("PLACE")
                or atom.type.startswith("MILL")
            )
            if not _is_ref_type:
                continue
            for scope_group in atom.scopes_groups:
                for scope in scope_group:
                    if (getattr(scope, 'scope_type', None) == "EXACT_NAME"
                            and scope.value
                            and scope.value != card.name):
                        key = (scope.value, "TO")
                        if key not in seen_targets:
                            seen_targets.add(key)
                            edges.append((scope.value, "TO", 1.0))

        # 2. TI 方向：trigger_condition为SELF_SPECIAL_SUMMONS_EXACT_NAME时，
        #    从效果文本中提取精确卡名
        if eff.trigger_condition == TriggerCondition.SELF_SPECIAL_SUMMONS_EXACT_NAME:
            _ti_text = eff.condition_text or eff.effect_text or ""
            _ti_m = re.search(r'「([^」]+)」', _ti_text)
            if _ti_m and _ti_m.group(1) and _ti_m.group(1) != card.name:
                key = (_ti_m.group(1), "TI")
                if key not in seen_targets:
                    seen_targets.add(key)
                    edges.append((_ti_m.group(1), "TI", 0.8))

    # 3. NAMED_REF 方向：从named_references（已在card_db.py中从「」扫描获得）
    for ref_name in card.named_references:
        key = (ref_name, "NAMED_REF")
        if key not in seen_targets:
            seen_targets.add(key)
            edges.append((ref_name, "NAMED_REF", 0.6))

    card.reference_graph_edges = edges


# ===== P51-ARCH-5: 字段协同不对称性（Synergy Asymmetry） =====

def calc_ability_tag_contradiction_penalty(card, deck=None):
    """
    能力标签有效性检测（Ability Tag Contradiction Detection，P17修复）。
    当能力标签的正常使用前提与出场条件存在逻辑矛盾时，该能力标签的协同贡献应打折。
    返回 0~1 的惩罚乘数，1.0 = 无惩罚。
    """
    from model.card import MonsterType, TriggerCondition

    penalty = 1.0

    # 矛盾类型1：Tuner 但无法参与第一次同调
    if card.is_tuner:
        cannot_ns = "不能通常召唤" in (card.effect_text or "")
        has_synchro_trigger = any(
            eff.trigger_condition == TriggerCondition.ON_SYNCHRO_SUMMON
            for eff in card.effects
        )
        if cannot_ns or has_synchro_trigger:
            penalty = min(penalty, 0.5)

    # 矛盾类型2：Spirit（回合结束回手）但自身出场依赖场上条件
    is_spirit_eff = card.is_spirit or card.inferred_spirit
    if is_spirit_eff:
        field_dependency = (
            card.cannot_be_normal_summoned
            or card.summon_origin_requirement.name not in ("ANY", "NORMAL_SUMMONED")
        )
        if field_dependency:
            pf = 0.6
            # P41-12新增·矛盾类型2b：Spirit-like仪式怪兽的特殊矛盾
            if card.monster_type == MonsterType.RITUAL:
                pf = min(pf, 0.45)
                # 但若C有死后遗产（如token/墓地效果）来弥补短命损失→部分豁免
                has_post_departure = any(
                    atom.type == "SS_TOKEN"
                    or eff.trigger_condition in (
                        TriggerCondition.ON_DESTROYED,
                        TriggerCondition.ON_SENT_TO_GY,
                        TriggerCondition.ON_BANISHED,
                    )
                    for eff in card.effects
                    for atom in eff.atoms
                )
                if has_post_departure:
                    pf = 0.55  # 有死后遗产→惩罚部分缓解
            penalty = min(penalty, pf)

    # 矛盾类型3：二重怪兽但出场条件苛刻
    if card.is_gemini:
        if deck is not None:
            from scoring.acc import _calculate_isd
            if _calculate_isd(card, deck) < 4.0:
                penalty = min(penalty, 0.7)
        elif card.cannot_be_normal_summoned or card.cannot_be_special_summoned:
            penalty = min(penalty, 0.7)

    # 矛盾类型4：同盟怪兽但自身不能通常召唤
    if card.is_union:
        if "不能通常召唤" in (card.effect_text or ""):
            penalty = min(penalty, 0.6)

    return penalty


def count_cards_in_D_needing_combo(D, race, attribute, level, archetypes=None, card_name=None):
    """
    统计卡组D中需要指定（种族, 属性, 等级）组合作为素材的卡的数量。
    从material_requirement中检查各约束维度。
    符合 spec 签名：count_cards_in_D_needing_combo(D, C.race, C.attribute, C.level)
    """
    count = 0
    for X in D:
        mr = getattr(X, 'material_requirement', None)
        if mr is None:
            continue
        if mr.race_restriction and mr.race_restriction == race:
            count += 1
            continue
        if mr.attribute_restriction and mr.attribute_restriction == attribute:
            count += 1
            continue
        if mr.level_min is not None and level is not None and level >= mr.level_min:
            if mr.level_max is None or level <= mr.level_max:
                count += 1
                continue
        if mr.rank is not None and level is not None and level == mr.rank:
            count += 1
            continue
        if archetypes and mr.archetype_restriction and mr.archetype_restriction in archetypes:
            count += 1
            continue
        if card_name and mr.named_material and mr.named_material == card_name:
            count += 1
            continue
        if card_name and mr.named_materials and card_name in mr.named_materials:
            count += 1
            continue
    return count





def detect_causal_role(C):
    """
    P51-ARCH-5: 从C的效果文本和跨效果约束自动判定C在字段体系中的功能角色。
    判定优先级：PASSIVE_DEPENDENT > ACTIVE_SUPPORTER > CONDITIONAL_TERMINAL > SELF_SUFFICIENT > NEUTRAL
    """
    from model.card import CausalRole

    # 检测1：被动依赖型——需要通过条件性自身限制/需要其他怪兽在场
    has_conditional_self_restriction = any(
        eff.trigger_condition == TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION
        for eff in C.effects
    )
    has_cross_effect_constraints = len(getattr(C, 'cross_effect_constraints', [])) > 0
    has_field_dependency_condition = any(
        "场上有" in (eff.condition_text or "") and "张以上" in (eff.condition_text or "")
        for eff in C.effects if eff.condition_text
    )

    if has_conditional_self_restriction or has_field_dependency_condition:
        return CausalRole.PASSIVE_DEPENDENT

    # 检测2：主动贡献型——有支援其他字段卡的效果
    has_search_for_archetype = any(
        atom.type and atom.type.startswith("SEARCH") and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_ss_for_archetype = any(
        atom.type and atom.type.startswith("SS_") and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )
    has_protection_for_archetype = any(
        atom.type and ("IMMUNE" in atom.type or "UNAFFECTED" in atom.type or atom.type.startswith("DESTROY_SUBSTITUTE")) and
        any(scope.scope_type == "ARCHETYPE" for group in atom.scopes_groups for scope in group)
        for eff in C.effects for atom in eff.atoms
    )

    if has_search_for_archetype or has_ss_for_archetype or has_protection_for_archetype:
        return CausalRole.ACTIVE_SUPPORTER

    # 检测3：条件性终端——有CONDITIONAL_NORMAL_SUMMON_MODIFICATION
    has_conditional_summon = any(
        eff.trigger_condition == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION
        for eff in C.effects
    )
    if has_conditional_summon:
        return CausalRole.CONDITIONAL_TERMINAL

    # 检测4：自足型——有self_enabling_chain_bonus
    # 若Card字段已缓存则直接读取，否则调用icp中的计算函数
    self_bonus = getattr(C, 'self_enabling_chain_bonus', 0.0)
    if self_bonus > 0:
        return CausalRole.SELF_SUFFICIENT
    try:
        from scoring.icp import _self_enabling_chain_bonus as _calc_self_bonus
        if _calc_self_bonus(C) > 0:
            C.self_enabling_chain_bonus = _calc_self_bonus(C)
            return CausalRole.SELF_SUFFICIENT
    except Exception:
        pass

    return CausalRole.NEUTRAL


def estimate_dependency_severity(C):
    """
    P51-ARCH-5: 估算C对字段队友的依赖程度。
    返回 1（轻微）到 3（重度）。
    """
    severity = 0.0

    for eff in C.effects:
        if eff.trigger_condition == TriggerCondition.PASSIVE_CONDITIONAL_SELF_RESTRICTION:
            if "不能攻击" in eff.effect_text:
                severity += 1.5
            if "不能发动" in eff.effect_text:
                severity += 2.0
        if eff.trigger_condition == TriggerCondition.CONDITIONAL_NORMAL_SUMMON_MODIFICATION:
            severity += 0.5

    # 检查跨效果约束
    for constraint in getattr(C, 'cross_effect_constraints', []):
        ct = constraint.constraint_type if hasattr(constraint, 'constraint_type') else str(constraint)
        if ct == "ATTACK_BLOCKED":
            severity += 1.0
        if ct == "ACTIVATION_BLOCKED":
            severity += 1.5

    return min(3.0, severity)


def estimate_supporter_scope(C, D):
    """
    P51-ARCH-5: 估算C支援了多少张同字段卡。
    通过C的SEARCH/SS/PROTECTION原子检查scope中ARCHETYPE类型的范围。
    """
    supported_archetypes = set()
    for eff in C.effects:
        for atom in eff.atoms:
            if atom.type and (atom.type.startswith("SEARCH") or
                              atom.type.startswith("SS_") or
                              ("IMMUNE" in atom.type or "UNAFFECTED" in atom.type or atom.type.startswith("DESTROY_SUBSTITUTE"))):
                for group in (atom.scopes_groups or []):
                    for scope in group:
                        if scope.scope_type == "ARCHETYPE" and scope.value:
                            supported_archetypes.add(scope.value)

    # 统计D中属于这些字段的卡数量（排除C自身）
    count = 0
    for X in D:
        if X.name == C.name:
            continue
        if X.archetypes & supported_archetypes:
            count += 1
    return count


def estimate_condition_satisfaction(C, D):
    """
    P51-ARCH-5: 估算C的条件满足概率。
    基于字段密度和冲突环境的默认概率。
    """
    if not D:
        return 0.5
    # 统计C的字段在D中的密度
    if C.archetypes:
        field_density = sum(1 for X in D if X.name != C.name and X.archetypes & C.archetypes) / max(len(D), 1)
    else:
        field_density = 0.0
    # 基础概率0.5 + 字段密度溢价（最大+0.5）
    return min(1.0, 0.5 + field_density * 0.8)


def calculate_synergy_asymmetry(C, D):
    """
    P51-ARCH-5: 对C的trait_synergy应用不对称修正。
    C的角色通过causal_role_detection自动判定。
    返回修正乘数 ≥ 0，直接与trait_synergy相乘。
    """
    from model.card import CausalRole

    causal_role = detect_causal_role(C)

    # === 被动依赖型折扣 ===
    if causal_role == CausalRole.PASSIVE_DEPENDENT:
        dependency_severity = estimate_dependency_severity(C)
        if dependency_severity <= 1:
            dependency_discount = 0.85
        elif dependency_severity <= 2:
            dependency_discount = 0.70
        else:
            dependency_discount = 0.55

        # 若D中字段密度高→依赖风险低→折扣减少
        field_density = 0.0
        if C.archetypes and D:
            field_density = sum(1 for X in D if X.name != C.name and X.archetypes & C.archetypes) / len(D)
        risk_mitigation = min(0.30, field_density * 0.6)
        dependency_discount += risk_mitigation
        dependency_discount = min(1.0, dependency_discount)

        return dependency_discount

    # === 主动贡献型溢价 ===
    elif causal_role == CausalRole.ACTIVE_SUPPORTER:
        supporter_scope = estimate_supporter_scope(C, D)
        if supporter_scope >= 6:
            return 1.30
        elif supporter_scope >= 3:
            return 1.20
        else:
            return 1.10

    # === 条件性终端折扣 ===
    elif causal_role == CausalRole.CONDITIONAL_TERMINAL:
        p_condition_met = estimate_condition_satisfaction(C, D)
        return 0.5 + 0.5 * p_condition_met

    # === 自足型 / 中性：无不对称修正 ===
    return 1.0


# ===== P52-ARCH-1: synergy_rebate填充 =====

def _populate_cost_synergy_rebate(card, deck):
    """P52-ARCH-1: 为每个CostAtom填充synergy_rebate
    
    synergy_rebate ∈ [0, 0.40] 反映"cost动作可触发D中其他卡的TI价值"
    计算逻辑：
      1. 检查cost.triggers_ti_events中每个事件的触发类型
      2. 统计D中有多少卡的ON_*触发条件与此匹配
      3. 综合匹配密度和scope特异性计算synergy_rebate
    """
    if not deck:
        return
    
    # cost→TI触发类型映射
    # P60-TI-ALIGN: 补充ON_SENT_TO_GY_BY_OWN、ON_BANISHED_FROM_FIELD、ON_BANISHED_FROM_GY、ON_DESTROYED_BY_OWN
    cost_event_to_tc = {
        "TRIBUTE": ["ON_TRIBUTED"],
        "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN"],
        "DESTROY": ["ON_DESTROYED", "ON_DESTROYED_BY_OWN"],
        "BANISH": ["ON_BANISHED"],
        "BANISH_FROM_FIELD": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD"],
        "BANISH_FROM_GY": ["ON_BANISHED", "ON_BANISHED_FROM_GY"],
        "DISCARD": ["ON_DISCARD"],
        "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
        "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
        "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
        "REMOVE_COUNTERS": [],  # 指示物移除通常不触发其他卡
    }
    
    D_size = max(len(deck), 1)
    
    for eff in card.effects:
        for cost in eff.costs:
            # synergy_rebate已被cost_as_effect设置的高值覆盖时跳过
            if cost.synergy_rebate > 0.0:
                continue
            
            matched_count = 0
            for event in cost.triggers_ti_events:
                expected_tcs = cost_event_to_tc.get(event.event_type, [])
                if not expected_tcs:
                    continue
                for other in deck:
                    if other.name == card.name:
                        continue
                    for o_eff in other.effects:
                        tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, "name") else ""
                        if tc_name in expected_tcs:
                            # 检查scope匹配
                            scope_match = True
                            if event.target_scope:
                                scope_match = any(
                                    sc.scope_type == "CARD_TYPE" and sc.value in ("MONSTER", "CONTINUOUS_ST", "CONTINUOUS_SPELL", "CONTINUOUS_TRAP", "ANY")
                                    for sc in event.target_scope
                                ) or True  # 若scope过于宽泛也计入
                            if scope_match:
                                matched_count += 1
                                break
            
            # 归一化synergy_rebate ∈ [0, 0.40]
            # matched_count/D_size: 触发密度
            # 0.40为最大rebate（即成本参与触发其他卡的最大折扣）
            density = min(matched_count / max(D_size, 1), 0.5)
            cost.synergy_rebate = min(density * 0.40 * 2.0, 0.40)  # ×2归一化


# ===== P52-ARCH-2: cost→TI桥接层 =====

def _calc_cost_synergy_bonus(card, deck):
    """补充7: SYN维度——C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分。

    P52-ARCH-1: 同时填充CostAtom.synergy_rebate（成本可触发D中其他卡的TI价值）。
    P52-ARCH-2: cost→TI桥接层。
    P54-FIX-2: 扩展为同时覆盖主动利用。

    spec §补充7 实现对照：
    - cost_matches_trigger → 检查cost原子是否能触发指定效果（含alternative_trigger和scope匹配）
    - get_effect_raw_value → 获取效果的原始ICP价值作为triggered_value
    - 传导率: 固定0.20（20%）
    - 聚合: clamp(bonus, 0.0, 3.0)
    """
    bonus = 0.0
    # P52-ARCH-1: 为每个cost原子计算并填充synergy_rebate
    _populate_cost_synergy_rebate(card, deck)

    # spec §补充7: 核心三重循环
    for eff in card.effects:
        for cost in eff.costs:
            # P52-ARCH-4: cost_as_effect_flag——"成本即价值"标记
            # TI匹配时cost权重≥effect权重
            cost_weight_boost = 1.5 if cost.cost_as_effect_flag else 1.0
            for other in deck:
                if other.name == card.name:
                    continue
                for o_eff in other.effects:
                    # 使用cost_matches_trigger检查cost是否匹配X的触发条件
                    if cost_matches_trigger(cost, o_eff, other):
                        # X被触发效果的价值 * 20%传导率
                        triggered_value = get_effect_raw_value(other, o_eff)
                        # 字段协同加成（额外信号，不违反spec核心公式）
                        archetype_bonus = 1.0
                        if card.archetypes & other.archetypes:
                            archetype_bonus = 1.5
                        bonus += triggered_value * 0.20 * cost_weight_boost * archetype_bonus

    # P54-FIX-2: 主动利用路径
    bonus += calculate_active_utilization_synergy(card, deck)

    # 聚合: clamp(bonus, 0.0, 3.0) per spec §补充7
    return clamp(bonus, 0.0, 3.0)


# ===== 补充7: cost_synergy_bonus 公开API =====

def calculate_cost_synergy_bonus(C: Card, D: List[Card]) -> float:
    """补充7: SYN维度——C的费用操作触发D中其他卡(X)的正面效果时，产生协同加分

    Args:
        C: 目标卡（发起cost操作）
        D: 己方卡组

    Returns:
        协同加分 ∈ [0.0, 3.0]
    """
    return _calc_cost_synergy_bonus(C, D)


def _calc_pendulum_scale_synergy(card, deck):
    if card.pendulum_scale is None: return 0.0
    scale = card.pendulum_scale
    plvls = []; osc = []
    for o in deck:
        if o.pendulum_scale is not None:
            if o.level: plvls.extend([o.level]*3)
            if o.name != card.name: osc.append(o.pendulum_scale)
    if not plvls: return 0.0
    mn = min(scale, min(osc, default=scale))
    mx = max(scale, max(osc, default=scale))
    cov = sum(1 for l in plvls if mn < l < mx)
    covr = cov/len(plvls) if plvls else 0
    cb = 0.3 if any(s==13-scale for s in osc) else 0.0
    eb = 0.2 if scale<=2 or scale>=11 else 0.0
    return min(covr*2.0+cb+eb, 2.5)


# ===== §5.1 卡组策略类型判定 =====

def _compute_density_metrics(deck: List[Card]) -> Dict[str, float]:
    """计算D的7项密度指标，供strategy_classification使用。

    指标:
    - ss_density: D中平均每张卡的SS原子数
    - search_density: D中平均每张卡的SEARCH原子数
    - negation_density: D中平均每张卡的NEGATE+REMOVAL(SS≥2)原子数
    - mill_density: D中平均每张卡的MILL原子数
    - protection_density: D中平均每张卡的PROTECTION原子数
    - burn_density: D中平均每张卡的LP_DAMAGE原子数
    - median_atk: D中怪兽卡的ATK中位数
    """
    if not deck:
        return {
            'ss_density': 0.0, 'search_density': 0.0, 'negation_density': 0.0,
            'mill_density': 0.0, 'protection_density': 0.0, 'burn_density': 0.0,
            'median_atk': 0.0,
        }

    total_ss = 0
    total_search = 0
    total_negation = 0
    total_mill = 0
    total_protection = 0
    total_burn = 0
    monster_atks: List[int] = []

    for c in deck:
        card_ss = 0
        card_search = 0
        card_negation = 0
        card_mill = 0
        card_protection = 0
        card_burn = 0

        for e in c.effects:
            for a in e.atoms:
                at = a.type or ''
                if at.startswith('SS_') or at == 'SS_TOKEN':
                    card_ss += a.quantity
                if at.startswith('SEARCH') or at == 'SELECT_ADD_TO_HAND':
                    card_search += a.quantity
                if (at.startswith('NEGATE') or
                    at in ('DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE',
                           'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS')):
                    if e.spell_speed >= 2:
                        card_negation += a.quantity
                if at.startswith('MILL'):
                    card_mill += a.quantity
                if ('IMMUNE' in at or 'PROTECTION' in at or
                    at.startswith('DESTROY_SUBSTITUTE') or 'UNAFFECTED' in at):
                    card_protection += a.quantity
                if at in ('LP_DAMAGE', 'LP_DAMAGE_HALF', 'LP_DAMAGE_PERCENT',
                          'LP_DAMAGE_QUARTER'):
                    card_burn += a.quantity

        total_ss += card_ss
        total_search += card_search
        total_negation += card_negation
        total_mill += card_mill
        total_protection += card_protection
        total_burn += card_burn

        if c.card_type == CardType.MONSTER and c.atk is not None:
            monster_atks.append(c.atk)

    n = len(deck)
    median_atk = 0.0
    if monster_atks:
        sorted_atks = sorted(monster_atks)
        mid = len(sorted_atks) // 2
        if len(sorted_atks) % 2 == 0:
            median_atk = (sorted_atks[mid - 1] + sorted_atks[mid]) / 2.0
        else:
            median_atk = float(sorted_atks[mid])

    return {
        'ss_density': total_ss / n,
        'search_density': total_search / n,
        'negation_density': total_negation / n,
        'mill_density': total_mill / n,
        'protection_density': total_protection / n,
        'burn_density': total_burn / n,
        'median_atk': median_atk,
    }


def classify_deck_strategy(deck: List[Card]) -> str:
    """§5.1 卡组策略类型判定。

    基于D的7项密度指标，按优先级判定策略类型。
    若符合多条 → 选择指标最极端的那条。

    返回: COMBO / CONTROL / AGGRO / BURN / MILL_STRATEGY / MIDRANGE
    """
    metrics = _compute_density_metrics(deck)

    ss = metrics['ss_density']
    search = metrics['search_density']
    negation = metrics['negation_density']
    mill = metrics['mill_density']
    protection = metrics['protection_density']
    burn = metrics['burn_density']
    atk = metrics['median_atk']

    matching: List[Tuple[str, float]] = []

    # COMBO（展开型）
    if ss > 1.0 and search > 0.3 and negation > 0.2:
        matching.append(('COMBO', ss))

    # CONTROL（控制型）
    if negation > 0.8 and protection > 0.3:
        matching.append(('CONTROL', negation))

    # AGGRO（强攻型）
    if atk > 2000 and ss < 1.0:
        matching.append(('AGGRO', atk))

    # BURN（烧血型）
    if burn > 0.5:
        matching.append(('BURN', burn))

    # MILL_STRATEGY（削卡型）
    if mill > 0.3:
        matching.append(('MILL_STRATEGY', mill))

    if not matching:
        return 'MIDRANGE'

    # 若符合多条 → 选择指标最极端的那条
    # 对每个匹配的策略，使用其触发条件的指标值作为极端性度量
    matching.sort(key=lambda x: -x[1])
    return matching[0][0]


# ===== P60-TI-ALIGN: atom_matches_trigger =====
# spec §2.4.2 核心判定：效果产出（atom）与触发条件（trigger_condition）的匹配

# atom→trigger条件映射表（反向：从atom type到可匹配的TriggerCondition）
_ATOM_TO_TRIGGER_MAP: Dict[str, List[str]] = {
    # SS系列
    "SS_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_BANISH": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_FROM_EXTRA_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_HAND_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_BANISH": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_SELF_FROM_PENDULUM_ZONE": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_TOKEN": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "SS_UNSPECIFIED": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    # 特定召唤方式 → 同时匹配泛用和具体
    "FUSION_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_FUSION_SUMMON"],
    "SYNCHRO_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_SYNCHRO_SUMMON"],
    "XYZ_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_XYZ_SUMMON"],
    "LINK_SUMMON": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_LINK_SUMMON"],
    "SS_RITUAL_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_RITUAL_SUMMON"],
    "SS_RITUAL_FROM_HAND_NO_SPELL": ["ON_RITUAL_SUMMON"],
    "SS_RITUAL_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON", "ON_RITUAL_SUMMON"],
    # 去除
    "DESTROY": ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED", "ON_BATTLE_DESTROYED_OPPONENT_MONSTER", "ON_SENT_TO_GY"],
    "DESTROY_MASS": ["ON_DESTROYED", "ON_EFFECT_DESTROYED"],
    "DESTROY_MULTI": ["ON_DESTROYED"],
    # P60-TI-ALIGN: BANISH匹配所有ON_BANISHED_*子类型（spec §2.4.2 atom→trigger表）
    # 子类型匹配受source_locations约束检查（见atom_matches_trigger中的BANISH来源校验）
    "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_GY",
               "ON_BANISHED_FROM_HAND_GY", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_DECK"],
    "BANISH_FACEDOWN": ["ON_BANISHED"],
    "BOUNCE": ["ON_RETURNED_TO_HAND"],
    "SPIN": ["ON_RETURNED_TO_DECK"],
    "SEND_TO_GY": ["ON_SENT_TO_GY"],
    "TRIBUTE": ["ON_TRIBUTED"],
    # 抽卡/检索
    "DRAW_PURE": ["ON_DRAW"],
    "DRAW_AND_REVEAL": ["ON_DRAW"],
    "DRAW_THEN_DISCARD": ["ON_DRAW"],
    "DRAW_THEN_RETURN": ["ON_DRAW"],
    "DRAW_THEN_BANISH": ["ON_DRAW"],
    "DRAW_UNTIL": ["ON_DRAW"],
    "PER_TURN_DRAW": ["ON_DRAW"],
    "SEARCH_EXACT_NAME": ["ON_ADDED_TO_HAND"],
    "SEARCH_ARCHETYPE": ["ON_ADDED_TO_HAND"],
    "SEARCH_RACE": ["ON_ADDED_TO_HAND"],
    "SEARCH_ATTRIBUTE": ["ON_ADDED_TO_HAND"],
    "SEARCH_LEVEL": ["ON_ADDED_TO_HAND"],
    "SEARCH_ANY_MONSTER": ["ON_ADDED_TO_HAND"],
    "SEARCH_ANY_CARD": ["ON_ADDED_TO_HAND"],
    "SELECT_ADD_TO_HAND": ["ON_ADDED_TO_HAND"],
    "SEARCH_ATK_DEF": ["ON_ADDED_TO_HAND"],
    "SEARCH_MULTI": ["ON_ADDED_TO_HAND"],
    "SEARCH_BY_MONSTER_CARD_TYPE": ["ON_ADDED_TO_HAND"],
    # 丢弃/堆墓
    "MILL_DECK_EXACT": ["ON_SENT_TO_GY"],
    "MILL_DECK_RANGE": ["ON_SENT_TO_GY"],
    "MILL_DECK_TOP": ["ON_SENT_TO_GY"],
    "MILL_HAND": ["ON_SENT_TO_GY", "ON_DISCARD"],
    "MILL_OPPONENT_DECK": ["ON_SENT_TO_GY"],
    # LP
    "LP_DAMAGE": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_DAMAGE_EQUAL_TO_ATK": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_DAMAGE_EFFECT": ["ON_EFFECT_DAMAGE"],
    "LP_DAMAGE_SCALED": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
    "LP_RECOVER": ["ON_LP_CHANGE"],
    # PLACE系列（特殊召唤变体）
    "PLACE_FROM_DECK": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_HAND": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_DECK_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    "PLACE_FROM_HAND_DECK_GY": ["ON_SPECIAL_SUMMON", "ON_SUMMON"],
    # 战斗
    "DIRECT_ATTACK": ["ON_BATTLE_DAMAGE"],
    "MULTI_ATTACK": ["ON_BATTLE_DAMAGE"],
    "EXTRA_ATTACK": ["ON_BATTLE_DAMAGE"],
    # P60-TI-ALIGN: LP_BATTLE_DAMAGE——给予战斗伤害→ON_BATTLE_DAMAGE（spec §2.4.2 atom→trigger表）
    "LP_BATTLE_DAMAGE": ["ON_BATTLE_DAMAGE"],
    # XYZ素材
    "ATTACH_AS_XYZ_MATERIAL": ["ON_ATTACHED_AS_XYZ_MATERIAL"],
    # 装备
    "EQUIP_FROM_FIELD_TO_SELF": ["ON_EQUIPPED"],
    "EQUIP_TRANSFER": ["ON_EQUIPPED"],
    "EQUIP_SELF": ["ON_EQUIPPED"],
    # 攻击宣言锁定
    "ATTACK_LOCK_TARGET": ["ON_ATTACK_DECLARED"],
    # 自毁类
    "SELF_DESTRUCT_AS_CONSEQUENCE": ["ON_DESTROYED"],
    "PASSIVE_CONDITIONAL_SELF_DESTROY": ["ON_DESTROYED"],
    # 其他（无直接触发条件）
    "LEVEL_CHANGE": [],
    "LEVEL_CHANGE_SELF": [],
    "LEVEL_CHANGE_OTHER": [],
    "BATTLE_POSITION_CHANGE": [],
    "ATTRIBUTE_GRANT": [],
    "RACE_GRANT": [],
    "RACE_GRANT_ALL": [],
    # 表示形式变更（触发战斗阶段事件）
    "CHANGE_BATTLE_POSITION": ["ON_BATTLE_PHASE"],
    # 缺失的DRAW变体
    "DRAW_THEN_REVEAL": ["ON_DRAW"],
    "DRAW_PER_TURN": ["ON_DRAW"],
    "TRIGGER_DRAW": ["ON_DRAW"],
    "BOTH_DRAW": ["ON_DRAW"],
    # 缺失的去除变体
    "RULE_DESTROY": ["ON_DESTROYED"],
    "BOUNCE_MASS": ["ON_RETURNED_TO_HAND"],
    "SPIN_TO_BOTTOM": ["ON_RETURNED_TO_DECK"],
    "SELF_RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
    # 无效系列——无效是效果产出，不产生新的触发事件。
    # ON_OTHER_CARD_ACTIVATE 是被无效卡自己的触发条件（如灰流丽自己触发于对方发动效果），
    # 不是无效行为本身产生的事件。
    "NEGATE_EFFECT_AND_DESTROY": [],
    "NEGATE_ACTIVATION": [],
    "NEGATE_ACTIVATION_AND_DESTROY": [],
    "NEGATE_EFFECT_ONLY": [],
    "NEGATE_EFFECT_PERMANENTLY": [],
    "NEGATE_ALL_ON_FIELD": [],
    "NEGATE_SUMMON": ["ON_SPECIAL_SUMMON_ATTEMPT"],
    # 指示物/等级变更（ON_ANY由TI跳过列表处理）
    "COUNTER_PLACE": ["ON_ANY"],
}


def atom_matches_trigger(atom_type: str, trigger_condition_name: str, atom_scopes=None, trigger_scopes=None, destroyed_card_type: str = "", atom_source_locations: Optional[set] = None) -> Tuple[bool, float]:
    """atom_matches_trigger 判定（spec §2.4.2）

    判定C的效果产出（由atom_type表示）是否匹配D中卡X的触发条件。

    Args:
        atom_type: 产出原子类型（如 "SS_FROM_DECK", "DESTROY"）
        trigger_condition_name: 触发条件枚举名（如 "ON_SPECIAL_SUMMON"）
        atom_scopes: 产出scope条件列表（可空，用于精确匹配）
        trigger_scopes: 触发条件scope列表（可空）
        destroyed_card_type: 被破坏的卡片类型（"MONSTER"/"SPELL"/"TRAP"/"ANY"/""），
            用于DESTROY原子的卡片类型匹配修正（spec P0修复）

    Returns:
        (is_match, discount):
            is_match: 是否匹配
            discount: 匹配精度折扣 ∈ [0.0, 1.0]
    """
    from probability_tables import TI_PRECISION_DISCOUNT

    matched_tcs = _ATOM_TO_TRIGGER_MAP.get(atom_type, [])
    if trigger_condition_name not in matched_tcs:
        return False, 0.0

    discount = 1.0

    # destroyed_card_type过滤（spec P0修复：区分"卡被破坏"vs"怪兽被破坏"vs"魔法被破坏"）
    # 若C破坏的是魔法/陷阱卡，而X的触发条件范围限定为"怪兽被破坏时"→不匹配
    if destroyed_card_type and destroyed_card_type != "ANY":
        if destroyed_card_type in ("SPELL", "TRAP") and trigger_scopes:
            # 检查trigger_scopes是否包含MONSTER-only约束
            scopes_text = str(trigger_scopes).upper()
            if "MONSTER" in scopes_text and "SPELL" not in scopes_text and "TRAP" not in scopes_text:
                # trigger范围限定为怪兽，但破坏的是魔法/陷阱→不匹配
                return False, 0.0
        if destroyed_card_type == "MONSTER" and trigger_scopes:
            scopes_text = str(trigger_scopes).upper()
            # 若trigger限定为魔法·陷阱被破坏→不匹配
            if ("SPELL" in scopes_text or "TRAP" in scopes_text) and "MONSTER" not in scopes_text:
                return False, 0.0

    # BANISH source_locations约束检查（spec P25增强·GAP-5）
    # 若C产出的除外事件有来源限定（如FROM_HAND/FROM_GY），
    # 而X触发条件限定为不同来源（如ON_BANISHED_FROM_GY vs HAND来源）→不匹配
    if atom_type == "BANISH" and trigger_condition_name != "ON_BANISHED":
        # 从触发条件名提取隐含来源
        source_from_trigger = ""
        if trigger_condition_name == "ON_BANISHED_FROM_HAND":
            source_from_trigger = "HAND"
        elif trigger_condition_name == "ON_BANISHED_FROM_GY":
            source_from_trigger = "GY"
        elif trigger_condition_name == "ON_BANISHED_FROM_FIELD":
            source_from_trigger = "FIELD"
        elif trigger_condition_name == "ON_BANISHED_FROM_DECK":
            source_from_trigger = "DECK"
        elif trigger_condition_name == "ON_BANISHED_FROM_HAND_GY":
            source_from_trigger = "HAND_GY"
        if source_from_trigger:
            if atom_source_locations:
                atom_loc_upper = {loc.upper() for loc in atom_source_locations}
                if source_from_trigger == "HAND_GY":
                    if not ("HAND" in atom_loc_upper or "GY" in atom_loc_upper):
                        return False, 0.0
                else:
                    if source_from_trigger not in atom_loc_upper:
                        return False, 0.0
            else:
                # 原子无来源信息→保守匹配，应用折扣
                from probability_tables import TI_PRECISION_DISCOUNT
                discount = min(discount, TI_PRECISION_DISCOUNT.get("BANISH_GENERIC_DISCOUNT", 0.7))

    # SS召唤方式子类型折扣（spec：C的产出是"同调召唤"而X的触发条件是ON_SPECIAL_SUMMON→×0.5）
    specific_summon_atoms = {"FUSION_SUMMON", "SYNCHRO_SUMMON", "XYZ_SUMMON", "LINK_SUMMON",
                             "SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_DECK"}
    if atom_type in specific_summon_atoms and trigger_condition_name == "ON_SPECIAL_SUMMON":
        discount = TI_PRECISION_DISCOUNT.get("SUMMON_TYPE_MISMATCH", 0.5)

    # 泛用除外vs来源限定除外折扣（spec：ON_BANISHED（无来源限定）→匹配但×0.7）
    if atom_type == "BANISH" and trigger_condition_name == "ON_BANISHED":
        discount = TI_PRECISION_DISCOUNT.get("BANISH_GENERIC_DISCOUNT", 0.7)

    # TRIGGER_CONSTRAINT过滤后折扣（spec：×0.85）
    if trigger_scopes:
        discount = min(discount, TI_PRECISION_DISCOUNT.get("TRIGGER_CONSTRAINT_FILTERED", 0.85))

    return True, discount


def get_effect_value(target_card: Card, effect: Effect) -> float:
    """估算触发效果的ICP价值（spec TI_score公式中的trigger_value）

    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    若效果无有效原子，返回默认值0.5。

    Args:
        target_card: 被触发卡X（用于上下文，暂未使用）
        effect: 被触发的效果对象

    Returns:
        trigger_value: 该触发效果的ICP价值估值
    """
    value = sum(abs(a.base_value) if a.base_value != 0.0 else 0.5 for a in effect.atoms if a.type)
    if value == 0.0:
        return 0.5
    return value


def get_trigger_probability(atom_type: str, effect: Optional[Effect] = None) -> float:
    """获取触发概率（spec §2.4.2 触发概率表）

    基于C的产出性质和效果类型估算触发概率。

    Args:
        atom_type: 产出原子类型
        effect: C的效果对象（可选，用于判断必发/选发等）

    Returns:
        触发概率 ∈ [0.0, 1.0]
    """
    from probability_tables import TI_TRIGGER_PROBABILITY

    if effect is None:
        return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]

    # 必发效果
    if getattr(effect, 'is_mandatory', False):
        return TI_TRIGGER_PROBABILITY["MANDATORY"]

    # 主动发动且激活后必然产生该产出
    tc_name = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else ''
    ignition_types = {'IGNITION', 'IGNITION_FROM_HAND', 'IGNITION_FROM_PENDULUM_ZONE',
                      'CONDITIONAL_IGNITION_FROM_HAND', 'CONDITIONAL_IGNITION_FROM_GY',
                      'CONDITIONAL_IGNITION_FROM_HAND_GY', 'CONDITIONAL_IGNITION_FROM_BANISH'}
    if tc_name in ignition_types:
        return TI_TRIGGER_PROBABILITY["ACTIVE_CERTAIN"]

    # 需要在对手回合发动的效果
    if getattr(effect, 'spell_speed', 1) >= 2:
        eff_text = (effect.effect_text or '') + (effect.condition_text or '')
        if '对方回合' in eff_text:
            return TI_TRIGGER_PROBABILITY["OPPONENT_TURN"]

    # 需要对手配合（如「对方把怪兽召唤时」）
    if hasattr(effect, 'trigger_constraint') and effect.trigger_constraint:
        ct = effect.trigger_constraint.constraint_type if hasattr(effect.trigger_constraint, 'constraint_type') else ''
        if ct and 'OPPONENT' in ct:
            return TI_TRIGGER_PROBABILITY["OPPONENT_COOPERATION"]

    # 选发但有明确条件
    return TI_TRIGGER_PROBABILITY["OPTIONAL_CONDITIONAL"]


def get_effect_raw_value(target_card: Card, effect: Effect) -> float:
    """
    spec §补充7: 获取效果的原始ICP价值（get_effect_value的spec别名）

    委托给 get_effect_value，保持spec命名一致性。
    取该效果所有原子的base_value绝对值之和作为触发后的价值。
    """
    return get_effect_value(target_card, effect)


def scope_matches_card(scope_cond: ScopeCondition, card: Card) -> bool:
    """
    spec §补充7: 检查卡card是否匹配单个scope条件。

    委托给 icp.match_single_scope，保持spec命名一致性。
    """
    from scoring.icp import match_single_scope
    return match_single_scope(scope_cond, card)


# ===== 补充7: cost_synergy_bonus 辅助函数 =====

def cost_matches_trigger(cost_atom: CostAtom, effect: Effect, card: Card) -> bool:
    """
    spec §补充7: 判断cost原子是否能触发指定效果。

    例：C的COST_TRIBUTE + X的ON_TRIBUTED且scope匹配card自身。
    """
    cost_to_trigger_map = {
        "COST_TRIBUTE":           "ON_TRIBUTED",
        "COST_SEND_TO_GY":        "ON_SENT_TO_GY",
        "COST_DESTROY_OWN":       "ON_DESTROYED",
        "COST_BANISH":            "ON_BANISHED",
        "COST_DISCARD":           "ON_DISCARD",
        "COST_DETACH_XYZ_MATERIAL": "ON_DETACHED_AS_XYZ_MATERIAL",
        "COST_RETURN_TO_HAND":    "ON_RETURNED_TO_HAND",
        "COST_RETURN_TO_DECK":    "ON_RETURNED_TO_DECK",
    }

    expected_trigger = cost_to_trigger_map.get(cost_atom.type)
    if expected_trigger is None:
        return False

    # 检查触发条件匹配
    tc_name = effect.trigger_condition.name if hasattr(effect.trigger_condition, 'name') else str(effect.trigger_condition)
    if tc_name != expected_trigger:
        # 如果是AlternativeTrigger，检查任一子选项
        if effect.alternative_trigger:
            if not any(opt.trigger_condition == expected_trigger
                       for opt in effect.alternative_trigger.triggers):
                return False
        else:
            return False

    # 检查scope匹配（cost操作的对象是否在effect的scope内）
    if effect.atoms:
        has_scope_constraint = False
        for atom in effect.atoms:
            if atom.scopes_groups:
                has_scope_constraint = True
                for scopes in atom.scopes_groups:
                    for scope in scopes:
                        if scope_matches_card(scope, card):
                            return True
        # 有atoms但没有任何scope约束 → 视为泛用触发 → 匹配
        if not has_scope_constraint:
            return True
        return False  # 有scope约束但不匹配
    return True  # 无scope约束 → 泛用触发 → 匹配


# ===== cost→TI桥接：工具函数 =====

def trigger_matches_cost_event(trigger_condition, cost_event_type, event_params):
    """检查X_effect的trigger_condition是否匹配cost_event_type及scope参数

    匹配规则：
    - cost_event_type（如SEND_TO_GY/TRIBUTE/BANISH）映射到trigger_condition
      （如ON_SENT_TO_GY/ON_TRIBUTED/ON_BANISHED）
    - 通过event_params中的target_scope进一步过滤

    Args:
        trigger_condition: X_effect的trigger_condition（TriggerCondition枚举或str）
        cost_event_type: cost动作产生的事件类型字符串（如"SEND_TO_GY"）
        event_params: dict，含target_scope, source_location, owner

    Returns:
        bool
    """
    tc_name = trigger_condition.name if hasattr(trigger_condition, 'name') else str(trigger_condition)
    if not tc_name:
        return False

    # cost事件类型→触发条件枚举名映射
    event_to_tc_map = {
        "TRIBUTE": ["ON_TRIBUTED"],
        "SEND_TO_GY": ["ON_SENT_TO_GY", "ON_SENT_TO_GY_BY_OWN"],
        "DISCARD": ["ON_DISCARD"],
        "BANISH": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD", "ON_BANISHED_FROM_GY",
                     "ON_BANISHED_FROM_HAND", "ON_BANISHED_FROM_HAND_GY",
                     "ON_BANISHED_FROM_DECK"],
        "BANISH_FROM_FIELD": ["ON_BANISHED", "ON_BANISHED_FROM_FIELD"],
        "BANISH_FROM_GY": ["ON_BANISHED", "ON_BANISHED_FROM_GY"],
        "DESTROY": ["ON_DESTROYED", "ON_DESTROYED_BY_OWN"],
        "DETACH_XYZ_MATERIAL": ["ON_DETACHED_AS_XYZ_MATERIAL"],
        "RETURN_TO_HAND": ["ON_RETURNED_TO_HAND"],
        "RETURN_TO_DECK": ["ON_RETURNED_TO_DECK"],
    }
    expected_tcs = event_to_tc_map.get(cost_event_type, [])
    if tc_name not in expected_tcs:
        return False

    # 若event_params含target_scope，可在此做scope级高级过滤
    # （当前实现保持简单，保留扩展点供未来精确scope匹配）
    target_scope = event_params.get('target_scope', [])
    if target_scope:
        # scope过滤可在此强化 — P52-FIX-3/10扩展点
        pass

    return True


def violates_cost_event_constraint(trigger_constraint, cost_atom):
    """检查X_effect的trigger_constraint是否被cost_atom违反

    若X的触发效果有额外约束（如"对方把怪兽特殊召唤时"→需要对手操作），
    但cost_atom是C自身的支付操作（owner=OWN），则可能违反约束。

    Args:
        trigger_constraint: TriggerConstraint对象或None
        cost_atom: CostAtom对象

    Returns:
        bool — True表示违反（不应计入TI），False表示满足
    """
    if trigger_constraint is None:
        return False  # 无约束则默认不违反

    ct = trigger_constraint.constraint_type if hasattr(trigger_constraint, 'constraint_type') else ''

    # 约束要求对手操作，但cost是自己操作 → 违反
    if 'OPPONENT' in ct and 'OWN' in ct:
        # 若同时含双方则不过滤
        return False
    if 'OPPONENT' in ct:
        return True  # cost是己方操作，违反对手操作约束

    # scope级过滤：若约束的scope与cost_atom.scope互斥则违反
    constraint_scope = trigger_constraint.scope if hasattr(trigger_constraint, 'scope') else None
    if constraint_scope and cost_atom.scope:
        cs_type = constraint_scope.scope_type if hasattr(constraint_scope, 'scope_type') else ''
        cs_val = constraint_scope.value if hasattr(constraint_scope, 'value') else ''
        ca_type = cost_atom.scope.scope_type if hasattr(cost_atom.scope, 'scope_type') else ''
        ca_val = cost_atom.scope.value if hasattr(cost_atom.scope, 'value') else ''
        if cs_type == 'CONTROL' and cs_val == 'OPPONENT' and ca_type == 'CONTROL' and ca_val != 'OPPONENT':
            return True

    return False


def get_scope_locations(scopes_groups):
    """从scopes_groups中提取位置信息

    检查scopes_groups中是否有scope_type为LOCATION的条件，
    返回匹配的位置名列表。

    Args:
        scopes_groups: List[List[ScopeCondition]]

    Returns:
        Set[str]
    """
    locations = set()
    for group in scopes_groups:
        for sc in group:
            if hasattr(sc, 'scope_type') and sc.scope_type in (
                'LOCATION', 'SOURCE_LOCATION', 'TARGET_LOCATION'
            ):
                locations.add(sc.value.upper() if hasattr(sc, 'value') and sc.value else '')
    return locations


def get_cost_target_location(cost):
    """确定cost产生的"可利用目标"的位置

    根据cost类型推断目标卡移动到的区域。

    Args:
        cost: CostAtom

    Returns:
        str: 位置名（GY/BANISH/HAND/DECK/FIELD等）
    """
    loc_map = {
        "COST_BANISH_SELF_FROM_GY": "BANISH",
        "COST_BANISH_SELF_FROM_FIELD": "BANISH",
        "COST_BANISH_SELF": "BANISH",
        "COST_BANISH": "BANISH",
        "COST_BANISH_FROM_HAND": "BANISH",
        "COST_BANISH_FROM_DECK_NAMED": "BANISH",
        "COST_SEND_SELF_TO_GY_FROM_HAND": "GY",
        "COST_SEND_TO_GY": "GY",
        "COST_SEND_CONTINUOUS_ST_FROM_FIELD_TO_GY": "GY",
        "COST_DISCARD": "GY",
        "COST_RETURN_TO_HAND": "HAND",
        "COST_RETURN_TO_DECK": "DECK",
        "COST_TRIBUTE": "GY",
        "COST_TRIBUTE_SELF": "GY",
        "COST_DESTROY_OWN": "GY",
        "COST_DETACH_XYZ_MATERIAL": "GY",
        "COST_REMOVE_COUNTERS": "FIELD",
    }
    return loc_map.get(cost.type, "FIELD")


def extract_target_card_info_from_cost(cost, card):
    """从cost原子和C中提取被移动卡的信息

    Args:
        cost: CostAtom
        card: 卡C（Card对象）

    Returns:
        dict: 含card_name, race, attribute, level, archetype等
    """
    info = {
        'card_name': card.name,
        'race': card.race,
        'attribute': card.attribute,
        'level': card.level,
        'archetype': list(card.archetypes)[0] if card.archetypes else '',
        'card_type': card.card_type.name if hasattr(card.card_type, 'name') else '',
    }
    # 若cost的scope约束指明了特定卡名，则覆盖
    if cost.scope_constraints:
        for sc in cost.scope_constraints:
            if hasattr(sc, 'scope_type') and sc.scope_type == 'EXACT_NAME':
                info['card_name'] = sc.value if hasattr(sc, 'value') else info['card_name']
            if hasattr(sc, 'scope_type') and sc.scope_type == 'ARCHETYPE':
                info['archetype'] = sc.value if hasattr(sc, 'value') else info['archetype']
    return info


def effect_uses_location_as_source(effect, location):
    """判断效果是否以指定位置为操作源（spec P54-FIX-2 语义）

    例：伽拉忒亚效果②"以自己除外状态的1只机械族怪兽为对象"
    → 检测到location='BANISH'且atom.source_locations含BANISH
    或atom.targets_how==OBJECT且atom.scopes_groups含BANISH位置。

    Args:
        effect: Effect对象
        location: str（如"GY" / "BANISH" / "HAND" / "DECK"）

    Returns:
        bool
    """
    loc_upper = location.upper()
    for atom in effect.atoms:
        if hasattr(atom, 'source_locations') and atom.source_locations:
            if loc_upper in {s.upper() for s in atom.source_locations}:
                return True
        # 检测取对象路径："以[N区域]的[scope]为对象"
        if hasattr(atom, 'targets_how') and atom.targets_how == TargetType.OBJECT:
            scope_locs = get_scope_locations(getattr(atom, 'scopes_groups', []))
            if loc_upper in scope_locs:
                return True
        # 检测target_location字段
        if hasattr(atom, 'target_location') and atom.target_location:
            if loc_upper in atom.target_location.upper():
                return True
    return False


def scope_matches_target_card(scope, target_card_info):
    """检查scope是否匹配目标卡信息（spec P54-FIX-2）

    Args:
        scope: ScopeCondition或list[ScopeCondition]
        target_card_info: dict（含card_name, race, attribute, level, archetype）

    Returns:
        bool
    """
    scopes = scope if isinstance(scope, list) else [scope]
    for sc in scopes:
        st = sc.scope_type if hasattr(sc, 'scope_type') else ''
        sv = sc.value if hasattr(sc, 'value') else ''
        if st == 'EXACT_NAME' and sv and sv == target_card_info.get('card_name', ''):
            return True
        if st == 'ARCHETYPE' and sv and sv == target_card_info.get('archetype', ''):
            return True
        if st == 'RACE' and sv and sv.upper() == target_card_info.get('race', '').upper():
            return True
        if st == 'ATTRIBUTE' and sv and sv.upper() == target_card_info.get('attribute', '').upper():
            return True
        if st == 'CARD_TYPE' and sv and sv.upper() == target_card_info.get('card_type', '').upper():
            return True
    return False


def estimate_expected_targets(effect, location, deck):
    """估算D中满足effect的scope且在指定位置存在的卡的期望数量（spec P54-FIX-2）

    Args:
        effect: Effect对象
        location: str（如"GY" / "BANISH"）
        deck: List[Card]

    Returns:
        float: 期望数量
    """
    # 收集D中卡的info
    target_info_list = []
    for c in deck:
        info = {
            'card_name': c.name,
            'race': c.race,
            'attribute': c.attribute,
            'level': c.level,
            'archetype': list(c.archetypes)[0] if c.archetypes else '',
            'card_type': c.card_type.name if hasattr(c.card_type, 'name') else '',
        }
        # 检查effect的scope（取第一个有效scope组）
        for atom in effect.atoms:
            scopes = getattr(atom, 'scopes_groups', [])
            for group in scopes:
                if all(scope_matches_target_card([sc], info) for sc in group):
                    target_info_list.append(info)
                    break
            else:
                continue
            break
    # 期望：D中满足scope的卡 × (1/3)（默认约1/3可能在该位置）
    return max(1, len(target_info_list) / 3.0)


def calculate_reachability_for_target(card, target_location, effect):
    """计算C的cost使目标卡到达指定位置后，effect能利用该目标的可达性

    Args:
        card: 卡C
        target_location: str
        effect: D中卡的效果

    Returns:
        float: 可达性因子 ∈ [0, 1]
    """
    # 默认可达性=0.75（大多数情况下，cost将卡移至某位置后，
    # 该位置对D中其他效果是可操作的）
    reachability = 0.75
    # 若位置为BANISH，可达性略低于GY
    if target_location.upper() == "BANISH":
        reachability = 0.65
    # 若effect有source_locations限定，验证
    for atom in effect.atoms:
        src_locs = getattr(atom, 'source_locations', None)
        if src_locs and target_location.upper() not in {s.upper() for s in src_locs}:
            return 0.0  # effect不能操作该位置
    return reachability


# ===== P54-FIX-2: calculate_active_utilization_synergy =====

def calculate_active_utilization_synergy(card, deck):
    """计算C的cost动作使目标卡移动到特定位置后，
    D中其他卡可利用该位置目标的额外价值。

    典型场景：
    - 自奏下级怪兽COST_BANISH_SELF_FROM_GY → 将自己从墓地移至除外区
      → 为伽拉忒亚的"以除外区机械族为对象回卡组"效果增加了一个可利用目标
    - COST_SEND_TO_GY（从场上）→ 为D中墓地苏生效果增加了一个苏生目标
    - COST_DISCARD → 为D中墓地回收效果增加了一个目标

    Args:
        card: 目标卡C
        deck: 己方卡组D

    Returns:
        active_util_score ∈ [0.0, 2.0]
    """
    active_util_score = 0.0
    if not deck:
        return 0.0

    for eff in card.effects:
        for cost in eff.costs:
            # 1. 确定cost产生的"可利用目标"的位置
            target_location = get_cost_target_location(cost)
            target_card_info = extract_target_card_info_from_cost(cost, card)

            # 2. 搜索D中所有可利用该位置目标的IGNITION/CONDITIONAL_IGNITION_FROM_*效果
            for other in deck:
                if other.name == card.name:
                    continue
                for o_eff in other.effects:
                    # 检测X是否有以该位置为source_location的效果
                    if not effect_uses_location_as_source(o_eff, target_location):
                        continue

                    # 检查effect scope是否匹配C被移动的卡
                    effect_scope_ok = False
                    for atom in o_eff.atoms:
                        scopes = getattr(atom, 'scopes_groups', [])
                        for group in scopes:
                            if scope_matches_target_card(group, target_card_info):
                                effect_scope_ok = True
                                break
                        if effect_scope_ok:
                            break
                    if not effect_scope_ok:
                        continue

                    # C的cost为X的效果贡献了1个额外目标
                    N_expected = estimate_expected_targets(o_eff, target_location, deck)
                    if N_expected > 0:
                        # 用get_effect_value估算效果价值（复用现有函数）
                        atom_val = get_effect_value(other, o_eff)
                        # C的贡献 = X效果价值的1/N（每增加一个目标，边际价值递减）
                        contribution = atom_val / N_expected
                        contribution *= calculate_reachability_for_target(
                            card, target_location, o_eff
                        )
                        active_util_score += contribution * 0.25  # 主动利用折扣
                        break  # 每个other只计一次

    return min(2.0, active_util_score)


# ===== P52-ARCH-2: get_cost_ti_events / calculate_cost_ti_score =====
# spec §2.4.2 cost→TI桥接层：计算C的cost动作触发的TI价值

def get_cost_ti_events(card: Card) -> List[CostEvent]:
    """C的cost动作产生的TI事件列表（spec §2.4.2 cost_event_to_trigger_map）

    收集C的所有cost原子中的triggers_ti_events并展平返回。
    spec对齐：cost_ti_events = get_cost_ti_events(C)

    Args:
        card: 目标卡C

    Returns:
        CostEvent列表（各CostAtom预建的triggers_ti_events的展平集合）
    """
    events: List[CostEvent] = []
    for eff in card.effects:
        for cost in eff.costs:
            if cost.triggers_ti_events:
                events.extend(cost.triggers_ti_events)
    return events


def calculate_cost_ti_score(card: Card, deck: List[Card]) -> float:
    """计算C的cost动作触发的TI价值（spec §2.4.2 cost_event_to_trigger_map）

    cost动作产生事件→匹配D中其他卡的触发条件→累计TI价值。
    与 _calc_cost_synergy_bonus 互补（后者计算协同折扣，此函数计算绝对TI分值）。

    实现对照 spec chunk (lines 11001-11020)：
    - get_cost_ti_events(C) → 获取C的cost动作产生的TI事件列表
    - trigger_matches_cost_event + event_params → 匹配cost事件类型与X的触发条件
    - violates_cost_event_constraint → 检查X的触发约束是否被cost违反
    - get_effect_value → 估算触发效果的ICP价值
    - get_trigger_probability → 估算触发概率（spec对齐）
    - cost_weight: 固定0.35（spec §2.4.2）

    Args:
        card: 目标卡C
        deck: 己方卡组D

    Returns:
        cost_ti_score ∈ [0.0, 3.0]
    """
    cost_ti_score = 0.0
    if not deck:
        return 0.0

    # 1. 使用get_cost_ti_events获取cost事件列表（spec对齐）
    cost_events = get_cost_ti_events(card)
    if not cost_events:
        return 0.0

    # 2. 从cost事件中收集唯一的事件类型（含scope参数）
    #    构建cost_event_type → (event_params, source_cost)映射
    event_type_to_info = {}
    for eff in card.effects:
        for cost in eff.costs:
            if not cost.triggers_ti_events:
                continue
            for ce in cost.triggers_ti_events:
                et = ce.event_type
                event_params = {
                    'target_scope': ce.target_scope if ce.target_scope else cost.scope_constraints,
                    'source_location': ce.source_location if ce.source_location else cost.source_location,
                    'owner': ce.owner if ce.owner else 'OWN',
                }
                if et not in event_type_to_info:
                    event_type_to_info[et] = {
                        'event_params': event_params,
                        'cost': cost,
                    }

    # 3. 在D中扫描匹配的触发条件（spec伪码的三重循环：cost_event × X × trigger_condition）
    for cost_event_type, info in event_type_to_info.items():
        event_params = info['event_params']
        cost = info['cost']

        for other in deck:
            if other == card:
                continue
            for o_eff in other.effects:
                # 检查X的trigger_condition是否匹配cost_event_type
                if not trigger_matches_cost_event(
                    o_eff.trigger_condition, cost_event_type, event_params
                ):
                    continue

                # 检查X的触发约束是否被cost违反
                if violates_cost_event_constraint(
                    getattr(o_eff, 'trigger_constraint', None), cost
                ):
                    continue

                # 估算触发价值（复用get_effect_value）
                triggered_value = get_effect_value(other, o_eff)

                # trigger_prob: spec对齐—调用get_trigger_probability估算触发概率
                trigger_prob = get_trigger_probability('', o_eff)

                # 传导效率公式：chain_efficiency += triggered_value × trigger_prob × 0.35（spec §2.4.2）
                cost_ti_score += triggered_value * trigger_prob * 0.35

                # 每对cost_event-other只计一次
                break

    return min(3.0, cost_ti_score)
