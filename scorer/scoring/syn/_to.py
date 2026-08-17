"""_to — 由 syn.py 拆出(含 3 巨函数手术产物)"""


from model.card import get_trigger_condition, TriggerCondition
from model.card import ROW_MAIN, declaration_atoms_by_type, iter_effect_groups, iter_effect_groups_full, all_atoms
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK

from ._scope_match import _card_in_atom_scope

# 框架 §5.3 TO（syn.md:441）：X 含 REMOVAL 原子 + C 额外卡组怪兽 ISD<6 → C 素材更安全出场。
# 集合与 syn/_roles_material.py 的 _lc_removal_types 保持一致。
removal_types = {"DESTROY", "BANISH", "BANISH_FACEDOWN", "SPIN", "BOUNCE",
                 "TRIBUTE", "SEND_TO_GY", "DESTROY_MASS", "BOUNCE_MASS"}

def _calc_to(card, deck):
    """TO_score：D 中其他卡 X 是否触发/支援 C（框架 §5.3，X→C 方向）。

    注意：C 的产出触发 D 中其他卡属于 TI（§5.2，C→X 方向），由 _calc_ti 负责；
    早期 _to.py 曾把同类匹配（C→X）再算一遍并叠上恒等变换折扣，与 TI 重复，已删除。
    """
    score = 0.0

    # === 双向检测：X 的装备操作能否触发 C 的 ON_EQUIPPED ===
    # 反向TO：X的效果包含装备原子（EQUIP_FROM_FIELD_TO_SELF / EQUIP_TRANSFER），
    # 且C有ON_EQUIPPED触发条件时，C可从X的装备操作中受益
    for other in deck:
        if other.cname == card.cname:
            continue
        for _, x_atoms in iter_effect_groups(other, ROW_MAIN):
            for x_atom in x_atoms:
                if x_atom.type in ("EQUIP_FROM_FIELD_TO_SELF", "EQUIP_TRANSFER"):
                    for _, c_full, _ in iter_effect_groups_full(card, ROW_MAIN):
                        if get_trigger_condition(c_full) == TriggerCondition.ON_EQUIPPED:
                            score += 0.5
                            break

    # === 自我检索闭环检测（P20修复） ===
    # 若C有效果检索自身同名卡（SEARCH + is_self_search=True），
    # 且D中C的数量≥2，则形成自维持闭环
    for atom in all_atoms(card, ROW_MAIN):
        if atom.type and atom.type.startswith("SEARCH") and atom.is_self_search:
                copies_in_D = sum(1 for c2 in deck if c2.cname == card.cname)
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
    if card.ctype and card.card_type_name == "MONSTER":
        try:
            from scoring.acc import _calculate_isd
            c_isd = _calculate_isd(card, deck)
        except Exception:
            c_isd = 10.0
        c_difficulty = max(0.0, 10.0 - c_isd)
        if c_difficulty > 0.0:
            for other in deck:
                if other.cname == card.cname:
                    continue
                for _, x_atoms in iter_effect_groups(other, ROW_MAIN):
                    for x_atom in x_atoms:
                        if x_atom.type not in _SS_OTHER_TYPES:
                            continue
                        if not _card_in_atom_scope(card, x_atom):
                            continue
                        locs = x_atom.source_locations
                        if locs:
                            loc_upper = {str(l).upper() for l in locs}
                            is_extra = bool(card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK))
                            # 来源位置与卡组类型一致：额外来源→目标须额外卡组怪兽；
                            # 主卡组(DECK)来源→目标须主卡组怪兽
                            if "EXTRA_DECK" in loc_upper and not is_extra:
                                continue
                            if "DECK" in loc_upper and is_extra:
                                continue
                            loc_rarity = max(_SOURCE_RARITY.get(str(l).upper(), 0.5) for l in locs)
                        else:
                            loc_rarity = 0.5
                        score += c_difficulty * loc_rarity * 1.0

    # 额外卡组怪兽 + ISD < 6 → 素材更安全出场加权
    if card.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
        from scoring.acc import _calculate_isd
        card_isd = _calculate_isd(card, deck)
        if card_isd < 6.0:
            for other in deck:
                if other.cname == card.cname:
                    continue
                for _, x_atoms in iter_effect_groups(other, ROW_MAIN):
                    if any(a.type in removal_types for a in x_atoms):
                        score += 0.3
                        break

    # === 间接资源路径（二层递推） ===
    # X回收魔陷 → 魔陷帮助其他怪兽 → 其他怪兽帮助C
    for other in deck:
        if other.cname == card.cname:
            continue
        for _, x_atoms in iter_effect_groups(other, ROW_MAIN):
            for x_atom in x_atoms:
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
                            if Y.cname in (card.cname, other.cname):
                                continue
                            if any(Y.ceffects):
                                score += 0.3  # 第一层间接路径
                                # 第二层Z
                                for Z in deck:
                                    if Z.cname in (card.cname, other.cname, Y.cname):
                                        continue
                                    if any(Z.ceffects):
                                        score += 0.1  # 二层间接路径
                                        break
                    # RECOVER 调整怪兽 → 调谐价值
                    if scope_matches_tuner:
                        score += 0.3  # 第一层：回收调整帮助同调召唤
                        # 第二层：统计D中可被此调整参与召唤的同调怪兽
                        for synchro in deck:
                            if synchro.cname == card.cname:
                                continue
                            if synchro.ctype & TYPE_SYNCHRO:
                                synchro_icp = sum(
                                    abs(a.base_value)
                                    for a in all_atoms(synchro, ROW_MAIN)
                                    if a.type and a.base_value != 0.0 and not a.is_multiplier
                                )
                                score += min(synchro_icp, 5.0) * 0.05

    # P28: USE_RESTRICTION TO折扣——限制素材路径降级素材中转价值
    # 2026-08-13 迁移：从 ceffects[0] USE_RESTRICTION 声明原子读取（payload 携带限制原文）。
    for atom in declaration_atoms_by_type(card, "USE_RESTRICTION"):
        payload = atom.declaration_payload
        text = payload.text if payload else ""
        if any(kw in text for kw in ['同调素材', '融合素材', '超量素材', '链接素材', 'XYZ素材',
                                      '同调召唤', '融合召唤', '超量召唤', '链接召唤', '连接召唤']):
            score *= 0.7  # TO贡献降低30%
            break
    n_others = max(len(deck) - 1, 1)
    return min(score / n_others * 8.0, 15.0)
