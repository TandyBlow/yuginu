"""
scoring/syn.py v2 — D₃ 本家协同（增强版）
含scope-aware TI/TO双向匹配、R1~R15角色分类、cost协同bonus、Combo回补
"""

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    FrequencyRestriction,
)
from probability_tables import clamp
from synergy.causal_chain import calculate_chain_bonus


def calculate_syn(card: Card, deck: list[Card],
                  icp_scores: dict[str, float] | None = None,
                  combo_paths: list | None = None) -> float:
    """计算D₃ SYN (0~10)"""
    if icp_scores is None:
        icp_scores = {}

    ti = _calc_ti(card, deck)
    to = _calc_to(card, deck)
    ns = _calc_ns(card, deck)
    role_score = _calc_role_score(card, deck)
    trait_syn = _calc_trait_synergy(card, deck)
    cost_bonus = _calc_cost_synergy_bonus(card, deck)

    # 多层因果链bonus (§5.2-5.3)
    chain_bonus = calculate_chain_bonus(card, deck, max_depth=3)

    # Combo回补
    combo_bonus = 0.0
    if combo_paths:
        from synergy.combo_search import combo_bonus_for_card
        combo_bonus = combo_bonus_for_card(card.name, combo_paths)

    syn = 2.5 + ti + to - ns + role_score + trait_syn + cost_bonus + chain_bonus + combo_bonus
    # 非线性映射：中间段拉开区分度
    syn = _sigmoid_scale(syn)
    return round(clamp(syn, 0, 10), 1)


# ===== 非线性映射 =====

def _sigmoid_scale(x: float) -> float:
    import math
    mid, k = 6.0, 0.4
    return 10.0 / (1.0 + math.exp(-k * (x - mid)))

# ===== TI: D中其他卡的产出触发C的效果 =====

def _calc_ti(card: Card, deck: list[Card]) -> float:
    """Trigger-In: scope-aware — D中卡产生的事件是否在C的监听scope内"""
    score = 0.0
    for eff in card.effects:
        tc_name = eff.trigger_condition.name if hasattr(eff.trigger_condition, 'name') else ""
        if tc_name in {"IGNITION", "IGNITION_FROM_HAND", "PASSIVE", "PASSIVE_SUBSTITUTE",
                       "UNKNOWN", "SUMMON_RULE", "ON_SUMMON", "ON_NORMAL_SUMMON", "ON_ANY",
                       "ON_ACTIVATION_CONDITIONAL", "ON_END_PHASE", "ON_STANDBY_PHASE",
                       "ON_MAIN_PHASE", "ON_BATTLE_PHASE", "CONDITIONAL_IGNITION_FROM_HAND",
                       "CONDITIONAL_IGNITION_FROM_GY", "CONDITIONAL_IGNITION_FROM_HAND_GY",
                       "CONDITIONAL_IGNITION_FROM_BANISH"}:
            continue
        event_to_atoms = {
            "ON_DESTROYED": ["DESTROY"], "ON_EFFECT_DESTROYED": ["DESTROY"],
            "ON_BATTLE_DESTROYED": ["DESTROY"],
            "ON_SENT_TO_GY": ["DESTROY", "SEND_TO_GY", "MILL_DECK_EXACT", "MILL_DECK_RANGE", "MILL_DECK_TOP"],
            "ON_SPECIAL_SUMMON": ["SS_FROM_DECK", "SS_FROM_GY", "SS_FROM_HAND", "SS_SELF_FROM_HAND",
                                   "SS_SELF_FROM_GY", "SS_TOKEN", "FUSION_SUMMON", "SYNCHRO_SUMMON",
                                   "XYZ_SUMMON", "LINK_SUMMON", "SS_RITUAL_FROM_HAND"],
            "ON_BANISHED": ["BANISH", "BANISH_FACEDOWN"],
            "ON_TRIBUTED": ["TRIBUTE"],
            "ON_RETURNED_TO_HAND": ["BOUNCE", "SELF_RETURN_TO_HAND"],
            "ON_RETURNED_TO_DECK": ["SPIN", "SPIN_TO_BOTTOM"],
            "ON_OTHER_CARD_ACTIVATE": ["NEGATE_EFFECT_AND_DESTROY", "NEGATE_EFFECT_ONLY"],
            "ON_ATTACK_DECLARED": ["ATTACK_LOCK_TARGET"],
            "ON_EFFECT_DAMAGE": ["LP_DAMAGE", "LP_DAMAGE_EQUAL_TO_ATK"],
            "ON_LP_CHANGE": ["LP_DAMAGE", "LP_RECOVER"],
            "ON_DRAW": ["DRAW_PURE"], "ON_DISCARD": ["COST_DISCARD"],
            "ON_EQUIPPED": ["EQUIP_FROM_FIELD_TO_SELF", "EQUIP_TRANSFER"],
        }
        expected_atoms = event_to_atoms.get(tc_name, [])
        for other in deck:
            if other.name == card.name: continue
            for o_eff in other.effects:
                for atom in o_eff.atoms:
                    if (atom.type or "") in expected_atoms:
                        if _card_in_atom_scope(card, atom):
                            specificity = _get_atom_scope_specificity(atom)
                            score += 0.4 * specificity
                            if card.archetypes & other.archetypes: score += 0.2
                            # 泛用原子匹配数上限: 防止通用卡在大型卡组中SYN虚高
                            if _get_atom_scope_specificity(atom) < 0.3:
                                score = min(score, score - 0.35 + min(0.35, 0.35 * 3))  # 最多等效3次泛用匹配
                            break
    # 泛用原子匹配上限：防止通用卡在大型卡组中SYN虚高
    generic_matches = sum(1 for other in deck if other.name != card.name
                         for o_eff in other.effects
                         for atom in o_eff.atoms
                         if _get_atom_scope_specificity(atom) < 0.3)
    if generic_matches > 15:
        score *= 0.7  # 超大型卡组中泛用匹配打折

    return min(score, 5.0)


