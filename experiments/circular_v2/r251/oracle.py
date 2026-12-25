"""Independent brute-force ground truth for virtual scenarios A-Z."""
from collections import Counter
from itertools import product

from . import hypergraph as HG
from . import hypergraph_sets as HS
from . import scenarios as SC


def _need(act):
    need = Counter()
    for x in act.get("requires") or ():
        need[x] = max(need[x], 1)
    cc = Counter(act.get("consumes") or ())
    for x, n in cc.items():
        need[x] = max(need[x], n)
    return need


def _can(act, state, used, step):
    if act.get("random") or act.get("optional_opponent"):
        return False
    if act.get("first") and step != 0:
        return False
    g = act.get("group") or act["id"]
    lim = act.get("limit", 1)
    if lim is not None and used.get(g, 0) >= lim:
        return False
    for x, n in _need(act).items():
        if state.get(x, 0) < n:
            return False
    for x in act.get("needs_no") or ():
        if state.get(x, 0) > 0:
            return False
    return True


def explore(scn, init, max_depth=10):
    """Return (union_of_atoms, set_of_state_keys_meeting_any_goal)."""
    start = Counter(init)
    actions = scn.get("actions") or []
    seen = {(tuple(sorted(start.items())), ())}
    stack = [(start, Counter(), 0)]
    atoms = set(start)
    states = [set(start)]
    while stack:
        st, used, step = stack.pop()
        atoms |= set(st)
        states.append(set(st))
        if step >= max_depth:
            continue
        for act in actions:
            if not _can(act, st, used, step):
                continue
            ns = Counter(st)
            for x in act.get("consumes") or ():
                ns[x] -= 1
                if ns[x] <= 0:
                    del ns[x]
            for x in act.get("adds") or ():
                ns[x] += 1
            nu = Counter(used)
            nu[act.get("group") or act["id"]] += 1
            key = (tuple(sorted(ns.items())), tuple(sorted(nu.items())))
            if key not in seen:
                seen.add(key)
                stack.append((ns, nu, step + 1))
    return atoms, states


def reachable_atoms(scn, init, max_depth=10):
    return explore(scn, init, max_depth)[0]


def goals_met(scn, init, max_depth=10):
    goals = set(scn.get("goals") or [])
    _, states = explore(scn, init, max_depth)
    return [s for s in states if goals <= s]


def _submultisets(atoms):
    counts = Counter(atoms)
    keys = sorted(counts)
    for combo in product(*[range(counts[k] + 1) for k in keys]):
        c = Counter({k: n for k, n in zip(keys, combo) if n})
        yield c


def _minimal(sets):
    out = []
    for s in sorted(sets, key=lambda x: (sum(x.values()), sorted(x.items()))):
        if any(all(s.get(k, 0) >= n for k, n in o.items()) for o in out):
            continue
        out = [o for o in out
               if not all(o.get(k, 0) >= n for k, n in s.items())]
        out.append(s)
    return out


def minimal_feasible(scn, max_depth=10):
    goals = scn.get("goals") or []
    ok = []
    for init in _submultisets(scn.get("atoms") or []):
        if goals_met(scn, init, max_depth):
            ok.append(init)
    return _minimal(ok)


def solver_sets(scn):
    prov, limits = HG.solve(scn)
    goals = scn.get("goals") or []
    sets = HS.joint(prov, goals, limits)
    pool = scn.get("atoms") or []
    feas = [(s, tg) for s, tg in sets if HS.feasible(s, pool)]
    return prov, limits, sets, feas


def run():
    results = []
    for scn in SC.scenarios():
        prov, limits, all_sets, feas = solver_sets(scn)
        oracle_raw = minimal_feasible(scn)
        oracle_sets = [tuple(sorted(c.items())) for c in oracle_raw]
        oracle_reach = reachable_atoms(
            scn, Counter(scn.get("atoms") or []))
        solver_reach = {a for a, ds in prov.items()
                        if any(HS._ok(d, limits) for d in ds)}
        solver_init = sorted({s for s, _ in feas})
        ok = (sorted(solver_init) == sorted(oracle_sets)
              and solver_reach >= oracle_reach)
        results.append({
            "name": scn["name"], "goals": scn.get("goals"),
            "oracle_feasible_min_sets": oracle_sets,
            "solver_feasible_min_sets": solver_init,
            "solver_all_requirement_sets": all_sets,
            "oracle_reachable_atoms": sorted(oracle_reach),
            "solver_reachable_atoms": sorted(solver_reach),
            "match": bool(ok),
        })
    return {"schema": "r251_math_oracle_v1",
            "scenario_count": len(results),
            "matches": sum(1 for r in results if r["match"]),
            "results": results}
