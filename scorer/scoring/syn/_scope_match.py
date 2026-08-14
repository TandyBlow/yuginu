"""_scope_match — 由 syn.py 拆出(含 3 巨函数手术产物)"""

from typing import Dict, List, Optional, Set, Tuple

from model.card import (
    Card, Effect, TriggerCondition, AtomEffect,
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
        hit = sv in target_card.carchetypes
    elif st == "RACE":
        hit = sv in target_card.crace
    elif st == "ATTRIBUTE":
        if not sv:  # P69522668-FIX: empty value = dynamic attribute qualifier (e.g. "相同属性"), match any
            hit = True
        else:
            hit = sv in target_card.cattr
    elif st == "EXACT_NAME":
        hit = sv == target_card.cname
    elif st == "MONSTER_CARD_TYPE_SINGLE" and (target_card.ctype & TYPE_MONSTER):
        tm = {'RITUAL':TYPE_RITUAL,'FUSION':TYPE_FUSION,'SYNCHRO':TYPE_SYNCHRO,'XYZ':TYPE_XYZ,'LINK':TYPE_LINK,'PENDULUM':TYPE_PENDULUM,'NORMAL':TYPE_NORMAL,'EFFECT':TYPE_EFFECT}
        hit = bool(target_card.ctype & tm.get(sv, 0))
    elif st == "ABILITY":
        am = {'SPIRIT':bool(target_card.ctype & TYPE_SPIRIT),'TUNER':bool(target_card.ctype & TYPE_TUNER),'GEMINI':bool(target_card.ctype & TYPE_GEMINI),'FLIP':bool(target_card.ctype & TYPE_FLIP),'TOON':bool(target_card.ctype & TYPE_TOON),'UNION':bool(target_card.ctype & TYPE_UNION)}
        hit = bool(am.get(sv, False))
    elif st == "SELF_ONLY":
        hit = sv == target_card.cname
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