# ===== TO: C的产出触发D中其他卡 =====

def _calc_to(card: Card, deck: list[Card]) -> float:
    """Trigger-Out: scope-aware — C的原子产出是否在D中其他卡的监听scope内
    P47-SYSFIX-GAP15: 新增Protection-TO路径——C通过PASSIVE/持续效果保护scope内的其他卡
    """
    score = 0.0
    # === 传统事件链TO ===
    for eff in card.effects:
        for atom in eff.atoms:
            at = atom.type or ""
            for other in deck:
                if other.name == card.name: continue
                for o_eff in other.effects:
                    tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""
                    if _atom_produces_event(at, tc_name):
                        if _card_in_atom_scope(other, atom):
                            specificity = _get_atom_scope_specificity(atom)
                            score += 0.3 * specificity
                            if card.archetypes & other.archetypes: score += 0.2
                            # 泛用原子匹配数上限: 防止通用卡在大型卡组中SYN虚高
                            if _get_atom_scope_specificity(atom) < 0.3:
                                score = min(score, score - 0.35 + min(0.35, 0.35 * 3))  # 最多等效3次泛用匹配
                            break
    
    # P47-SYSFIX-GAP15: Protection-TO — 授予型保护为其他卡提供生存增强
    # C通过PASSIVE效果保护scope内的队友→提升队友VUL→间接提升ICP
    for eff in card.effects:
        if eff.trigger_condition == TriggerCondition.PASSIVE:
            for atom in eff.atoms:
                at = atom.type or ""
                # 检测授予型保护原子
                if ("IMMUNE" in at or "DESTROY_SUBSTITUTE" == at) and atom.protection_target in ("SCOPE_OTHERS", "SCOPE_ALL"):
                    # 检查scope内有多少队友受益
                    beneficiaries = 0
                    for other in deck:
                        if other.name == card.name: continue
                        if _card_in_atom_scope(other, atom):
                            beneficiaries += 1
                    # 每个受益队友贡献0.25~0.45 SYN TO分
                    prot_value = 0.35 if "IMMUNE" in at else 0.25
                    score += min(beneficiaries * prot_value, 2.0)
                    # 同字段额外溢价
                    field_count = sum(1 for other in deck
                                     if other.name != card.name
                                     and card.archetypes & other.archetypes
                                     and _card_in_atom_scope(other, atom))
                    score += min(field_count * 0.15, 0.6)
    
    return min(score, 5.0)


