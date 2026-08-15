from model.card import effect_heads
from model.card import get_trigger_condition

"""entrypoint — 由 coherence.py 拆出"""

from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Tuple

from model.card import Card, TriggerCondition, has_declaration, ROW_MAIN, iter_effect_groups_full
from database.card_db import TYPE_FUSION, TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK

from .checks import _check_extra_deck_accessibility, _check_tribute_accessibility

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
        if not (c.ctype & TYPE_MONSTER):
            free_monsters.append(c.cname)
            continue
        # 额外卡组怪兽不占通召
        if c.ctype & (TYPE_FUSION | TYPE_SYNCHRO | TYPE_XYZ | TYPE_LINK):
            free_monsters.append(c.cname)
            continue
        # 不能通常召唤 → 不算通召竞争者
        if has_declaration(c, "CANNOT_NORMAL_SUMMON"):
            free_monsters.append(c.cname)
            continue
        # 有自跳能力 → 可以不用通召出场
        has_self_ss = any(
            a.type in ('SS_SELF_FROM_HAND', 'SS_SELF_FROM_GY', 'SS_SELF_FROM_HAND_GY',
                       'SS_SELF_FROM_BANISH', 'SS_SELF_FROM_PENDULUM_ZONE')
            for _meta, _full, atoms in iter_effect_groups_full(c, ROW_MAIN) for a in atoms
        )
        has_ignition_hand = any(
            get_trigger_condition(m) == TriggerCondition.IGNITION_FROM_HAND
            for m in effect_heads(c, ROW_MAIN)
        )
        if has_self_ss or has_ignition_hand:
            free_monsters.append(c.cname)
            continue
        # Lv5+ 需要祭品 → 更严重
        ns_monsters.append(c.cname)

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
