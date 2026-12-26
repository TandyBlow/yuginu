"""F(S,H): reachable capability sets and counterfactual joint-gain criteria."""
from itertools import combinations

ZONE_FROM = {"search": "DECK", "to_hand": "DECK", "send_to_grave": "DECK",
             "summon_deck": "DECK", "set_szone": "DECK", "revive": "GRAVE",
             "discard": "HAND", "discard_effect": "HAND",
             "summon_from_hand": "HAND", "summon_self": "HAND",
             "normal_summon": "HAND", "special_summon_other": "DECK",
             "destroy": "FIELD", "banish": "FIELD", "to_deck": "FIELD"}
ZONE_TO = {"search": "HAND", "to_hand": "HAND", "send_to_grave": "GRAVE",
           "summon_deck": "FIELD", "set_szone": "SZONE", "revive": "FIELD",
           "discard": "GRAVE", "discard_effect": "GRAVE",
           "summon_from_hand": "FIELD", "summon_self": "FIELD",
           "normal_summon": "FIELD", "special_summon_other": "FIELD",
           "destroy": "GRAVE", "banish": "REMOVED", "to_deck": "DECK",
           "draw": "HAND"}


def init_state(hand, deck=(), extra=(), grave=(), field=(), removed=()):
    return {"hand": set(hand), "deck": set(deck), "extra": set(extra),
            "grave": set(grave), "field": set(field), "removed": set(removed),
            "szone": set(), "normal_used": False, "extra_used": set(),
            "events": set(), "applied": set(), "draws": 0}


def _copy(st):
    return {k: (set(v) if isinstance(v, set) else v) for k, v in st.items()}


def apply_effect(e, st, allow_opponent=False):
    """Apply one tactic effect to abstract state; None when not applicable."""
    if e.get("opponent") and not allow_opponent:
        return None
    if e.get("normal") and st["normal_used"]:
        return None
    hand_need = set(e.get("hand_need") or ())
    if not hand_need <= st["hand"]:
        return None
    for cid in e.get("deck_need") or ():
        zones = {z["zone"] for z in e.get("zone_need") or ()
                 if z["cid"] == cid}
        if not zones and cid not in st["deck"]:
            return None
    for z in e.get("zone_need") or ():
        cid, zn = z["cid"], str(z["zone"]).upper()
        if zn == "DECK" and cid not in st["deck"]:
            return None
        if zn == "GRAVE" and cid not in st["grave"]:
            return None
        if zn == "FIELD" and cid not in st["field"]:
            return None
        if zn == "HAND" and cid not in st["hand"]:
            return None
    generic = e.get("generic_hand") or []
    spare = sorted(st["hand"] - hand_need)
    if len(spare) < len(generic):
        return None
    ns = _copy(st)
    ns["hand"] -= hand_need
    ns["hand"] -= set(spare[:len(generic)])
    for c in e.get("consumes") or ():
        cid, zn = c.get("cid"), str(c.get("zone") or "").upper()
        if cid is None:
            continue
        if zn == "HAND":
            ns["hand"].discard(cid)
        elif zn == "FIELD":
            ns["field"].discard(cid)
        elif zn == "GRAVE":
            ns["grave"].discard(cid)
    for p in e.get("produces") or ():
        op, cid, zn = p.get("op"), p.get("cid"), p.get("zone")
        if op == "draw":
            ns["draws"] += 1
            continue
        if cid is None:
            continue
        src = ZONE_FROM.get(op)
        dst = zn or ZONE_TO.get(op)
        if op != "target" and src:
            ns[src.lower()].discard(cid)
        if dst and dst != "SZONE":
            ns[dst.lower()].add(cid)
        elif dst == "SZONE":
            ns["szone"].add(cid)
    if e.get("normal"):
        ns["normal_used"] = True
    ns["extra_used"] |= set(e.get("extra_need") or ())
    ns["events"] |= set(e.get("events_produce") or ())
    ns["applied"] = set(st["applied"]) | {e.get("id")}
    return ns