def _atom_produces_event(atom_type: str, trigger_name: str) -> bool:
    """判断原子产出是否能触发指定事件"""
    event_map = {
        "DESTROY": ["ON_DESTROYED", "ON_EFFECT_DESTROYED", "ON_BATTLE_DESTROYED", "ON_SENT_TO_GY"],
        "DESTROY_MASS": ["ON_DESTROYED", "ON_EFFECT_DESTROYED"],  # P47-SYSFIX
        "BANISH": ["ON_BANISHED"], "BANISH_FACEDOWN": ["ON_BANISHED"],
        "SEND_TO_GY": ["ON_SENT_TO_GY"],
        "SS_FROM_DECK": ["ON_SPECIAL_SUMMON"], "SS_FROM_GY": ["ON_SPECIAL_SUMMON"],
        "SS_SELF_FROM_HAND": ["ON_SPECIAL_SUMMON"], "SS_SELF_FROM_GY": ["ON_SPECIAL_SUMMON"],
        "SS_TOKEN": ["ON_SPECIAL_SUMMON"],
        "FUSION_SUMMON": ["ON_FUSION_SUMMON", "ON_SPECIAL_SUMMON"],
        "SYNCHRO_SUMMON": ["ON_SYNCHRO_SUMMON", "ON_SPECIAL_SUMMON"],
        "XYZ_SUMMON": ["ON_XYZ_SUMMON", "ON_SPECIAL_SUMMON"],
        "LINK_SUMMON": ["ON_LINK_SUMMON", "ON_SPECIAL_SUMMON"],
        "SS_RITUAL_FROM_HAND": ["ON_RITUAL_SUMMON", "ON_SPECIAL_SUMMON"],
        "LP_DAMAGE": ["ON_EFFECT_DAMAGE", "ON_LP_CHANGE"],
        "LP_RECOVER": ["ON_LP_CHANGE"],
        "DRAW_PURE": ["ON_DRAW"], "TRIBUTE": ["ON_TRIBUTED"],
        "SPIN": ["ON_RETURNED_TO_DECK"], "BOUNCE": ["ON_RETURNED_TO_HAND"],
        "BOUNCE_MASS": ["ON_RETURNED_TO_HAND"],  # P47-SYSFIX
        # 新增类型
        "PLACE_FROM_DECK": ["ON_SPECIAL_SUMMON"],  # 放置到场上类似特召事件
        "PLACE_FROM_GY": ["ON_SPECIAL_SUMMON"],
        "EQUIP_FROM_FIELD_TO_SELF": ["ON_EQUIPPED"],
        "EQUIP_TRANSFER": ["ON_EQUIPPED"],
        "NEGATE_EFFECT_AND_DESTROY": ["ON_OTHER_CARD_ACTIVATE"],
        "NEGATE_EFFECT_ONLY": ["ON_OTHER_CARD_ACTIVATE"],
        "NEGATE_SUMMON": ["ON_SPECIAL_SUMMON_ATTEMPT"],
        "ATTACK_LOCK_TARGET": ["ON_ATTACK_DECLARED"],
        "CHANGE_BATTLE_POSITION": ["ON_BATTLE_PHASE"],
        "COUNTER_PLACE": ["ON_ANY"],
        "LEVEL_CHANGE": ["ON_ANY"],
    }
    return trigger_name in event_map.get(atom_type, [])


def _scope_matches(atom: AtomEffect, target_card: Card) -> bool:
    if not atom.scopes_groups:
        return True
    for scopes in atom.scopes_groups:
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else ""
            sv = scope.value if hasattr(scope, 'value') else ""
            if st == "ARCHETYPE" and sv in target_card.archetypes: return True
            if st == "RACE" and sv == target_card.race: return True
            if st == "ATTRIBUTE" and sv == target_card.attribute: return True
            if st == "EXACT_NAME" and sv == target_card.name: return True
            if st == "MONSTER_CARD_TYPE_SINGLE" and target_card.monster_type:
                tm = {'RITUAL':'RITUAL','FUSION':'FUSION','SYNCHRO':'SYNCHRO','XYZ':'XYZ','LINK':'LINK','PENDULUM':'PENDULUM','NORMAL':'NORMAL'}
                if sv == tm.get(target_card.monster_type.name, ''): return True
            if st == "ABILITY":
                am = {'SPIRIT':target_card.is_spirit,'TUNER':target_card.is_tuner,'GEMINI':target_card.is_gemini,'FLIP':target_card.is_flip,'TOON':target_card.is_toon,'UNION':target_card.is_union}
                if am.get(sv, False): return True
            if st == "SELF_ONLY" and sv == target_card.name: return True
    return False

