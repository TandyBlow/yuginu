"""checks — 由 coherence.py 拆出"""

from database.card_db import TYPE_MONSTER, TYPE_SPELL, TYPE_TUNER
from typing import Dict, List, Optional, Tuple
from model.card import Card, TriggerCondition, has_declaration, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, determine_monster_type

def _check_extra_deck_accessibility(deck: List[Card]) -> Tuple[float, dict]:
    """
    检查额外卡组每张卡是否能在当前主卡组中被实际召唤。
    """
    main_deck = [c for c in deck if c.ctype & TYPE_MONSTER
                 and not (c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK))]

    extra_deck = [c for c in deck
                  if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK)]

    if not extra_deck:
        return 10.0, {'extra_count': 0, 'summonable': 0, 'issues': []}

    # 统计主卡组可用资源
    tuners = [c for c in main_deck if bool(c.ctype & TYPE_TUNER)]
    tuner_levels = [c.clevel for c in tuners if c.clevel]
    non_tuner_levels = [c.clevel for c in main_deck if c.clevel and not bool(c.ctype & TYPE_TUNER)]
    level_counts: Dict[int, int] = {}
    for c in main_deck:
        if c.clevel:
            level_counts[c.clevel] = level_counts.get(c.clevel, 0) + 1

    # 检测融合手段（只统计真正能执行融合召唤的卡）
    fusion_enablers = 0
    for c in deck:
        for _meta, _full, atoms in iter_effect_groups_full(c, ROW_MAIN):
            for a in atoms:
                if a.type == 'FUSION_SUMMON':
                    fusion_enablers += 2  # 融合召唤效果权重更高
        # 检测融合魔法卡（卡名含「融合」且是魔法卡）
        text = getattr(c, 'cdesc', '') or ''
        name = c.cname or ''
        if c.ctype & TYPE_SPELL and ('融合' in name or '融合' in text[:50]):
            fusion_enablers += 1

    summonable = 0
    issues = []

    for ed_card in extra_deck:
        mt = determine_monster_type(ed_card.ctype) or ''
        ok = False

        if mt == 'FUSION':
            if fusion_enablers > 0:
                ok = True
            else:
                issues.append(f'{ed_card.cname}: 无融合手段')

        elif mt == 'SYNCHRO':
            target_lv = ed_card.clevel
            if target_lv and tuners:
                for tl in tuner_levels:
                    needed = target_lv - tl
                    if needed > 0 and level_counts.get(needed, 0) > 0:
                        ok = True
                        break
            if not ok:
                if not tuners:
                    issues.append(f'{ed_card.cname}: 无调整怪兽')
                else:
                    issues.append(f'{ed_card.cname}(Lv{target_lv}): 无匹配等级组合')

        elif mt == 'XYZ':
            target_rank = ed_card.clevel  # XYZ rank stored in level
            if target_rank and level_counts.get(target_rank, 0) >= 2:
                ok = True
            elif target_rank:
                # Check if we can make it via rank-up or similar
                issues.append(f'{ed_card.cname}(R{target_rank}): 同等级怪兽不足2只')
            else:
                ok = True  # generic XYZ, assume summonable

        elif mt == 'LINK':
            # Links are generally easy to summon if you have any monsters
            if len(main_deck) >= ed_card.clink:
                ok = True
            else:
                issues.append(f'{ed_card.cname}: 主卡组怪兽不足')

        if ok:
            summonable += 1

    ratio = summonable / max(len(extra_deck), 1)

    if ratio >= 0.9:
        score = 10.0
    elif ratio >= 0.7:
        score = 8.0 + (ratio - 0.7) * 10  # 8~10
    elif ratio >= 0.5:
        score = 5.0 + (ratio - 0.5) * 15  # 5~8
    elif ratio >= 0.3:
        score = 2.0 + (ratio - 0.3) * 15  # 2~5
    else:
        score = max(1.0, ratio * 6.7)  # 0~2

    return score, {
        'extra_count': len(extra_deck),
        'summonable': summonable,
        'ratio': round(ratio, 2),
        'fusion_enablers': fusion_enablers,
        'tuner_count': len(tuners),
        'issues': issues[:8],
    }


def _check_tribute_accessibility(deck: List[Card]) -> Tuple[float, dict]:
    """
    检查 Lv5+ 上级怪兽是否有足够的祭品/特召来源。
    """
    tribute_needs = 0  # 需要的祭品总数
    tribute_support = 0  # 祭品支援点数

    for c in deck:
        if not (c.ctype & TYPE_MONSTER):
            continue
        if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
            continue
        if has_declaration(c, "CANNOT_NORMAL_SUMMON"):
            continue

        level = c.clevel or 0
        if level >= 7:
            tribute_needs += 2
        elif level >= 5:
            tribute_needs += 1

    # 统计祭品支援
    for c in deck:
        text = (getattr(c, 'cdesc', '') or '') + (c.cname or '')
        # Token 生成
        for _meta, _full, atoms in iter_effect_groups_full(c, ROW_MAIN):
            for a in atoms:
                if a.type == 'SS_TOKEN':
                    tribute_support += a.quantity
        # 特殊召唤自身（可作祭品）
        has_self_ss = any(
            a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY')
            for _meta, _full, atoms in iter_effect_groups_full(c, ROW_MAIN) for a in atoms
        )
        if has_self_ss and (c.clevel or 0) <= 4:
            tribute_support += 1
        # 追加通召（Step A-5: ADDITIONAL_NORMAL_SUMMON_GRANT 声明原子读）
        if has_declaration(c, "ADDITIONAL_NORMAL_SUMMON_GRANT"):
            tribute_support += 2
        # 代替解放
        if '可以作为' in text and '解放' in text and '代替' in text:
            tribute_support += 1

    if tribute_needs == 0:
        return 10.0, {'tribute_needs': 0, 'tribute_support': tribute_support}

    ratio = tribute_support / max(tribute_needs, 1)

    if ratio >= 1.5:
        score = 10.0
    elif ratio >= 1.0:
        score = 8.0 + (ratio - 1.0) * 4  # 8~10
    elif ratio >= 0.5:
        score = 5.0 + (ratio - 0.5) * 6  # 5~8
    elif ratio >= 0.25:
        score = 2.0 + (ratio - 0.25) * 12  # 2~5
    else:
        score = max(1.0, ratio * 8)  # 0~2

    return score, {
        'tribute_needs': tribute_needs,
        'tribute_support': tribute_support,
        'ratio': round(ratio, 2),
    }
