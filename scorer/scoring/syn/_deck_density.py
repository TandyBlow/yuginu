"""_deck_density — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from database.card_db import TYPE_MONSTER
from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect, ROW_MAIN,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord, iter_effect_groups_full, meta_value,
)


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

        for m, full, atoms in iter_effect_groups_full(c, ROW_MAIN):
            for a in atoms:
                at = a.type or ''
                if at.startswith('SS_') or at == 'SS_TOKEN':
                    card_ss += a.quantity
                if at.startswith('SEARCH') or at == 'SELECT_ADD_TO_HAND':
                    card_search += a.quantity
                if (at.startswith('NEGATE') or
                    at in ('DESTROY', 'BANISH', 'BANISH_FACEDOWN', 'SPIN', 'BOUNCE',
                           'SEND_TO_GY', 'DESTROY_MASS', 'BOUNCE_MASS')):
                    if meta_value(full, 'SPELL_SPEED', 1) >= 2:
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

        if c.ctype & TYPE_MONSTER and c.catk is not None:
            monster_atks.append(c.catk)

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