def _card_in_atom_scope(card: Card, atom: AtomEffect) -> bool:
    """检查card是否在atom作用域内; 无scope=泛用, 返回True但调用方应用折扣"""
    if not atom.scopes_groups:
        return True  # 泛用原子 → 匹配所有, 但权重打折
    return _scope_matches(atom, card)

def _get_atom_scope_specificity(atom: AtomEffect) -> float:
    """原子scope具体性。泛用原子被大幅打折以防止通用卡SYN虚高"""
    if not atom.scopes_groups:
        return 0.15  # 完全无scope=极端泛用, 仅15%贡献
    best = 0.3
    for scopes in atom.scopes_groups:
        for scope in scopes:
            st = scope.scope_type if hasattr(scope, 'scope_type') else ""
            if st == "EXACT_NAME": best = max(best, 1.5)
            elif st == "ARCHETYPE": best = max(best, 1.0)
            elif st in ("RACE", "ATTRIBUTE", "MONSTER_CARD_TYPE_SINGLE", "ABILITY"): best = max(best, 0.8)
            elif st == "SELF_ONLY": best = max(best, 0.7)
    return best
def _calc_ns(card: Card, deck: list[Card]) -> float:
    """负协同扣分"""
    ns = 0.0
    if card.card_type == CardType.MONSTER and card.level and card.level <= 4:
        n_competing = sum(
            1 for other in deck
            if other.name != card.name
            and other.card_type == CardType.MONSTER
            and other.level and other.level <= 4
            and not any(a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY")
                       for eff in other.effects for a in eff.atoms)
        )
        ns += min(n_competing * 0.15, 1.5)
    return ns


# ===== 战术角色分类（R1~R15） =====

def _calc_role_score(card: Card, deck: list[Card]) -> float:
    """按R1~R15角色匹配加分"""
    roles = classify_roles_full(card, deck)
    role_scores = {
        "Starter": 1.8, "Extender": 1.2, "Searcher": 1.5,
        "EndBoard": 2.5, "Handtrap": 2.2, "Recovery": 1.0,
        "BoardBreaker": 1.5, "Garnet": -0.8, "Buffer": 0.5,
        "Floodgate": 1.5, "Floater": 0.8, "Tuner": 0.6,
        "GenericMaterial": 0.8, "DrawEngine": 1.0, "FusionPayout": 1.2,
    }
    return sum(role_scores.get(r, 0.0) for r in roles)


