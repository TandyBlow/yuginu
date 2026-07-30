"""_to — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, CardType, MonsterType, Effect, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)

from ._scope_match import _atom_produces_event, _card_in_atom_scope, _get_atom_scope_specificity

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
