"""Backward AND-OR hypergraph minimal-resource solver (tested algorithm).

Scenario format (shared with oracle.py; oracle uses independent forward brute force):
  atoms: list of candidate initial resources (duplicates = multiplicity)
  actions: [{id, requires:[...], consumes:[...], adds:[...],
             limit:int|None, group:str, first:bool, needs_no:[...],
             random:bool, optional_opponent:bool, targets:[...]}]
  goal: atom or list of atoms (conjunction)
"""
from collections import Counter
from itertools import product


class Derivation:
    __slots__ = ("init", "consumed", "groups", "targets", "forbids",
                 "first", "sources")

    def __init__(self, init, consumed, groups, targets=frozenset(),
                 forbids=frozenset(), first=False, sources=frozenset()):
        self.init = init
        self.consumed = consumed
        self.groups = groups
        self.targets = targets
        self.forbids = forbids
        self.first = first
        self.sources = sources

    def key(self):
        return (tuple(sorted(self.init.items())),
                tuple(sorted(self.groups.items())),
                tuple(sorted(self.targets)),
                tuple(sorted(self.forbids)), self.first,
                tuple(sorted(self.sources)))


def _copy(d):
    return Derivation(Counter(d.init), Counter(d.consumed), Counter(d.groups),
                      d.targets, d.forbids, d.first, d.sources)


def _combine(ds):
    init, consumed, groups = Counter(), Counter(), Counter()
    targets, forbids, first, sources = set(), set(), False, set()
    for d in ds:
        first = first or d.first
        sources |= set(d.sources)
        groups.update(d.groups)
        targets |= set(d.targets)
        forbids |= set(d.forbids)
        for a in set(d.init) | set(d.consumed):
            if a in d.consumed:
                init[a] += d.init.get(a, 0)
                consumed[a] += d.consumed[a]
            else:
                init[a] = max(init.get(a, 0), d.init.get(a, 0))
    return Derivation(init, consumed, groups, frozenset(targets),
                      frozenset(forbids), first, frozenset(sources))


def _need(act):
    need = Counter()
    for x in act.get("requires") or ():
        need[x] = max(need[x], 1)
    cc = Counter(act.get("consumes") or ())
    for x, n in cc.items():
        need[x] = max(need[x], n)
    return need


def _limits(actions):
    lim = {}
    for a in actions:
        g = a.get("group") or a["id"]
        v = a.get("limit", 1)
        if v is None:
            lim.pop(g, None)
        else:
            lim[g] = min(lim.get(g, v), v)
    return lim


def _ok(d, limits):
    for g, n in d.groups.items():
        if limits.get(g) is not None and n > limits[g]:
            return False
    if any(x in d.init for x in d.forbids):
        return False
    return True


def solve(scn, max_iter=12):
    actions = scn.get("actions") or []
    atoms = list(scn.get("atoms") or [])
    limits = _limits(actions)
    prov = {a: [Derivation(Counter({a: 1}), Counter(), Counter(),
                           sources=frozenset({"init:" + a}))]
            for a in atoms}
    prod = {}
    for a in actions:
        for out in a.get("adds") or ():
            prod.setdefault(out, []).append(a)
    changed, iters = True, 0
    while changed and iters < max_iter:
        changed, iters = False, iters + 1
        for out in list(prod):
            for act in prod[out]:
                if act.get("random") or act.get("optional_opponent"):
                    continue
                if act.get("first"):
                    opts = [[Derivation(Counter({x: 1}), Counter(),
                                        Counter())]
                            for x in act.get("requires") or ()]
                    need = _need(act)
                    opts = []
                    for x, n in need.items():
                        opts.append([Derivation(Counter({x: n}), Counter(),
                                                Counter())]
                                    if x in atoms else [])
                else:
                    need = _need(act)
                    opts = []
                    for x, n in need.items():
                        o = []
                        for d in prov.get(x, ()):
                            if n > 1:
                                o.append(Derivation(
                                    Counter({x: n}), Counter({x: n}),
                                    Counter(d.groups), d.targets,
                                    d.forbids, d.first, d.sources))
                            else:
                                o.append(d)
                        opts.append(o)
                if any(not o for o in opts):
                    continue
                for combo in product(*opts):
                    d = _copy(_combine(combo))
                    for x in act.get("consumes") or ():
                        d.consumed[x] += 1
                    d.groups[act.get("group") or act["id"]] += 1
                    d.targets = d.targets | frozenset(
                        act.get("targets") or ())
                    d.forbids = d.forbids | frozenset(
                        act.get("needs_no") or ())
                    d.sources = d.sources | frozenset({act["id"]})
                    if not _ok(d, limits):
                        continue
                    keys = {p.key() for p in prov.get(out, ())}
                    if d.key() not in keys:
                        prov.setdefault(out, []).append(d)
                        changed = True
    return prov, limits