def classify_roles_full(card: Card, deck: list[Card]) -> list[str]:
    """R1~R15完整战术角色分类"""
    roles = []

    for eff in card.effects:
        for atom in eff.atoms:
            at = atom.type or ""

            # R1: Starter — 从卡组特召
            if at == "SS_FROM_DECK":
                roles.append("Starter")
            # R2: Extender — 自身从手卡特召
            if at in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_HAND_GY", "SS_SELF_FROM_BANISH"):
                roles.append("Extender")
            # R3: Searcher — 检索
            if at.startswith("SEARCH"):
                roles.append("Searcher")
            # R4: EndBoard — Quick Effect + 阻抗
            if (at.startswith("NEGATE") or at.startswith("LOCK")) and (
                eff.is_quick_effect or eff.spell_speed >= 2
            ):
                roles.append("EndBoard")
            # LOCK 原子也作为软终端
            if at.startswith("LOCK") and eff.trigger_condition.name == "PASSIVE":
                roles.append("EndBoard")
            # 代破 = 软阻抗
            if at == "DESTROY_SUBSTITUTE":
                roles.append("EndBoard")
            # R5: Handtrap — 手卡发动+SS2+阻抗
            if eff.spell_speed >= 2 and at.startswith("NEGATE") and \
               '手卡' in (eff.condition_text + eff.effect_text):
                roles.append("Handtrap")
            # R6: Recovery
            if at.startswith("RECOVER") or at == "SS_SELF_FROM_GY":
                roles.append("Recovery")
            # R7: BoardBreaker — 大量去除
            if at in ("DESTROY", "BANISH", "BANISH_FACEDOWN", "TRIBUTE") and atom.quantity >= 2:
                roles.append("BoardBreaker")
            if at in ("SPIN", "BOUNCE", "SEND_TO_GY") and atom.quantity >= 2:
                roles.append("BoardBreaker")
            # R9: Buffer — ATK增益
            if at.startswith("ATK_GAIN"):
                roles.append("Buffer")
            # R11: Floodgate — 永续LOCK
            if at.startswith("LOCK") and eff.trigger_condition.name == "PASSIVE":
                roles.append("Floodgate")
            # R12: Floater — 遗言
            if at.startswith("SS_FROM") and eff.trigger_condition.name in (
                "ON_DESTROYED", "ON_SENT_TO_GY", "ON_TRIBUTED"
            ):
                roles.append("Floater")

    # 调整检测
    if card.is_tuner:
        roles.append("Tuner")

    # R8: Garnet — 无自跳+被其他卡精确引用
    has_self_ss = any(
        a.type in ("SS_SELF_FROM_HAND", "SS_SELF_FROM_GY", "SS_SELF_FROM_BANISH")
        for eff in card.effects for a in eff.atoms
    )
    has_low_icp = sum(abs(a.base_value) for eff in card.effects for a in eff.atoms) < 1.5
    if not has_self_ss and has_low_icp and card.named_references:
        roles.append("Garnet")

    # R14: DrawEngine — 抽卡
    if any(a.type == "DRAW_PURE" for eff in card.effects for a in eff.atoms):
        roles.append("DrawEngine")

    # R10: RateLimiter — 频率限制型阻抗
    for eff in card.effects:
        if eff.spell_speed >= 2 and eff.frequency_restriction and eff.frequency_restriction.name in (
            "HARD_OPT_CARDNAME", "HARD_OPT_PER_EFFECT"
        ):
            has_disrupt = any(a.type and (a.type.startswith("NEGATE") or a.type.startswith("LOCK"))
                            for a in eff.atoms)
            if has_disrupt:
                roles.append("RateLimiter")
                break

    # R11: SpellTrapRemoval — 魔陷去除特化
    for eff in card.effects:
        for a in eff.atoms:
            if a.type == "DESTROY":  # 检查scope是否限定魔陷
                has_st_scope = any(
                    sg and any(s.scope_type == "CARD_TYPE" and s.value in ("SPELL", "TRAP")
                              for s in sg)
                    for sg in (a.scopes_groups or [])
                )
                if has_st_scope:
                    roles.append("SpellTrapRemoval")

    # R13: GenericMaterialFodder — 泛用素材组件(P37)
    if card.card_type.name == "MONSTER" and not any(
        a.type and a.type.startswith("NEGATE") for eff in card.effects for a in eff.atoms
    ):
        n_archetypes = len(card.archetypes)
        has_good_stats = card.atk and card.atk >= 1500
        is_tuner_fodder = card.is_tuner
        if n_archetypes >= 1 and (has_good_stats or is_tuner_fodder):
            roles.append("GenericMaterial")

    # R15: FusionPayout — 融合终端
    if card.monster_type and card.monster_type.name == "FUSION":
        has_power = any(a.type and a.type.startswith("NEGATE") for eff in card.effects for a in eff.atoms)
        if has_power:
            roles.append("FusionPayout")

    # R16: LinkClimber — 链接攀爬中转件
    if card.monster_type and card.monster_type.name == "LINK":
        if card.link_rating and card.link_rating <= 2:
            roles.append("LinkClimber")

    # R17: RitualSpellProvider — 仪式魔法提供者
    if any(a.type in ("SS_RITUAL_FROM_HAND", "SS_RITUAL_FROM_HAND_NO_SPELL") for eff in card.effects for a in eff.atoms):
        roles.append("RitualProvider")

    # R18: NegateBait — 阻抗诱饵(低价值但吸引对方阻抗)
    has_soft_pressure = (
        (card.atk and card.atk >= 2500) and
        not any(a.type and a.type.startswith("NEGATE") for eff in card.effects for a in eff.atoms) and
        not any(a.type and a.type.startswith("LOCK") for eff in card.effects for a in eff.atoms)
    )
    if has_soft_pressure:
        roles.append("NegateBait")

    # R19: TributeFodder — 祭品提供件
    if any(a.type == "TRIBUTE_SUBSTITUTE_DOUBLE" for eff in card.effects for a in eff.atoms):
        roles.append("TributeFodder")

    # R20: GenericMaterialFodder — 泛用素材件(低等级+好身板)
    if card.card_type.name == "MONSTER" and card.level and card.level <= 4 and card.atk and card.atk >= 1500:
        if not any(a.type and (a.type.startswith("NEGATE") or a.type.startswith("SS_")) for eff in card.effects for a in eff.atoms):
            roles.append("GenericMaterialFodder")

    # R21: SpellRemoval — 魔陷去除
    if any(a.type == "DESTROY" for eff in card.effects for a in eff.atoms) and card.card_type.name == "SPELL":
        roles.append("SpellRemoval")

    # R22: CounterTrap — 反击阻抗
    if card.trap_type and card.trap_type.name == "COUNTER":
        roles.append("CounterTrap")

    return list(set(roles))


