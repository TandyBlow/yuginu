"""Copy-count enumeration and Pareto selection (split from recipes)."""
from collections import Counter

from . import handeval as HE
from .recipes_fill import allocate_fill, linked_fillers
from .recipes_req import _h, tactic_hand, tactic_req


def optimize_counts(index, core_tactics, pool_main, main_size=40,
                    max_copies=3, extra_limit=15, variable_k=4,
                    fixed_counts=None, banned=(), seed=259):
    """Enumerate count vectors for core cards; keep Pareto non-dominated."""
    core_main, core_extra = Counter(), Counter()
    for t in core_tactics:
        m, e = tactic_req(t)
        for c, n in m.items():
            core_main[c] = max(core_main[c], n)
        for c, n in e.items():
            core_extra[c] = max(core_extra[c], n)
    for c in list(core_main):
        if c in set(banned):
            core_main.pop(c)
    if sum(core_main.values()) > main_size:
        return None
    fillers = linked_fillers(index, core_tactics, core_main,
                             [c for c in pool_main
                              if c not in set(banned) and
                              c not in core_extra])
    hand_cids = set()
    for t in core_tactics:
        hand_cids |= tactic_hand(t)
    var = sorted(set(list(core_main) + [c for c in fillers[:2]]),
                 key=lambda c: (-1 if c in hand_cids else 0,
                                _h(index.name, "var", c)))[:int(variable_k)]
    var = [c for c in var if c in index._mainset]
    fixed = dict(fixed_counts or {})
    base = {c: core_main[c] for c in core_main if c not in var}
    rows = []

    def gen(i, cur):
        if i == len(var):
            counts = Counter(base)
            counts.update(cur)
            used = sum(counts.values())
            if used > main_size:
                return
            if any(counts[c] > max_copies for c in counts):
                return
            rest = main_size - used
            pad = [c for c in fillers if c not in counts and
                   c not in var and c not in set(banned)]
            fill_c, left = allocate_fill(pad, rest, max_copies=max_copies,
                                         current=counts)
            if left > 0:
                return
            full = Counter(counts)
            full.update(fill_c)
            for c, n in fixed.items():
                if c in full:
                    full[c] = int(n)
            if sum(full.values()) != main_size:
                need = main_size - sum(full.values())
                if need > 0:
                    pad2 = [c for c in fillers if c not in full]
                    add, left2 = allocate_fill(pad2, need,
                                               max_copies=max_copies,
                                               current=full)
                    full.update(add)
                elif need < 0:
                    for c in list(full):
                        if need >= 0:
                            break
                        cut = min(full[c], -need)
                        full[c] -= cut
                        need += cut
            if sum(full.values()) != main_size or any(
                    full[c] > max_copies for c in full):
                return
            met = HE.exact_metrics(full, core_extra, core_tactics, index=index)
            rows.append({"main": dict(full), "extra": dict(core_extra),
                         "var": dict(cur), "metrics": met})
            return
        c = var[i]
        lo = int(fixed.get(c, core_main.get(c, 0)))
        hi = int(fixed.get(c, max_copies))
        if lo > hi:
            return
        for n in range(lo, hi + 1):
            cur[c] = n
            gen(i + 1, cur)
        cur.pop(c, None)

    gen(0, {})
    if not rows:
        return None
    keys = [("p_combo", 1), ("p_multi_line", 1), ("p_brick", -1),
            ("p_dup_hopt", -1)]

    def vec(r):
        return tuple(r["metrics"][k] * s for k, s in keys)
    pareto = []
    for i, r in enumerate(rows):
        v = vec(r)
        dominated = False
        for j, r2 in enumerate(rows):
            if i == j:
                continue
            v2 = vec(r2)
            if all(a >= b for a, b in zip(v2, v)) and any(
                    a > b for a, b in zip(v2, v)):
                dominated = True
                break
        if not dominated:
            pareto.append(r)
    def rank_key(r):
        m = r["metrics"]
        return (-m["p_combo"], -m["p_multi_line"], m["p_brick"],
                m["p_dup_hopt"], _h(index.name, "cnt", sorted(r["main"].items())))
    pareto.sort(key=rank_key)
    rows.sort(key=rank_key)
    return {"chosen": rows[0], "pareto": pareto, "n_evals": len(rows),
            "variable_cards": var, "fillers": fillers,
            "core_main": dict(core_main), "core_extra": dict(core_extra)}
