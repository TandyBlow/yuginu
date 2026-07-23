"""
scoring/coherence.py — D₆ 卡组连贯性 (Deck Coherence)

评估卡组作为一个整体的可玩性，而非单卡维度的简单平均。
解决"40张高分单卡拼在一起不能玩"的问题。

四个检查维度:
  1. 通召权竞争 — 太多怪抢每回合唯一的通召权?
  2. 额外卡组可达性 — 融合/同调/超量/链接怪能实际召出来吗?
  3. 祭品充足度 — Lv5+ 上级怪兽有没有足够的祭品来源?
  4. 角色平衡 — Starter/Extender/Handtrap/EndBoard 比例合理吗?

输出: 0~10 连贯性分数 + 对 deck_total 的修正乘数 (0.7~1.0)
"""

from typing import Dict, List, Optional, Tuple
from model.card import Card, CardType, MonsterType, TriggerCondition


def calculate_coherence(deck: List[Card]) -> dict:
    """计算卡组连贯性 (0~10) 及修正乘数"""
    if len(deck) < 10:
        return {'coherence': 10.0, 'checks': {}, 'multiplier': 1.0}

    checks = {}

    # 1. 通召权竞争
    ns_score, ns_detail = _check_normal_summon_competition(deck)
    checks['通召竞争'] = round(ns_score, 1)

    # 2. 额外卡组可达性
    ed_score, ed_detail = _check_extra_deck_accessibility(deck)
    checks['额外可达'] = round(ed_score, 1)

    # 3. 祭品充足度
    tribute_score, tribute_detail = _check_tribute_accessibility(deck)
    checks['祭品充足'] = round(tribute_score, 1)

    # 4. 角色平衡
    role_score, role_detail = _check_role_balance(deck)
    checks['角色平衡'] = round(role_score, 1)

    coherence = sum(checks.values()) / len(checks)
    # 乘数范围 [0.80, 1.00]：轻量修正，主要依赖SYN/ACC区分
    multiplier = round(0.80 + 0.20 * (coherence / 10.0), 3)

    return {
        'coherence': round(coherence, 1),
        'checks': checks,
        'multiplier': multiplier,
        'details': {
            '通召竞争': ns_detail,
            '额外可达': ed_detail,
            '祭品充足': tribute_detail,
            '角色平衡': role_detail,
        }
    }


def _check_normal_summon_competition(deck: List[Card]) -> Tuple[float, dict]:
    """
    统计需要通召权才能出场的怪兽数量。
    每回合只有1次通召权 → 超过15张就需要多回合才能铺开。
    """
    ns_monsters = []
    free_monsters = []  # 不需要通召权的卡

    for c in deck:
        if c.card_type != CardType.MONSTER:
            free_monsters.append(c.name)
            continue
        # 额外卡组怪兽不占通召
        if c.monster_type and c.monster_type.name in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK'):
            free_monsters.append(c.name)
            continue
        # 不能通常召唤 → 不算通召竞争者
        if c.cannot_be_normal_summoned:
            free_monsters.append(c.name)
            continue
        # 有自跳能力 → 可以不用通召出场
        has_self_ss = any(
            a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY',
                       'SS_SELF_FROM_BANISH', 'SS_SELF_FROM_PENDULUM_ZONE')
            for eff in c.effects for a in eff.atoms
        )
        has_ignition_hand = any(
            eff.trigger_condition == TriggerCondition.IGNITION_FROM_HAND
            for eff in c.effects
        )
        if has_self_ss or has_ignition_hand:
            free_monsters.append(c.name)
            continue
        # Lv5+ 需要祭品 → 更严重
        ns_monsters.append(c.name)

    ns_count = len(ns_monsters)
    total = len(deck)
    ns_ratio = ns_count / max(total, 1)

    # 理想: 12~18 张通召怪（含手坑等不占通召的）
    # < 8: 可能缺乏下级站场
    # 8~12: 偏少，但可接受
    # 12~18: 理想
    # 18~25: 偏多，需要3+回合才能全部拍出来
    # > 25: 严重拥堵

    if ns_count <= 8:
        score = 8.0 + ns_count * 0.25  # 8~10
    elif ns_count <= 12:
        score = 9.0 + (ns_count - 8) * 0.25  # 9~10
    elif ns_count <= 18:
        score = 10.0  # ideal
    elif ns_count <= 25:
        score = 10.0 - (ns_count - 18) * 0.3  # 10→7.9
    else:
        score = max(3.0, 7.9 - (ns_count - 25) * 0.5)  # steep drop

    return score, {
        'ns_count': ns_count,
        'ns_ratio': round(ns_ratio, 2),
        'ns_names': ns_monsters[:10],
        'free_count': len(free_monsters),
    }