# ===== 字段/种族/属性协同 =====

def _calc_trait_synergy(card: Card, deck: list[Card]) -> float:
    """字段/种族/属性/等级协同"""
    score = 0.0
    for other in deck:
        if other.name == card.name:
            continue
        # 共享字段
        shared = card.archetypes & other.archetypes
        score += len(shared) * 0.35
        # 同种族
        if card.race and card.race == other.race:
            score += 0.18
        # 同属性
        if card.attribute and card.attribute == other.attribute:
            score += 0.12
        # 同等级
        if card.level and card.level == other.level:
            score += 0.10
        # 调整↔同调
        if card.is_tuner and other.monster_type == MonsterType.SYNCHRO:
            score += 0.25
        if other.is_tuner and card.monster_type == MonsterType.SYNCHRO:
            score += 0.25

        # "规则上也当作XX卡使用"
        for eff in other.effects:
            if eff.trigger_condition == TriggerCondition.NAME_TREATED_AS_ARCHETYPE:
                score += 0.2

    return min(score, 4.0)


# ===== Cost协同Bonus（P45迁移） =====

def _calc_cost_synergy_bonus(card: Card, deck: list[Card]) -> float:
    """C的cost操作触发D中其他卡正面效果"""
    bonus = 0.0
    cost_trigger_map = {
        "COST_TRIBUTE": "ON_TRIBUTED",
        "COST_SEND_TO_GY": "ON_SENT_TO_GY",
        "COST_DISCARD": "ON_DISCARD",
        "COST_BANISH": "ON_BANISHED",
        "COST_DETACH_XYZ_MATERIAL": "ON_DETACHED_AS_XYZ_MATERIAL",
    }
    for eff in card.effects:
        for cost in eff.costs:
            expected_tc = cost_trigger_map.get(cost.type)
            if not expected_tc:
                continue
            for other in deck:
                if other.name == card.name:
                    continue
                for o_eff in other.effects:
                    tc_name = o_eff.trigger_condition.name if hasattr(o_eff.trigger_condition, 'name') else ""
                    if tc_name == expected_tc:
                        bonus += 0.20
                        break
    return min(bonus, 2.0)


# 前向声明兼容旧接口
def _calculate_ti(card, deck, scores=None): return _calc_ti(card, deck)
def _calculate_to(card, deck, scores=None): return _calc_to(card, deck)
def _calculate_ns(card, deck): return _calc_ns(card, deck)
def _calculate_role_score(card, deck): return _calc_role_score(card, deck)
def _calculate_trait_synergy(card, deck): return _calc_trait_synergy(card, deck)
def _classify_roles(card): return classify_roles_full(card, [])
