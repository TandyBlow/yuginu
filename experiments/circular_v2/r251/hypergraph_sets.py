"""Minimal-derivation and joint-goal set algebra for hypergraph solver."""
from collections import Counter
from itertools import product

from .hypergraph import Derivation, _ok


def minimal_derivs(prov, atom, limits):
    ds = [d for d in prov.get(atom, ()) if _ok(d, limits)]
    ds.sort(key=lambda d: (sum(d.init.values()), sorted(d.init.items())))
    kept = []
    for d in ds:
        sig = dict(d.init.items())
        if any(all(sig.get(k, 0) >= n for k, n in o.init.items())
               and set(o.forbids) <= set(d.forbids) for o in kept):
            continue
        kept = [o for o in kept
                if not (all(d.init.get(k, 0) >= n for k, n in o.init.items())
                        and set(d.forbids) <= set(o.forbids))]
        kept.append(d)
    return kept


def minimal_sets(prov, atom, limits):
    return [tuple(sorted(d.init.items()))
            for d in minimal_derivs(prov, atom, limits)]


def joint(prov, goals, limits):
    lists = [minimal_derivs(prov, g, limits) for g in goals]
    if any(not x for x in lists):
        return []
    out = []
    for combo in product(*lists):
        uniq = {}
        for d in combo:
            uniq[d.key()] = d
        combo = list(uniq.values())
        init = Counter()
        groups = Counter()
        forbids = set()
        targets = set()
        for k in {k for d in combo for k in d.init}:
            vals = [(d.init.get(k, 0), k in d.consumed) for d in combo]
            init[k] = sum(v for v, cons in vals if cons) or                 max(v for v, _ in vals)
        for d in combo:
            groups.update(d.groups)
            forbids |= set(d.forbids)
            targets |= set(d.targets)
        if any(k in init for k in forbids):
            continue
        if any(limits.get(g) is not None and n > limits[g]
               for g, n in groups.items()):
            continue
        out.append((tuple(sorted(init.items())), tuple(sorted(targets))))
    uniq = sorted(set(out), key=lambda x: (sum(n for _, n in x[0]), x[0]))
    kept = []
    for s, tg in uniq:
        sd = dict(s)
        if any(all(sd.get(k, 0) >= n for k, n in dict(o).items())
               for o, _ in kept):
            continue
        kept = [(o, tog) for o, tog in kept
                if not all(dict(s).get(k, 0) >= n for k, n in dict(o).items())]
        kept.append((s, tg))
    return kept


def feasible(s, pool):
    c, p = Counter(dict(s)), Counter(pool)
    return all(p[k] >= n for k, n in c.items())
