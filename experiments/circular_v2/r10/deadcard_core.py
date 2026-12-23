"""Compiled route feasibility with role sets for dead-card modes."""
from collections import Counter

from ..r9 import probability


def _h(route, key):
    return {int(k): int(v) for k, v in (route.get(key) or {}).items()
            if int(v) > 0}


def _tactic_roles(tac):
    actors, materials, costs = set(), set(), set()
    for step in tac.get("symbolic_actions") or ():
        op = step.get("op")
        if op not in ("normal_summon", "synchro", "xyz", "link", "fusion"):
            if step.get("actor") is not None:
                actors.add(int(step["actor"]))
        if op in ("synchro", "xyz", "link", "fusion"):
            for key in ("materials", "tuner", "non_tuner", "tributes"):
                v = step.get(key)
                if isinstance(v, (list, tuple)):
                    for x in v:
                        if x is not None:
                            materials.add(int(x))
                elif v is not None:
                    materials.add(int(v))
        if step.get("cost") is not None:
            costs.add(int(step["cost"]))
    for ev in tac.get("resource_flow_events") or ():
        if ev.get("role") == "cost" and ev.get("code") is not None:
            costs.add(int(ev["code"]))
    return actors, materials, costs


def _route_common_roles(route):
    tacs = [s.get("tactic") for s in (route.get("sources") or ())
            if s.get("tactic")]
    if route.get("tactic"):
        tacs.append(route["tactic"])
    if not tacs:
        return set(), set(), set()
    per = [_tactic_roles(t) for t in tacs]
    a = set(per[0][0])
    m = set(per[0][1])
    c = set(per[0][2])
    for aa, mm, cc in per[1:]:
        a &= aa
        m &= mm
        c &= cc
    return a, m, c


def compile_roles(routes):
    out = []
    for r in routes:
        hmin = tuple(sorted(_h(r, "hand_min").items()))
        hmin_d = dict(hmin)
        dmin = tuple(sorted(_h(r, "deck_min").items()))
        gmin = tuple(sorted(_h(r, "grave_min").items()))
        generic = tuple(frozenset(int(x) for x in g.get("eligible", ()))
                        for g in probability.route_generic(r))
        a, m, c = _route_common_roles(r)
        out.append({"hmin": hmin, "hmin_d": hmin_d, "dmin": dmin,
                    "gmin": gmin, "generic": generic,
                    "actors": a, "materials": m, "costs": c})
    return out


def _match(conds, avail):
    if not conds:
        return True
    need = sorted(conds, key=len)

    def rec(i):
        if i == len(need):
            return True
        for c in need[i]:
            if avail.get(c, 0) > 0:
                avail[c] -= 1
                if rec(i + 1):
                    avail[c] += 1
                    return True
                avail[c] += 1
        return False
    return rec(0)


def route_ok(comp, hand, remaining, exclude=None, generic_extra=None,
             grave=None):
    grave = grave or {}
    for c, n in comp["hmin"]:
        if hand.get(c, 0) < n:
            return False
    for c, n in comp["dmin"]:
        if remaining.get(c, 0) < n:
            return False
    for c, n in comp["gmin"]:
        if grave.get(c, 0) < n:
            return False
    generic = comp["generic"]
    if generic:
        avail = {}
        for c, n in hand.items():
            if c < 0:
                continue
            left = int(n) - comp["hmin_d"].get(c, 0)
            if left > 0:
                avail[c] = left
        if exclude is not None:
            avail.pop(int(exclude), None)
        if generic_extra:
            for c, n in generic_extra.items():
                avail[c] = avail.get(c, 0) + n
        need = []
        for elig in generic:
            if exclude is not None:
                elig = frozenset(x for x in elig if x != int(exclude))
            need.append(elig)
        if not _match(need, avail):
            return False
    return True


def mode_ok(comps, base_ok_ids, hand, remaining, card, mode):
    if not base_ok_ids:
        return False
    card = int(card)
    if mode == "A":
        return any(card not in comps[i]["actors"] for i in base_ok_ids)
    if mode == "B":
        return any(card not in comps[i]["materials"] for i in base_ok_ids)
    if mode == "C":
        for i in base_ok_ids:
            comp = comps[i]
            if card in comp["costs"] and not comp["generic"]:
                continue
            if route_ok(comp, hand, remaining, exclude=card):
                return True
        return False
    h2 = dict(hand)
    n = h2.get(card, 0)
    if n <= 1:
        h2.pop(card, None)
    else:
        h2[card] = n - 1
    if mode == "D":
        return any(route_ok(comps[i], h2, remaining) for i in base_ok_ids)
    if mode == "E":
        return any(route_ok(comps[i], h2, remaining,
                            generic_extra={card: 1}) for i in base_ok_ids)
    raise ValueError(mode)


def mode_all_removed_ok(comps, base_ok_ids, hand, remaining, card):
    h2 = dict(hand)
    h2.pop(int(card), None)
    return any(route_ok(comps[i], h2, remaining) for i in base_ok_ids)
