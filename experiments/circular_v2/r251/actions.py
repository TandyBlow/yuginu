"""Public action queries over compiled (P,R,C,E,L,T) actions."""
from functools import lru_cache

from . import action_compile as AC
from . import cards as C


@lru_cache(maxsize=4096)
def card_actions(cid):
    return AC.actions_for_card(int(cid))


def action_by_id(cid, eid):
    return AC.compile_effect(int(cid), eid)


def pool_actions(cids):
    out = []
    for cid in sorted(set(int(x) for x in cids)):
        out.extend(card_actions(cid))
    return out


def _match_cap(clause, spec):
    for k, v in (spec or {}).items():
        if k == "cap":
            if clause.get("cap") != v:
                return False
        elif k == "scope_in":
            if clause.get("scope") not in v:
                return False
        elif k == "subtype_in":
            if clause.get("subtype") not in v:
                return False
        elif k == "mode_in":
            if clause.get("mode") not in v:
                return False
        elif clause.get(k) != v:
            return False
    return True


def providers(cids, cap_spec):
    """Actions whose E contains a capability matching cap_spec."""
    out = []
    for a in pool_actions(cids):
        for e in AC.caps_of(a):
            if _match_cap(e, cap_spec):
                out.append({"action": a, "clause": e})
                break
    return out


def resource_providers(cids, subtype):
    out = []
    for a in pool_actions(cids):
        for e in AC.resources_of(a):
            if e.get("subtype") == subtype:
                out.append({"action": a, "clause": e})
                break
    return out


def static_caps(cid):
    from experiments.circular_v2.r25 import cap_cache as CC
    return [c for c in CC.caps_for(int(cid))]


def describe(action):
    return {"id": action.get("id"), "name": action.get("name"),
            "kind": action.get("kind"),
            "P": len(action.get("P") or ()), "R": len(action.get("R") or ()),
            "C": len(action.get("C") or ()), "E": len(action.get("E") or ()),
            "L": len(action.get("L") or ()), "T": len(action.get("T") or ()),
            "unmodeled": action.get("unmodeled")}