def _check_extra_deck_accessibility(deck: List[Card]) -> Tuple[float, dict]:
    """
    检查额外卡组每张卡是否能在当前主卡组中被实际召唤。
    """
    main_deck = [c for c in deck if c.card_type == CardType.MONSTER
                 and not (c.monster_type and c.monster_type.name in
                          ('FUSION', 'SYNCHRO', 'XYZ', 'LINK'))]

    extra_deck = [c for c in deck
                  if c.monster_type and c.monster_type.name in
                  ('FUSION', 'SYNCHRO', 'XYZ', 'LINK')]

    if not extra_deck:
        return 10.0, {'extra_count': 0, 'summonable': 0, 'issues': []}

    # 统计主卡组可用资源
    tuners = [c for c in main_deck if c.is_tuner]
    tuner_levels = [c.level for c in tuners if c.level]
    non_tuner_levels = [c.level for c in main_deck if c.level and not c.is_tuner]
    level_counts: Dict[int, int] = {}
    for c in main_deck:
        if c.level:
            level_counts[c.level] = level_counts.get(c.level, 0) + 1

    # 检测融合手段（只统计真正能执行融合召唤的卡）
    fusion_enablers = 0
    for c in deck:
        for eff in c.effects:
            for a in eff.atoms:
                if a.type == 'FUSION_SUMMON':
                    fusion_enablers += 2  # 融合召唤效果权重更高
        # 检测融合魔法卡（卡名含「融合」且是魔法卡）
        text = getattr(c, 'effect_text', '') or ''
        name = c.name or ''
        if c.card_type == CardType.SPELL and ('融合' in name or '融合' in text[:50]):
            fusion_enablers += 1

    summonable = 0
    issues = []

    for ed_card in extra_deck:
        mt = ed_card.monster_type.name if ed_card.monster_type else ''
        ok = False

        if mt == 'FUSION':
            if fusion_enablers > 0:
                ok = True
            else:
                issues.append(f'{ed_card.name}: 无融合手段')

        elif mt == 'SYNCHRO':
            target_lv = ed_card.level
            if target_lv and tuners:
                for tl in tuner_levels:
                    needed = target_lv - tl
                    if needed > 0 and level_counts.get(needed, 0) > 0:
                        ok = True
                        break
            if not ok:
                if not tuners:
                    issues.append(f'{ed_card.name}: 无调整怪兽')
                else:
                    issues.append(f'{ed_card.name}(Lv{target_lv}): 无匹配等级组合')

        elif mt == 'XYZ':
            target_rank = ed_card.level  # XYZ rank stored in level
            if target_rank and level_counts.get(target_rank, 0) >= 2:
                ok = True
            elif target_rank:
                # Check if we can make it via rank-up or similar
                issues.append(f'{ed_card.name}(R{target_rank}): 同等级怪兽不足2只')
            else:
                ok = True  # generic XYZ, assume summonable

        elif mt == 'LINK':
            # Links are generally easy to summon if you have any monsters
            if len(main_deck) >= ed_card.link_rating:
                ok = True
            else:
                issues.append(f'{ed_card.name}: 主卡组怪兽不足')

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
        if c.card_type != CardType.MONSTER:
            continue
        if c.monster_type and c.monster_type.name in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK'):
            continue
        if c.cannot_be_normal_summoned:
            continue

        level = c.level or 0
        if level >= 7:
            tribute_needs += 2
        elif level >= 5:
            tribute_needs += 1

    # 统计祭品支援
    for c in deck:
        text = (getattr(c, 'effect_text', '') or '') + (c.name or '')
        # Token 生成
        for eff in c.effects:
            for a in eff.atoms:
                if a.type == 'SS_TOKEN':
                    tribute_support += a.quantity
        # 特殊召唤自身（可作祭品）
        has_self_ss = any(
            a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY')
            for eff in c.effects for a in eff.atoms
        )
        if has_self_ss and (c.level or 0) <= 4:
            tribute_support += 1
        # 追加通召
        if '通常召唤' in text and ('外加上' in text or '之外' in text or '追加' in text):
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


def _check_role_balance(deck: List[Card]) -> Tuple[float, dict]:
    """
    检查卡组角色分布是否合理。
    """
    from scoring.syn import classify_roles_full

    roles: Dict[str, int] = {}
    for c in deck:
        try:
            for r in classify_roles_full(c, deck):
                roles[r] = roles.get(r, 0) + 1
        except Exception:
            pass

    # 理想角色分布 (40卡卡组)
    targets = {
        'Starter': (6, 12),
        'Extender': (5, 10),
        'Handtrap': (4, 9),
        'EndBoard': (3, 8),
        'BoardBreaker': (2, 6),
        'Searcher': (3, 8),
        'Recovery': (2, 5),
    }

    total_score = 0.0
    checked = 0
    details = {}

    for role, (lo, hi) in targets.items():
        count = roles.get(role, 0)
        if lo <= count <= hi:
            s = 10.0
        elif count < lo:
            s = max(2.0, 10.0 - (lo - count) * 2.0)
        else:
            s = max(2.0, 10.0 - (count - hi) * 1.5)
        total_score += s
        checked += 1
        details[role] = count

    score = total_score / max(checked, 1)
    return score, {'roles': details, 'targets': targets}
