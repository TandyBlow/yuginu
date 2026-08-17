"""_scope_match — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, TriggerCondition, AtomEffect,
    CostAtom, CostEvent, ScopeCondition, TriggerConstraint,
    TargetType, TimingWord,
)
from database.card_db import (TYPE_MONSTER, TYPE_NORMAL, TYPE_EFFECT, TYPE_FUSION,
                              TYPE_SYNCHRO, TYPE_XYZ, TYPE_LINK, TYPE_RITUAL, TYPE_PENDULUM,
                              TYPE_SPIRIT, TYPE_TUNER, TYPE_GEMINI, TYPE_FLIP, TYPE_TOON, TYPE_UNION)


def _atom_produces_event(atom_type, trigger_name):
    from registry.atom_catalog import ATOM_TO_EVENTS
    events = ATOM_TO_EVENTS.get(atom_type, [])
    return trigger_name in events


def _scope_matches(atom, target_card):
    """组间 OR、组内 AND（委托 ICP 规范匹配器 matches）。空 scopes_groups=无限制=匹配。"""
    from scoring.icp import matches
    return matches(target_card, atom.scopes_groups)


def _scope_condition_matches_card(scope, target_card):
    """单个 ScopeCondition 匹配（委托 ICP 规范匹配器，全 scope_type 覆盖）。

    原 SYN 副本仅覆盖部分 scope_type 且组内误用 OR，导致「咒」的 SS_FROM_DECK
    （scope=K9 且 非机械）误覆盖「蛟龙」。现统一委托 ICP 的 match_single_scope。
    """
    from scoring.icp import match_single_scope
    return match_single_scope(scope, target_card)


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