def state_atoms(st):
    atoms = set()
    for z in ("hand", "grave", "field", "removed", "szone"):
        for cid in st[z]:
            atoms.add((z, cid))
    if not st["normal_used"]:
        atoms.add(("normal_free",))
    for cid in st["extra_used"]:
        atoms.add(("extra_used", cid))
    return frozenset(atoms)


def reachable(effs_by_id, ids, st0, allow_opponent=False, max_depth=None):
    """BFS: apply each tactic in ids at most once (HOPT abstraction)."""
    ids = [i for i in ids if i is not None]
    seen = {(state_atoms(st0), frozenset()): [st0]}
    frontier = [st0]
    depth = 0
    while frontier and (max_depth is None or depth < max_depth):
        nxt = []
        for st in frontier:
            for i in ids:
                if i in st["applied"]:
                    continue
                e = effs_by_id[i]
                ns = apply_effect(e, st, allow_opponent=allow_opponent)
                if ns is None:
                    continue
                key = (state_atoms(ns), frozenset(ns["applied"]))
                if key not in seen:
                    seen[key] = [ns]
                    nxt.append(ns)
        frontier = nxt
        depth += 1
    states = [s for v in seen.values() for s in v]
    return states


def fset(effs_by_id, ids, hand, deck=(), extra=(), allow_opponent=False):
    """F(S,H): states, capability atoms, and undominated capability sets."""
    st0 = init_state(hand, deck=deck, extra=extra)
    states = reachable(effs_by_id, ids, st0, allow_opponent=allow_opponent)
    caps = {state_atoms(s) for s in states}
    atoms = set().union(*caps) if caps else set()
    maximal = [c for c in caps
               if not any(c < d for d in caps)]
    payoff_atoms = set()
    for s in states:
        for p in effs_by_id.values():
            if p.get("id") not in s["applied"]:
                continue
            for pr in p.get("produces") or ():
                if pr.get("cid") is not None and pr.get("zone") != "HAND":
                    payoff_atoms.add((str(pr["zone"]).lower(), pr["cid"]))
                if pr.get("cid") is not None and pr.get("zone") == "HAND" \
                        and pr.get("op") in ("search", "to_hand"):
                    payoff_atoms.add(("hand", pr["cid"]))
    return {"states": states, "caps": caps, "atoms": atoms,
            "maximal": maximal, "payoff_atoms": payoff_atoms & atoms}


def compare_pair(effs, a_id, b_id, hand, deck=(), extra=(),
                 allow_opponent=False):
    """Counterfactual comparison of A, B, and {A,B} on the same opening hand."""
    hand = list(hand)
    da = {"hand": hand, "deck": deck, "extra": extra}
    fa = fset(effs, [a_id], allow_opponent=allow_opponent, **da)
    fb = fset(effs, [b_id], allow_opponent=allow_opponent, **da)
    fab = fset(effs, [a_id, b_id], allow_opponent=allow_opponent, **da)
    solo = fa["atoms"] | fb["atoms"]
    new_any = fab["atoms"] - solo
    new_payoff = fab["payoff_atoms"] - (fa["payoff_atoms"] |
                                        fb["payoff_atoms"])
    both_alone_ok = bool(fa["payoff_atoms"]) and bool(fb["payoff_atoms"])
    solo_empty = not fa["payoff_atoms"] and not fb["payoff_atoms"]
    if new_payoff:
        if solo_empty:
            verdict = "pure_complementarity"
        elif both_alone_ok:
            verdict = "joint_new_capability"
        else:
            verdict = "joint_gain_partial"
    elif fab["atoms"] > solo:
        verdict = "coexistence_only"
    elif bool(fa["payoff_atoms"]) and bool(fb["payoff_atoms"]):
        verdict = "independent_strong"
    else:
        verdict = "no_gain"
    return {"hand": hand, "A_atoms": sorted(fa["atoms"]),
            "B_atoms": sorted(fb["atoms"]),
            "AB_atoms": sorted(fab["atoms"]),
            "new_any": sorted(new_any), "new_payoff": sorted(new_payoff),
            "verdict": verdict}


from .counterfactual_extra import min_hand_for, synergy_over_hands  # noqa
