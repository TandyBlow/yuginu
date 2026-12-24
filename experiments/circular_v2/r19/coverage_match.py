"""Constraint atom matching helpers (shared by exact coverage and validation)."""
from collections import Counter


def hand_clause_ok(clause, hand, deck, extra_counts=None):
    """Evaluate one DNF clause for a given hand/deck count mapping."""
    extra_counts = extra_counts or {}
    hmin = clause.get("hand_min") or {}
    for c, n in hmin.items():
        if hand.get(int(c), 0) < int(n):
            return False
    for c, n in (clause.get("deck_min") or {}).items():
        if deck.get(int(c), 0) - hand.get(int(c), 0) < int(n):
            return False
    for c, n in (clause.get("extra_min") or {}).items():
        if int(extra_counts.get(int(c), 0)) < int(n):
            return False
    if clause.get("static_false"):
        return False
    # leftover after explicit hand_min
    avail = Counter()
    for c, n in hand.items():
        c = int(c)
        left = int(n) - int(hmin.get(c, 0))
        if left > 0:
            avail[c] = left
    needs = list(clause.get("hand_roles") or [])
    for g in clause.get("generic_costs") or ():
        for _ in range(int(g.get("need", 0))):
            needs.append(g)
    if needs:
        if not _match_roles(needs, avail, clause):
            return False
    return True


def _match_roles(needs, avail, clause):
    role_ok = clause.get("_role_ok")
    if role_ok is None:
        role_ok = {}
        clause["_role_ok"] = role_ok
    # smallest eligible first for deterministic pruning
    def elig_for(g, idx):
        if id(g) in role_ok:
            return role_ok[id(g)]
        el = set(int(x) for x in (g.get("eligible") or []))
        if g.get("any"):
            return None  # all cards
        role_ok[id(g)] = el
        return el
    idxs = list(range(len(needs)))
    eligs = []
    for g in needs:
        e = elig_for(g, 0)
        if e is None:
            eligs.append(None)
        else:
            eligs.append(e)

    def rec(i, caps):
        if i == len(needs):
            return True
        g, el = needs[i], eligs[i]
        for c in list(caps):
            if caps.get(c, 0) <= 0:
                continue
            if el is not None and c not in el:
                continue
            caps[c] -= 1
            if rec(i + 1, caps):
                return True
            caps[c] += 1
        return False

    caps = dict(avail)
    return rec(0, caps)


def _match_items(needs, avail):
    """Match role needs over integer item ids and available counts."""
    needs = sorted(needs, key=lambda g: (
        10**9 if g.get("any") else len(g.get("elig_idx") or [])))
    caps = dict(avail)

    def rec(i):
        if i == len(needs):
            return True
        g = needs[i]
        if g.get("any"):
            iters = list(caps)
        else:
            iters = g.get("elig_idx") or []
        for it in iters:
            if caps.get(it, 0) > 0:
                caps[it] -= 1
                if rec(i + 1):
                    return True
                caps[it] += 1
        return False

    return rec(0)
